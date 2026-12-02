# Chess Offline 1.0

Ứng dụng cờ vua offline chạy cục bộ trên **Haiku OS** (và Windows/Linux/macOS), sử dụng hoàn toàn thư viện chuẩn của Python 3 (không cần cài đặt gói bên thứ ba).

## Tính năng chính
- Tự động nhận diện giao diện: ưu tiên `tkinter` nếu có, tự động chuyển sang giao diện web cục bộ (`http://127.0.0.1:8765/`) trên Haiku OS và mở bằng **WebPositive**.
- Đầy đủ luật cờ vua chuẩn quốc tế: nhập thành, bắt tốt qua đường, phong cấp, chiếu tướng, chiếu hết, hòa cờ (pat, thiếu lực lượng, luật 50 nước).
- 3 cấp độ Bot AI (Minimax + Alpha-Beta Pruning): Dễ (~800 Elo), Trung bình (~1200 Elo), Khó (~1600 Elo).
- Hỗ trợ chơi tự do (có đi lại, gợi ý nước đi) hoặc chơi tính giờ (cộng giây mỗi nước), lật bàn cờ, đổi giao diện bàn cờ và xuất file PGN.

## Cách chạy trên Haiku OS
```bash
git clone https://github.com/akacua5806/Chess_offline.git
cd Chess_offline
python3 main.py
```

## Chạy kiểm thử tự động
```bash
python3 -m unittest discover -s tests
```
