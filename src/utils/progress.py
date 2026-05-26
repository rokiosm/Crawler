import sys


class ProgressBar:
    def __init__(self, width=30):
        self.width = width

    def update(self, label, current, total, status=""):
        total = max(1, total)
        current = min(current, total)
        filled = int(self.width * current / total)
        bar = "#" * filled + "-" * (self.width - filled)
        suffix = f" | {status}" if status else ""
        sys.stdout.write(f"\r{label:<18} [{bar}] {current}/{total}{suffix}")
        sys.stdout.flush()

    def finish(self, label, current, total, status="done"):
        self.update(label, current, total, status)
        sys.stdout.write("\n")
        sys.stdout.flush()
