# ZelixOS SBE adaptation of the AUR eta-touchdrv-git package.
pkgname=zelix-touchdrv
conflicts=(eta-touchdrv-git eta-touchdrv)
epoch=1
pkgver=0.5.1.r60.gbcaa798
pkgrel=3
pkgdesc='ZelixOS SBE optical touch driver for two- and four-camera FATIH boards'
arch=(x86_64)
url=https://github.com/ZelixOS/zelix-touchdrv
license=(GPL-3.0-or-later)
depends=(dkms usbutils systemd libx11)
makedepends=(git)
options=(!strip !debug)
source=("git+https://gitlab.com/vrdons/eta-touchdrv.git#commit=bcaa79863fff06d93a1a582b75b4ba9513feb45e")
sha256sums=('SKIP')

package() {
    cd "$srcdir/eta-touchdrv"
    local tree="$pkgdir/usr/src/$pkgname-$pkgver" type
    install -Dm644 -t "$tree" src/{Makefile,OpticalDrv.c} dkms.conf
    install -Dm644 src/include/OpticalDrv.h "$tree/include/OpticalDrv.h"
    sed -i -e '/^CLEAN=/d' -e "s/^PACKAGE_NAME=.*/PACKAGE_NAME=\"$pkgname\"/" \
        -e "s/#MODULE_VERSION#/$pkgver/" "$tree/dkms.conf"

    for type in touch2 touch4; do
        install -Dm755 -t "$pkgdir/usr/bin/$type" bin/"$type"/*.x86_64
    done
    install -Dm755 touchdrv_launcher "$pkgdir/usr/bin/touchdrv_launcher"
    local service="$pkgdir/usr/lib/systemd/system/$pkgname@.service"
    install -Dm644 debian/eta-touchdrv@.service "$service"
    sed -i -e 's/Description=ETA/Description=ZelixOS SBE/' \
        -e 's/After=lightdm.service/After=systemd-modules-load.service/' \
        -e 's/StartLimitIntervalSec=0/StartLimitIntervalSec=60\nStartLimitBurst=5/' "$service"
    local rules="$pkgdir/usr/lib/udev/rules.d/60-$pkgname.rules"
    install -Dm644 debian/eta-touchdrv.udev "$rules"
    sed -i "s/eta-touchdrv@/$pkgname@/g" "$rules"
    install -Dm644 debian/eta-touchdrv.modules-load.conf "$pkgdir/usr/lib/modules-load.d/$pkgname.conf"
    install -Dm644 -t "$pkgdir/usr/share/doc/$pkgname" README.md debian/copyright
}
