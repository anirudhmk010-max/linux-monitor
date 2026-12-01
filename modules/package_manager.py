import shutil

PACKAGE_MANAGERS = {
    "kali": "apt",
    "ubuntu": "apt",
    "debian": "apt",
    "linuxmint": "apt",
    "rocky": "dnf",
    "rhel": "dnf",
    "fedora": "dnf",
    "centos": "dnf",
    "arch": "pacman",
    "manjaro": "pacman",
    "opensuse": "zypper"
}


def detect_package_manager(distro_id):
    print("\n===== PACKAGE MANAGER DETECTION =====")

    manager = PACKAGE_MANAGERS.get(distro_id.lower())

    if manager is None:
        print("Unsupported distribution:", distro_id)
        return None

    if shutil.which(manager):
        print("Distribution:", distro_id)
        print("Package Manager:", manager.upper())
        print("Command:", manager)
        return manager

    print("Required package manager is not installed:", manager)
    return None


if __name__ == "__main__":
    detect_package_manager("kali")
