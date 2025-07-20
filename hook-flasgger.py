from PyInstaller.utils.hooks import collect_data_files

datas = (
    collect_data_files('flasgger.ui.templates', include_py_files=False) +
    collect_data_files('flasgger.ui.static', include_py_files=False)
)