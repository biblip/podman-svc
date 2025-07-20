import asyncio
import concurrent.futures
import threading
import platform
import subprocess
import sys
from functools import partial
from threading import Semaphore
from typing import List, Callable, Optional
import locale


class CommandResult:
    def __init__(self, exit_code: int, stdout: str, stderr: str):
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr


class CommandExecutor:
    MAX_PARALLEL_COMMANDS = 50
    MAX_IO_THREADS = 100
    MAX_SCHEDULER_THREADS = 10
    DEFAULT_TIMEOUT = 30  # seconds

    def __init__(self):
        try:
            self.loop = asyncio.get_running_loop()
        except RuntimeError:
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

        self.executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=self.MAX_IO_THREADS,
            thread_name_prefix="cmd-io-"
        )
        self.semaphore = Semaphore(self.MAX_PARALLEL_COMMANDS)
        self.lock = threading.Lock()

    async def execute_command(
        self,
        command: List[str],
        stdout_consumer: Optional[Callable[[str], None]] = None,
        stderr_consumer: Optional[Callable[[str], None]] = None,
        status_consumer: Optional[Callable[[str], None]] = None,
        timeout: Optional[float] = None
    ) -> CommandResult:

        print(command)

        if not self.semaphore.acquire(blocking=False):
            raise RuntimeError("Too many commands running")

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            encoding = self.detect_encoding()
            stdout, stderr = [], []

            def handle_output(pipe, collector, consumer):
                async def reader():
                    async for line in pipe:
                        line_str = line.decode(encoding).rstrip()
                        collector.append(line_str)
                        if consumer:
                            consumer(line_str)
                return reader()

            # Setup timeout
            inactivity_timer = None
            timeout_duration = timeout or self.DEFAULT_TIMEOUT

            # Resettable timer
            timer_handle = None
            timer_reset_event = asyncio.Event()

            async def inactivity_watchdog():
                nonlocal timer_handle
                while True:
                    try:
                        await asyncio.wait_for(timer_reset_event.wait(), timeout=timeout_duration)
                        timer_reset_event.clear()
                    except asyncio.TimeoutError:
                        status_consumer("timeout")
                        process.kill()
                        return

            timer_task = asyncio.create_task(inactivity_watchdog())

            def make_reader_task(pipe, collector, consumer):
                async def reader():
                    async for line in pipe:
                        line_str = line.decode(encoding).rstrip()
                        collector.append(line_str)
                        if consumer:
                            consumer(line_str)
                        timer_reset_event.set()
                return reader()

            stdout_task = asyncio.create_task(make_reader_task(process.stdout, stdout, stdout_consumer))
            stderr_task = asyncio.create_task(make_reader_task(process.stderr, stderr, stderr_consumer))

            await asyncio.wait([stdout_task, stderr_task])
            exit_code = await process.wait()

            timer_task.cancel()

            if exit_code==0:
                status_consumer("success")
            else:
                status_consumer("error")

            return CommandResult(exit_code, "\n".join(stdout), "\n".join(stderr))

        finally:
            self.semaphore.release()

    def detect_encoding(self):
        return locale.getpreferredencoding(False)

    def shutdown(self):
        self.executor.shutdown(wait=True)

    @staticmethod
    def stringify_command(command: List[str]) -> str:
        return " ".join(command)


class CommandBuilder:
    IS_WINDOWS = platform.system().lower().startswith("win")

    @staticmethod
    def build(raw_command: str) -> List[str]:
        if CommandBuilder.IS_WINDOWS:
            return ["cmd.exe", "/c", raw_command]
        else:
            return ["bash", "-c", raw_command]

    @staticmethod
    def raw(*args: str) -> List[str]:
        return list(args)

    @staticmethod
    def is_windows() -> bool:
        return CommandBuilder.IS_WINDOWS
