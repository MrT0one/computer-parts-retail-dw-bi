# Computer-Parts Retail Data Warehouse & BI

Đề tài thực tập tốt nghiệp Thạc sĩ Hệ thống thông tin (PTIT) — Lâm Thành Trung (`B25CHHT117`), GVHD: TS. Nguyễn Tất Thắng.

## Cấu trúc thư mục

```text
.
├── bao_cao_theo_tuan/     # Báo cáo tiến độ Tuần 01–06 và bản Final
├── configs/               # Cấu hình tham số thực nghiệm
├── data/raw/              # Bộ dữ liệu minh họa bán lẻ linh kiện
├── docs/                  # Tài liệu kiến trúc hệ thống
├── nhat_ky_tuan/          # Nhật ký thực tập Tuần 01–06 (PDF)
├── powerbi/               # DAX measures, Power Query M và Theme JSON
├── results/               # Biểu đồ (Hình 3.1–3.7) và số liệu tổng hợp JSON
├── scripts/               # Script cài đặt PostgreSQL, nạp Olist và chạy Web App
├── sql/                   # DDL (B0/M1), ETL + DQ Gate, Q1–Q5, E1–E4, Views
├── src/                   # Script sinh dữ liệu và chạy đối soát/benchmark SQLite
├── tests/                 # Kiểm thử đối soát (unittest)
└── webapp/                # Ứng dụng quản lý bán lẻ và dashboard BI (Flask)
```

## Khởi chạy

```bash
# Cài thư viện và chạy unit test đối soát
pip install -r requirements.txt
python3 -m unittest discover -s tests -v

# Triển khai PostgreSQL & chạy Web App trên macOS
bash run_macos.sh

# Hoặc nạp bộ dữ liệu Olist Brazilian E-Commerce (Kaggle)
bash scripts/download_olist_macos.sh
```
