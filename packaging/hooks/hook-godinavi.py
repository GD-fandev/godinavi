"""Include the shared version metadata in application and updater builds."""
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("godinavi", includes=["VERSION"])
