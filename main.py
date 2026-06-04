from gui.main_window import MainWindow
from services.scheduler.scheduler_service import start_scheduler

if __name__ == "__main__":

    start_scheduler()

    app = MainWindow()
    app.run()