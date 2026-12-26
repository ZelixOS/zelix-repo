# ZelixOS SBE adaptation of the AUR eta-touchdrv-git package.
pkgname=zelix-touchdrv
conflicts=(eta-touchdrv-git eta-touchdrv)
epoch=1
pkgver=0.5.1.r60.gbcaa798
pkgrel=4
pkgdesc='ZelixOS SBE optical touch driver for two- and four-camera FATIH boards'
arch=(x86_64)
url=https://github.com/ZelixOS/zelix-touchdrv
license=(GPL-3.0-or-later)
depends=(dkms usbutils kmod systemd libx11)
makedepends=(git)
options=(!strip !debug)
source=("git+https://gitlab.com/vrdons/eta-touchdrv.git#commit=bcaa79863fff06d93a1a582b75b4ba9513feb45e"
        touchdrv_launcher zelix-touchdrv@.service 60-zelix-touchdrv.rules)
sha256sums=('SKIP'
            'dd0a09ae4f70405effb1c20a7c0ad9db3f4e2ada1e90fb2c80f96839c004b500'
            '1edcf632e9975f1659e1465c13902b323a6f8d817faba9f662781149f332e01c'
            '05a3d8c8bb2f8a19530951fb2564f5d40a2242d1c4f8003fe56a5eceb34d8b17')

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
    install -Dm755 "$srcdir/touchdrv_launcher" "$pkgdir/usr/bin/touchdrv_launcher"
    install -Dm644 -t "$pkgdir/usr/lib/systemd/system" "$srcdir/$pkgname@.service"
    install -Dm644 -t "$pkgdir/usr/lib/udev/rules.d" "$srcdir/60-$pkgname.rules"
    install -Dm644 debian/eta-touchdrv.modules-load.conf "$pkgdir/usr/lib/modules-load.d/$pkgname.conf"
    install -Dm644 -t "$pkgdir/usr/share/doc/$pkgname" README.md debian/copyright
}
