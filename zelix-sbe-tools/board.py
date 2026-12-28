#!/usr/bin/python
"""ZelixOS SmartBoard Control Center. All changes require an explicit action."""
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QGridLayout, QScrollArea, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget, QAbstractItemView,
)

HOTSPOT = '/usr/lib/zelix-sbe/zelix-hotspot'
HOTSPOT_ID = '28ebeebe-3b44-4633-a4c2-1ee908c86664'
HELPER = '/usr/lib/zelix-sbe/recover'
LIVE = Path('/usr/share/zelix/sbe-edition')
DEVICES = {
    'touch2': r'6615:(?:008[4-8]|0c20)',
    'touch4': r'2621:(?:2201|4501)',
}


def controllers(usb):
    return [key for key, pattern in DEVICES.items()
            for _ in re.finditer(r'\b' + pattern + r'\b', usb, re.I)]


def detect(usb):
    return list(dict.fromkeys(controllers(usb)))


def run(*args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors='replace',
                           env={**os.environ, 'LC_ALL': 'C'}, timeout=12)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def checks(full=True):
    def check(name, *args, match=None):
        ok, detail = run(*args)
        if match:
            ok = ok and bool(re.search(match, detail, re.M))
        return name, ok, detail

    yield check('Çekirdek', 'uname', '-r')
    yield check('İşlemci', 'lscpu')
    yield check('Bellek', 'free', '-h')
    yield check('Grafik denetleyicisi', 'lspci', '-nnk', match=r'VGA|Display controller|3D controller')
    yield check('Ses kartı', 'cat', '/proc/asound/cards', match=r'^\s*\d+\s+\[')
    yield check('ZelixKlavye', 'pacman', '-Q', 'zelix-keyboard')
    ok, usb = run('lsusb')
    devices = detect(usb) if ok else []
    yield 'Optik kontrolcü', bool(devices) if ok else None, ', '.join(devices) + '\n' + usb
    yield check('Dokunmatik paketi', 'pacman', '-Q', 'zelix-touchdrv')
    yield check('Çekirdek modülü', 'modinfo', '-F', 'filename', 'OpticalDrv')
    yield check('Yüklü modül', 'grep', '^OpticalDrv ', '/proc/modules')
    yield check('DKMS kaydı', 'dkms', 'status', '-k', os.uname().release, match=r'^zelix-touchdrv/.*installed')
    for device in devices:
        yield check('Servis · ' + device, 'systemctl', 'is-active', f'zelix-touchdrv@{device}.service')
    yield check('Giriş aygıtları', 'cat', '/proc/bus/input/devices')
    yield check('Ağ adresleri', 'ip', '-br', 'address')
    yield check('IPv6 rotası', 'ip', '-6', 'route')
    yield check('NetworkManager', 'systemctl', 'is-active', 'NetworkManager')
    yield check('Ağ bağlantıları', 'nmcli', '-t', '-f', 'DEVICE,TYPE,STATE', 'device',
                match=r'^[^:]+:(?:ethernet|wifi):connected')
    yield check('IPv4 adresi', 'ip', '-br', '-4', 'addr', 'show', 'scope', 'global', match=r'\d+\.\d+\.')
    yield check('Varsayılan rota', 'ip', '-4', 'route', 'show', 'default', match=r'^default ')
    yield check('DNS sunucuları', 'resolvectl', 'dns')
    ok, profiles = run('nmcli', '-g', 'UUID', 'connection', 'show')
    profile = 'zelix-hotspot' if HOTSPOT_ID in profiles.splitlines() else 'Profil yok'
    yield 'Erişim noktası profili', ok, profile if ok else profiles
    if not full:
        return
    yield check('DNS çözümleme', 'getent', 'ahosts', 'google.com')
    yield check('Saat eşitleme', 'timedatectl', 'show', '-p', 'NTPSynchronized', '--value', match='^yes$')
    yield check('Anahtar paketi', 'pacman', '-Q', 'archlinux-keyring')
    yield check('Pacman anahtarlığı', 'stat', '/etc/pacman.d/gnupg/pubring.gpg')
    yield check('Arch aynaları', 'pacman-conf', '-r', 'core', 'Server', match=r'^https?://')
    yield check('Zelix deposu', 'pacman-conf', '-r', 'zelixrepo', 'Server', match=r'^https://')
    for title, url in [('Arch HTTPS', 'https://geo.mirror.pkgbuild.com/core/os/x86_64/core.db'),
                       ('Zelix HTTPS', 'https://github.com/ZelixOS/zelix-repo/releases/download/stable/zelixrepo.db')]:
        yield check(title, 'curl', '-q', '-fsSL', '--max-time', '9', '--proto', '=https',
                    '-o', '/dev/null', '-w', 'HTTP %{http_code}', url, match='HTTP 200')


class Worker(QThread):
    row = pyqtSignal(str, object, str)
    result = pyqtSignal(bool, str)

    def __init__(self, action, full):
        super().__init__()
        self.action = action
        self.full = full

    def run(self):
        if self.action:
            try:
                command = {'share': [HOTSPOT], 'stop': [HOTSPOT, '--stop']}.get(
                    self.action, ['pkexec', HELPER, self.action])
                p = subprocess.run(command, stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, errors='replace')
                self.result.emit(p.returncode == 0, (p.stdout + p.stderr).strip())
            except OSError as exc:
                self.result.emit(False, str(exc))
            return
        for row in checks(self.full):
            self.row.emit(*row)


class TouchTest(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)
        self.points = []
        self.peak = 0
        self.setStyleSheet('background:#121212;color:white')
        layout = QVBoxLayout(self)
        layout.addStretch()
        self.label = QLabel('Köşelere dokunun. Aynı anda iki parmak deneyin.')
        layout.addWidget(self.label, alignment=Qt.AlignmentFlag.AlignCenter)
        close = QPushButton('Testi bitir')
        close.clicked.connect(self.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()

    def event(self, event):
        from PyQt6.QtCore import QEvent
        if event.type() in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd):
            self.points.extend(p.position().toPoint() for p in event.points())
            self.points = self.points[-600:]
            self.peak = max(self.peak, len(event.points()))
            self.label.setText(f'En fazla {self.peak} temas algılandı')
            self.update()
            event.accept()
            return True
        return super().event(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#121212'))
        painter.setPen(QColor('#999999'))
        for x in (55, self.width() - 55):
            for y in (55, self.height() - 55):
                painter.drawEllipse(x - 30, y - 30, 60, 60)
        painter.setBrush(QColor('#ffffff'))
        for point in self.points:
            painter.drawEllipse(point, 7, 7)
        painter.end()


def model_name():
    parts = []
    for field in ('sys_vendor', 'product_name'):
        try:
            value = (Path('/sys/class/dmi/id') / field).read_text(errors='replace').strip()
        except OSError:
            continue
        if value.lower() not in ('', 'default string', 'to be filled by o.e.m.', 'system product name'):
            parts.append(value)
    return ' '.join(parts) or 'Model bilgisi bulunamadı'


def screen_size(screen):
    size = screen.size() * screen.devicePixelRatio()
    return f'{size.width()} × {size.height()} px'


def label(text, role):
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    widget.setObjectName(role)
    widget.setWordWrap(role not in ('title', 'brand'))
    return widget


def section(layout, title):
    frame = QFrame()
    frame.setObjectName('section')
    layout.addWidget(frame)
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 16, 20, 16)
    box.setSpacing(10)
    box.addWidget(label(title, 'heading'))
    return box


class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Zelix SBE Kontrol Merkezi')
        size = QApplication.primaryScreen().availableSize()
        self.resize(min(1020, size.width()), min(700, size.height() - 48))
        self.worker = None
        self.history = []
        self.devices = []
        self.rows = []
        self.buttons = []
        self.setStyleSheet("""
            QWidget { color:#f2f2f2; font-family:"Noto Sans"; font-size:15px }
            Board, QDialog, QMessageBox, QFileDialog, QWidget#page { background:#101010 }
            QTabWidget::pane, QScrollArea { border:0 }
            QScrollArea QLabel { background:transparent }
            QFrame#section { background:#191919; border:1px solid #303030; border-radius:6px }
            QLabel#brand, QLabel#muted { color:#b2b2b2; font-size:14px }
            QLabel#title { font-size:26px; font-weight:600 }
            QLabel#heading { font-size:18px; font-weight:600 }
            QLabel#value { color:#cdcdcd }
            QPushButton { background:#272727; border:1px solid #414141; border-radius:5px;
                          padding:10px 16px; min-height:24px }
            QPushButton:hover { background:#363636 }
            QPushButton#primary { background:#ededed; color:#111; font-weight:600 }
            QPushButton#primary:hover { background:white }
            QPushButton:disabled { color:#888; background:#1c1c1c }
            QPushButton:focus { border-color:#eee }
            QPushButton:pressed { background:#505050 }
            QTabBar::tab { padding:12px 18px; color:#aaa; border-bottom:2px solid #333 }
            QTabBar::tab:hover { background:#202020 }
            QTabBar::tab:selected { color:white; border-bottom:2px solid white }
            QTableWidget, QTextEdit { background:#191919; border:1px solid #303030; padding:6px }
            QTableWidget::item:selected { background:#414141; color:white }
            QToolTip { color:#111; background:white }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)
        top = QHBoxLayout()
        layout.addLayout(top)
        top.addWidget(label('Kontrol Merkezi', 'title'))
        top.addWidget(label('Zelix SBE', 'brand'))
        top.addStretch()
        self.button(top, 'Yenile', lambda: self.start())
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        home = self.page('Genel bakış')
        touch = self.page('Dokunmatik')
        screen = self.page('Ekran')
        network = self.page('Ağ')
        diagnostics = QWidget()
        self.tabs.addTab(diagnostics, 'Tanılama')
        self.status = label('', 'muted')
        layout.addWidget(self.status)

        home.addWidget(label(model_name(), 'heading'))
        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(1, 1)
        home.addLayout(grid)
        home.addStretch()
        self.info = {}
        for i, (name, action) in enumerate((
                ('Dokunmatik', 'Dokunma testi'), ('Ekran', 'Ekranı ayarla'),
                ('Ağ', 'Bağlantıları yönet'), ('Sistem', 'Tanılamayı aç'))):
            line = QFrame()
            line.setFixedHeight(1)
            line.setStyleSheet("background:#303030")
            grid.addWidget(line, 2*i, 0, 1, 3)
            row = 2*i + 1
            grid.addWidget(label(name, 'heading'), row, 0)
            self.info[name] = label('Denetleniyor…', 'value')
            grid.addWidget(self.info[name], row, 1)
            button = QPushButton(action)
            button.clicked.connect(self.touch_test if i == 0 else
                                   lambda _, index=i+1: self.tabs.setCurrentIndex(index))
            grid.addWidget(button, row, 2)

        sensor = section(touch, 'Optik kontrolcü')
        self.controller = label('', 'value')
        sensor.addWidget(self.controller)
        row = QVBoxLayout()
        sensor.addLayout(row)
        self.button(row, 'Tam ekran dokunma testi', self.touch_test, primary=True, always=True)
        self.calibrate = self.button(row, 'Kalibrasyonu aç', self.calibration)
        self.button(row, 'Plasma ayarları', lambda: self.open_panel('kcm_touchscreen'), always=True)
        sensor.addWidget(label('Kalibrasyon ve servis işlemleri için tek bir desteklenen kontrolcü bağlayın. USB bağlantısı değişirse Yenile’ye dokunun.', 'muted'))
        repair = section(touch, 'Sürücü onarımı')
        repair.addWidget(label('Bu işlemler yönetici onayı gerektirir. Onarım sırasında dokunma kesilebilir.', 'muted'))
        self.restart = self.button(repair, 'Dokunmatik servisini yeniden başlat', self.restart_touch)
        self.button(repair, 'Sürücüyü çevrimdışı yeniden kur',
                    lambda: self.repair('reinstall', 'Yerel zelix-touchdrv paketi yeniden kurulacak.'))
        touch.addStretch()

        display = section(screen, 'Bağlı ekranlar')
        self.monitors = label('', 'value')
        display.addWidget(self.monitors)
        display.addWidget(label('Çözünürlük, ölçek, yön ve yenileme hızını Plasma ekran ayarlarında değiştirebilirsiniz.', 'muted'))
        self.button(display, 'Çözünürlük ve döndürme', lambda: self.open_panel('kcm_kscreen'), True, True)
        self.button(display, 'Dokunmatik ekran eşleştirme', lambda: self.open_panel('kcm_touchscreen'), always=True)
        screen.addStretch()
        self.tabs.currentChanged.connect(self.update_screens)

        links = section(network, 'Ethernet ve Wi-Fi')
        self.connections = label('', 'value')
        links.addWidget(self.connections)
        self.button(links, 'Ağ bağlantılarını düzenle', lambda: self.open_panel('kcm_networkmanagement'), True, True)
        self.button(links, 'Ağ ve DNS servislerini yeniden başlat',
                    lambda: self.repair('network', 'Ağ bağlantıları kısa süre kesilecek.'))
        share = section(network, 'Wi-Fi erişim noktası')
        self.ap = label('', 'muted')
        share.addWidget(self.ap)
        share.addWidget(label('Ethernet bağlantısını paylaşmak için AP destekli bir Wi-Fi adaptörü gerekir. Parola yalnızca açılışta gösterilir.', 'muted'))
        self.hotspot = self.button(share, 'Paylaşımı başlat', self.toggle_hotspot)
        network.addStretch()

        diag = QVBoxLayout(diagnostics)
        diag.addWidget(label('Tam tarama DNS, Arch ve Zelix depo erişimini de sınar. Ayrıntılar için bir satır seçin.', 'muted'))
        split = QHBoxLayout()
        diag.addLayout(split, 1)
        self.table = QTableWidget(0, 2)
        self.table.horizontalHeader().hide()
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 125)
        self.table.verticalHeader().setDefaultSectionSize(45)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.table.currentCellChanged.connect(self.show_detail)
        split.addWidget(self.table)
        split.addWidget(self.details)
        bottom = QHBoxLayout()
        diag.addLayout(bottom)
        self.button(bottom, 'Tam tarama', lambda: self.start(full=True), primary=True)
        if LIVE.exists():
            self.button(bottom, 'Depoları yenile', lambda: self.repair('sync', 'Pacman depo verilerini indirecek.'))
        self.button(bottom, 'Raporu kaydet…', self.save)
        self.start()

    def page(self, name):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        page.setObjectName('page')
        scroll.setWidget(page)
        self.tabs.addTab(scroll, name)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(1, 14, 1, 1)
        layout.setSpacing(14)
        return layout

    def button(self, box, title, slot, primary=False, always=False):
        button = QPushButton(title)
        if primary:
            button.setObjectName('primary')
        button.clicked.connect(slot)
        box.addWidget(button)
        if not always:
            self.buttons.append(button)
        return button

    def update_screens(self):
        screens = QApplication.screens()
        self.monitors.setText('\n'.join(
            f'{s.name()}  ·  {screen_size(s)}  ·  {s.refreshRate():.1f} Hz' for s in screens))
        self.info['Ekran'].setText(screen_size(QApplication.primaryScreen()))

    def open_panel(self, panel):
        try:
            subprocess.Popen(['/usr/bin/kcmshell6', panel])
        except OSError as exc:
            QMessageBox.warning(self, 'Plasma ayarları', str(exc))

    def toggle_hotspot(self):
        if self.sharing:
            self.repair('stop', 'Erişim noktası kapanacak ve bağlı cihazların bağlantısı kesilecek.')
        else:
            self.repair('share', 'zelix-hotspot ağı oluşturulacak. Mevcut Wi-Fi bağlantısı kesilebilir.')

    def summary(self):
        data = {name: (state == 'Geçti', detail) for name, state, detail in self.rows}
        description = ('USB durumu bilinmiyor' if any(n == 'Optik kontrolcü' and state == 'Bilinmiyor'
                       for n, state, _ in self.rows) else 'Kontrolcü bulunamadı')
        if len(self.devices) > 1:
            description = f'{len(self.devices)} kontrolcü bağlı · Tek cihaz bağlayın'
        elif self.devices:
            names = []
            for device in self.devices:
                active = data['Servis · ' + device][0]
                names.append(f'{device[-1]} kamera · ' + ('Servis etkin' if active else 'Servisi inceleyin'))
            description = ' / '.join(names)
        self.controller.setText(description)
        self.info['Dokunmatik'].setText(description)
        _, devices = data['Ağ bağlantıları']
        connected = []
        for device in devices.splitlines():
            fields = device.split(':')
            if len(fields) == 3 and fields[2] == 'connected':
                if fields[1] in ('ethernet', 'wifi'):
                    connected.append(('Wi-Fi' if fields[1] == 'wifi' else 'Ethernet') + ' · ' + fields[0])
        links = '  /  '.join(connected) or 'Etkin bağlantı bulunamadı'
        if not data['NetworkManager'][0]:
            links = 'NetworkManager çalışmıyor'
        self.info['Ağ'].setText(links)
        self.connections.setText(links)
        known, profiles = data['Erişim noktası profili']
        self.sharing = profiles == 'zelix-hotspot'
        self.hotspot.setEnabled(known and Path(HOTSPOT).is_file())
        self.hotspot.setText('Paylaşımı durdur' if self.sharing else 'Paylaşımı başlat')
        self.ap.setText(('zelix-hotspot profili mevcut' if self.sharing else 'Paylaşım kapalı')
                        if self.hotspot.isEnabled() else 'Erişim noktası aracı veya NetworkManager kullanılamıyor.')
        self.info['Sistem'].setText('Linux ' + os.uname().release)
        self.update_screens()

    def start(self, action=None, full=False):
        if not action:
            self.table.setRowCount(0)
            self.rows = []
            self.devices = []
            self.details.clear()
        for button in self.buttons:
            button.setEnabled(False)
        self.status.setText('İşlem sürüyor…' if action else 'Donanım ve ağ denetleniyor…')
        self.worker = Worker(action, full)
        self.worker.row.connect(self.add_row)
        self.worker.result.connect(self.record_result)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            event.ignore()
            self.status.setText('İşlem tamamlandıktan sonra kapatabilirsiniz.')

    def add_row(self, name, ok, detail):
        if name == 'Optik kontrolcü':
            self.devices = controllers(detail) if ok else []
        state = 'Geçti' if ok else 'İncele' if ok is False else 'Bilinmiyor'
        row = len(self.rows)
        self.rows.append((name, state, detail))
        self.table.insertRow(row)
        item = QTableWidgetItem(state)
        item.setForeground(QColor('#ababab' if ok else '#ffffff'))
        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setItem(row, 1, item)
        if row == 0:
            self.table.setCurrentCell(0, 0)

    def show_detail(self, row, *_):
        if row >= 0:
            name, state, detail = self.rows[row]
            self.details.setPlainText(f'{name} · {state}\n\n{detail.strip()}')

    def finished(self):
        for b in self.buttons:
            b.setEnabled(True)
        for b in (self.restart, self.calibrate):
            b.setEnabled(len(self.devices) == 1)
        if not self.worker.action:
            self.summary()
        count = sum(state != 'Geçti' for _, state, _ in self.rows)
        self.status.setText(f'{len(self.rows)} kontrol tamamlandı  ·  {count} sonuç incelenmeli')
        if self.worker.action:
            title, text = self.last_result
            message = QMessageBox(self)
            message.setWindowTitle(title)
            message.setTextFormat(Qt.TextFormat.PlainText)
            message.setText(text[-900:] or title)
            message.exec()
            message.deleteLater()
            self.last_result = None
            self.start()

    def record_result(self, ok, text):
        title = 'İşlem tamamlandı' if ok else 'İşlem başarısız veya iptal edildi'
        if self.worker.action in ('share', 'stop'):
            self.last_result = title, text
            return
        self.history.append(f'{self.worker.action} · {title}\n{text}')
        self.last_result = title, text

    def touch_test(self):
        dialog = TouchTest(self)
        dialog.showFullScreen()
        dialog.exec()
        self.history.append(f'Dokunma testi · En fazla {dialog.peak} temas')
        dialog.deleteLater()

    def calibration(self):
        path = f'/usr/bin/{self.devices[0]}/OpticalCalibrationTool.x86_64'
        try:
            subprocess.Popen([path])
        except OSError as exc:
            QMessageBox.warning(self, 'Kalibrasyon', str(exc))

    def restart_touch(self):
        self.repair(self.devices[0], 'Dokunmatik bağlantısı kısa süre kesilecek.')

    def repair(self, action, prompt):
        if QMessageBox.question(self, 'Devam edilsin mi?', prompt,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.start(action)

    def save(self):
        target = QFileDialog.getExistingDirectory(self, 'USB bellek veya rapor klasörü seçin')
        if not target:
            return
        try:
            with tempfile.NamedTemporaryFile('w', dir=target, prefix='Zelix-SBE-', suffix='.txt',
                                             delete=False, encoding='utf-8') as report:
                print(datetime.now().astimezone().isoformat(), file=report)
                for name, state, detail in self.rows:
                    print(f'\n{name} · {state}\n{detail}', file=report)
                print(*self.history, sep='\n', file=report)
                report.flush()
                os.fsync(report.fileno())
            QMessageBox.information(self, 'Yerel rapor', report.name + '\nAğ ve donanım bilgilerini paylaşmadan önce kontrol edin.')
        except OSError as exc:
            QMessageBox.warning(self, 'Rapor yazılamadı', str(exc))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    board = Board()
    board.show()
    sys.exit(app.exec())
