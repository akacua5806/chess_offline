import argparse
import sys


def _tk_available() -> bool:
    try:
        import tkinter
    except ImportError:
        return False
    try:  # có thể import được nhưng không mở được cửa sổ (không có màn hình...)
        root = tkinter.Tk()
        root.destroy()
    except Exception:
        return False
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Chess Offline 1.0")
    parser.add_argument("--web", action="store_true", help="Chạy giao diện web cục bộ")
    parser.add_argument("--tk", action="store_true", help="Bắt buộc chạy giao diện tkinter")
    parser.add_argument("--port", type=int, default=0, help="Cổng HTTP cục bộ (mặc định: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Không tự động mở trình duyệt")
    args = parser.parse_args(argv)

    use_web = args.web
    if not use_web:
        if _tk_available():
            try:
                from chessapp.ui.app import run
                run()
                return 0
            except Exception:
                if args.tk:
                    raise
        if args.tk:
            print("Không dùng được tkinter trên máy này.")
            print(" - Ubuntu/Debian: sudo apt install python3-tk | macOS: brew install python-tk")
            print(" - Haiku / hệ thống không có tkinter: chạy python3 main.py --web")
            return 1
        print("Không tìm thấy tkinter -> chuyển sang giao diện web cục bộ (vẫn 100% offline).")
        use_web = True

    from chessapp.web.server import run_web
    run_web(port=args.port, launch_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
