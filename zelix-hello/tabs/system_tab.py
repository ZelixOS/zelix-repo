import os
import shlex
import shutil
import subprocess
import tempfile
import time
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton,
                             QGroupBox, QMessageBox, QHBoxLayout,
                             QGridLayout)
from PyQt6.QtCore import Qt, QTimer
from utils.terminal import terminal_launch_command
from utils.translations import Translator

class SystemTab(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self._init_ui()
        self.command_process = None
        self.command_status_file = None
        self.command_log_file = None
        self.command_started_at = None
        self.command_timer = QTimer(self)
        self.command_timer.setInterval(750)
        self.command_timer.timeout.connect(self._check_command_process)
        Translator.add_listener(self)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Header with back button
        header_layout = QHBoxLayout()
        self.btn_back = QPushButton()
        self.btn_back.setObjectName("back_btn")
        self.btn_back.clicked.connect(lambda: self.parent_window.navigate_to(0))
        header_layout.addWidget(self.btn_back)
        header_layout.addStretch()
        self.btn_drivers = QPushButton()
        self.btn_drivers.clicked.connect(lambda: self.parent_window.navigate_to(4))
        header_layout.addWidget(self.btn_drivers)
        self.btn_tweaks = QPushButton()
        self.btn_tweaks.clicked.connect(lambda: self.parent_window.navigate_to(3))
        header_layout.addWidget(self.btn_tweaks)
        layout.addLayout(header_layout)

        self.title = QLabel()
        self.title.setObjectName("title_label")
        layout.addWidget(self.title)

        self.update_group = QGroupBox()
        update_layout = QHBoxLayout(self.update_group)
        update_layout.setContentsMargins(12, 18, 12, 12)
        update_layout.setSpacing(10)

        self.btn_update = QPushButton()
        self.btn_update.setObjectName("primary_btn")
        self.btn_update.clicked.connect(self.run_update)

        self.btn_updater_gui = QPushButton()
        self.btn_updater_gui.clicked.connect(self.launch_zelix_updater)

        self.btn_update.setMinimumHeight(46)
        self.btn_updater_gui.setMinimumHeight(46)
        update_layout.addWidget(self.btn_update, 1)
        update_layout.addWidget(self.btn_updater_gui, 1)

        layout.addWidget(self.update_group)

        self.maint_group = QGroupBox()
        maint_layout = QGridLayout(self.maint_group)
        maint_layout.setContentsMargins(12, 18, 12, 12)
        maint_layout.setHorizontalSpacing(10)
        maint_layout.setVerticalSpacing(10)

        self.btn_clear_cache = QPushButton()
        self.btn_clear_cache.clicked.connect(lambda: self.run_command(["pacman", "-Sc", "--noconfirm"]))

        self.btn_remove_orphans = QPushButton()
        self.btn_remove_orphans.clicked.connect(self.run_remove_orphans)

        self.btn_optimize_mirrors = QPushButton()
        self.btn_optimize_mirrors.clicked.connect(self.run_optimize_mirrors)

        self.btn_enable_flathub = QPushButton()
        self.btn_enable_flathub.clicked.connect(self.enable_flathub)

        for button in (
            self.btn_clear_cache, self.btn_remove_orphans,
            self.btn_optimize_mirrors, self.btn_enable_flathub,
        ):
            button.setMinimumHeight(44)
        maint_layout.addWidget(self.btn_clear_cache, 0, 0)
        maint_layout.addWidget(self.btn_remove_orphans, 0, 1)
        maint_layout.addWidget(self.btn_optimize_mirrors, 1, 0)
        maint_layout.addWidget(self.btn_enable_flathub, 1, 1)

        layout.addWidget(self.maint_group)

        self.retranslate_ui()

    def set_buttons_enabled(self, enabled):
        self.btn_update.setEnabled(enabled)
        self.btn_updater_gui.setEnabled(enabled)
        self.btn_clear_cache.setEnabled(enabled)
        self.btn_remove_orphans.setEnabled(enabled)
        self.btn_optimize_mirrors.setEnabled(enabled)
        self.btn_enable_flathub.setEnabled(enabled)
        self.btn_drivers.setEnabled(enabled)
        self.btn_tweaks.setEnabled(enabled)

    def retranslate_ui(self):
        self.btn_back.setText(Translator.get("btn_back"))
        self.btn_drivers.setText(Translator.get("btn_drivers"))
        self.btn_tweaks.setText(Translator.get("btn_tweaks"))
        self.title.setText(Translator.get("sys_title"))
        self.update_group.setTitle(Translator.get("sys_updates"))
        self.maint_group.setTitle(Translator.get("sys_maintenance"))
        self.btn_update.setText(Translator.get("sys_update"))
        self.btn_updater_gui.setText(Translator.get("sys_updater_gui"))
        self.btn_clear_cache.setText(Translator.get("sys_clear_cache"))
        self.btn_remove_orphans.setText(Translator.get("sys_remove_orphans"))
        self.btn_optimize_mirrors.setText(Translator.get("sys_optimize_mirrors"))
        self.btn_enable_flathub.setText(Translator.get("sys_enable_flathub"))

    def launch_zelix_updater(self):
        if shutil.which("zelix-updater"):
            subprocess.Popen(["zelix-updater"])
        elif os.path.exists("/usr/share/zelix-updater/main.py"):
            subprocess.Popen(["python", "/usr/share/zelix-updater/main.py"])
        else:
            QMessageBox.information(
                self, "Zelix Updater", Translator.get("sys_updater_missing")
            )

    def run_update(self):
        reply = QMessageBox.question(
            self,
            Translator.get("confirm_title"),
            Translator.get("confirm_update"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.run_command(["pacman", "-Syu", "--noconfirm"])

    def run_remove_orphans(self):
        no_orphans = shlex.quote(Translator.get("no_orphans"))
        command = [
            "bash", "-c",
            "error_file=$(mktemp) || exit $?; trap 'rm -f -- \"$error_file\"' EXIT; "
            "orphans=$(pacman -Qdtq 2>\"$error_file\"); query_rc=$?; "
            "if [ \"$query_rc\" -ne 0 ]; then "
            f"if [ \"$query_rc\" -eq 1 ] && [ -z \"$orphans\" ] && [ ! -s \"$error_file\" ]; "
            f"then echo {no_orphans}; exit 0; fi; "
            "cat \"$error_file\" >&2; exit \"$query_rc\"; fi; "
            "if [ -s \"$error_file\" ]; then cat \"$error_file\" >&2; fi; "
            "if [ -n \"$orphans\" ]; then "
            "printf '%s\\n' \"$orphans\" | pkexec pacman -Rns - --noconfirm; "
            f"else echo {no_orphans}; fi"
        ]
        self.run_command(command, use_pkexec=False)

    def get_user_country(self):
        for var in ['LANG', 'LC_ADDRESS', 'LC_ALL']:
            val = os.environ.get(var)
            if val and '_' in val:
                try:
                    parts = val.split('_')
                    if len(parts) > 1:
                        country = parts[1].split('.')[0].upper()
                        if len(country) == 2 and country.isalpha():
                            return country
                except Exception:
                    pass
        return None

    def run_optimize_mirrors(self):
        if not shutil.which("rate-mirrors"):
            QMessageBox.warning(
                self,
                Translator.get("msg_error"),
                Translator.get("sys_rate_mirrors_missing")
            )
            return

        command = ["bash", "-c", self.mirror_update_script(self.get_user_country())]
        self.run_command(command, use_pkexec=True)

    @staticmethod
    def mirror_update_script(country=None, target="/etc/pacman.d/mirrorlist"):
        target = shlex.quote(target)
        args = ["rate-mirrors", "--allow-root"]
        if country:
            args.extend(("--entry-country", country))
        args.append("arch")
        return (
            "set -e; target=" + target + "; "
            "temporary=$(mktemp \"${target%/*}/.mirrorlist.XXXXXX\"); "
            "trap 'rm -f -- \"$temporary\"' EXIT; "
            + shlex.join(args) + " > \"$temporary\"; "
            "if [ ! -s \"$temporary\" ]; then echo 'error: empty mirror list' >&2; exit 1; fi; "
            "if [ -e \"$target\" ]; then chmod --reference=\"$target\" \"$temporary\"; "
            "else chmod 644 \"$temporary\"; fi; "
            "mv -f -- \"$temporary\" \"$target\""
        )

    def enable_flathub(self):
        success_text = shlex.quote(Translator.get("flathub_success"))
        cmd_str = (
            "if ! command -v flatpak &>/dev/null; then pkexec pacman -S --noconfirm flatpak; fi && "
            "flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo && "
            f"echo {success_text}"
        )
        command = ["bash", "-c", cmd_str]
        self.run_command(command, use_pkexec=False)

    def run_command(self, cmd_list, use_pkexec=True):
        if self.command_status_file is not None:
            return
        status_file = None
        log_file = None
        try:
            descriptor, status_file = tempfile.mkstemp(prefix="zelix-hello-system-")
            os.close(descriptor)
            descriptor, log_file = tempfile.mkstemp(prefix="zelix-hello-system-log-")
            os.close(descriptor)
            command = ["pkexec", *cmd_list] if use_pkexec else cmd_list
            status_path = shlex.quote(status_file)
            log_path = shlex.quote(log_file)
            done_text = shlex.quote(Translator.get("sys_terminal_done"))
            exit_handler = (
                'code=$?; if [ "$code" -eq 0 ] && '
                'grep -Eiq "^[[:space:]]*(error|hata|fehler|errore|erreur):" ' + log_path
                + '; then code=1; fi; printf "%s\\n" "$code" > ' + status_path
                + '; printf "\\n%s\\n" ' + done_text + '; read -r'
            )
            script = (
                "set -o pipefail; trap " + shlex.quote(exit_handler) + " EXIT; "
                + "printf 'running\\n' > " + status_path + "; "
                + shlex.join(command) + " 2>&1 | tee " + log_path
            )
            launch = terminal_launch_command(["bash", "-lc", script])
            if launch is None:
                os.unlink(status_file)
                os.unlink(log_file)
                QMessageBox.warning(self, Translator.get("msg_error"),
                                    Translator.get("msg_unsupported_term"))
                return
            self.command_process = subprocess.Popen(launch)
            self.command_status_file = status_file
            self.command_log_file = log_file
            self.command_started_at = time.monotonic()
            self.set_buttons_enabled(False)
            self.command_timer.start()
        except OSError as error:
            for path in (status_file, log_file):
                if path and os.path.exists(path):
                    os.unlink(path)
            QMessageBox.warning(self, Translator.get("msg_error"),
                                f"{Translator.get('msg_term_fail')} {error}")

    def _check_command_process(self):
        if self.command_status_file is None:
            self.command_timer.stop()
            return
        try:
            with open(self.command_status_file, encoding="ascii") as result:
                status = result.read().strip()
        except OSError:
            return
        if status == "running":
            return
        try:
            rc = int(status)
        except ValueError:
            if status or self.command_process.poll() is None:
                return
            if self.command_process.returncode == 0 and time.monotonic() - self.command_started_at < 8:
                return
            rc = self.command_process.returncode or -1
        self.command_timer.stop()
        os.unlink(self.command_status_file)
        if self.command_log_file and os.path.exists(self.command_log_file):
            os.unlink(self.command_log_file)
        self.command_status_file = None
        self.command_log_file = None
        self.command_process = None
        self.command_started_at = None
        self.set_buttons_enabled(True)
        if rc == 0:
            QMessageBox.information(self, Translator.get("msg_success"), Translator.get("msg_success"))
        else:
            QMessageBox.warning(self, Translator.get("msg_error"), Translator.get("msg_error"))
