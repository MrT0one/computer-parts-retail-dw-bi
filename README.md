# PTIT — Thực tập Tốt nghiệp Thạc sĩ Kỹ thuật (Hệ thống thông tin)

## Đề tài: Nghiên cứu, thiết kế và đánh giá mô hình kho dữ liệu hỗ trợ phân tích hoạt động kinh doanh bán lẻ linh kiện máy tính
*(Design and Experimental Evaluation of a Data Warehouse and Business Intelligence Framework for Computer-Parts Retail Management)*

- **Học viên thực hiện**: Lâm Thành Trung (`B25CHHT117`)
- **Chuyên ngành**: Hệ thống thông tin — Trình độ Thạc sĩ
- **Giảng viên hướng dẫn**: TS. Nguyễn Tất Thắng
- **Đơn vị**: Khoa Đào tạo Sau đại học — Học viện Công nghệ Bưu chính Viễn thông (PTIT)
- **Thời gian thực tập**: 22/11/2026 – 03/01/2027 (06 tuần)

## 1. Tổng quan & Câu hỏi nghiên cứu

- **Mục tiêu**: Thiết kế và triển khai song song cấu hình đối chứng **OLTP 3NF (B0)** và **Kho dữ liệu Star Schema theo phương pháp 4 bước Kimball (M1)** trên PostgreSQL, tích hợp cổng kiểm soát chất lượng dữ liệu (**DQ Gate**), trực quan hóa **Power BI Desktop** và ứng dụng Web BI chạy trên cả **macOS** và **Windows 11**.
- **Tập dữ liệu thực nghiệm chính**: *Olist Brazilian E-Commerce Public Dataset* (Kaggle, `04/09/2016 – 17/10/2018`: **99.441** đơn hàng, **112.650** dòng chi tiết, **32.951** SKU thuộc 74 danh mục, **96.096** khách hàng duy nhất, **103.886** giao dịch thanh toán, đơn vị `BRL`).

| Mã | Câu hỏi nghiên cứu | Kết quả kiểm chứng (Olist — PostgreSQL) |
| :---: | :--- | :--- |
| **RQ1** | Thiết kế mô hình chiều thế nào để bảo đảm độ đúng KPI và tránh cộng dồn trùng? | Chốt mức hạt `dw.fact_sales` tại 01 dòng chi tiết (`order_item_id`) và tách nhánh `oltp.payments` giúp khớp **100%** 05 KPI, loại bỏ bẫy JOIN **+4,50%** (+694.245,31 BRL). |
| **RQ2** | Star Schema (M1) khác gì OLTP 3NF (B0) về kết quả và tốc độ trên Q1–Q5? | Kết quả khớp **100%** từng dòng; M1 nhanh hơn ở **5/5** truy vấn (**1,09× – 2,13×**, cao nhất tại Q5 giảm từ 112,96 ms xuống 52,93 ms). |
| **RQ3** | Các lỗi dữ liệu (E1–E4) tác động định lượng thế nào đến KPI? | Tỷ lệ lỗi 1%–3% làm lệch doanh thu **-2,58% đến +3,66%** (E4 lệch **+0,51 đ%** tỷ trọng tiền hàng). DQ Gate chặn 100% lỗi tại Staging. |

## 2. Kiến trúc Hệ thống & Mô hình dữ liệu

Chi tiết thiết kế 4 phân tầng được mô tả tại [`docs/architecture.md`](docs/architecture.md):

![Kiến trúc ETL, DQ Gate và BI](results/figures/fig3_3_etl_dq_architecture.png)

### Lược đồ OLTP 3NF (B0) và Star Schema Kimball (M1)

![ERD OLTP 3NF](results/figures/fig3_1_erd_oltp_3nf.png)

![Star Schema Kimball](results/figures/fig3_2_star_schema.png)

## 3. Kết quả thực nghiệm & Biểu đồ (Olist — PostgreSQL)

### 3.1. Đối soát nguồn – đích và bẫy JOIN thanh toán

| Hạng mục đối soát | Nguồn OLTP (B0) | Kho Star Schema (M1) | Chênh lệch |
| :--- | ---: | ---: | :---: |
| Tổng đơn có dòng hàng / Dòng chi tiết | 98.666 / 112.650 | 98.666 / 112.650 | 0 (Khớp 100%) |
| Số đơn hoàn tất (`Completed`) | 96.478 | 96.478 | 0 (Khớp 100%) |
| Tổng doanh thu (`BRL`) | 15.419.773,75 | 15.419.773,75 | 0,00 BRL |
| Tổng tiền hàng thuần (`BRL`) | 13.221.498,11 | 13.221.498,11 | 0,00 BRL |
| AOV / Tỷ trọng tiền hàng / Khách quay lại | 159,83 / 85,74% / 3,00% | 159,83 / 85,74% / 3,00% | 0% |
| Bẫy JOIN thêm `oltp.payments` | 16.114.019,06 | Đã loại trừ ở M1 | **+4,50%** |

### 3.2. Xu hướng doanh thu & Top 8 danh mục Olist

![Xu hướng doanh thu theo tháng](results/figures/fig3_4_monthly_revenue_profit.png)

![Top 8 danh mục Olist](results/figures/fig3_5_category_revenue_margin.png)

### 3.3. So sánh hiệu năng truy vấn Q1–Q5 (B0 vs M1) & Tác động lỗi DQ (E1–E4)

| Truy vấn | OLTP B0 (ms) | Star M1 (ms) | Tốc độ (B0/M1) | Khớp kết quả |
| :---: | ---: | ---: | :---: | :---: |
| **Q1** | 68,37 | 42,31 | **1,62×** | 100% |
| **Q2** | 36,39 | 20,49 | **1,78×** | 100% |
| **Q3** | 107,61 | 90,73 | **1,19×** | 100% |
| **Q4** | 189,51 | 173,65 | **1,09×** | 100% |
| **Q5** | 112,96 | 52,93 | **2,13×** | 100% |

![So sánh hiệu năng Q1-Q5](results/figures/fig3_6_query_benchmark_b0_m1.png)

![Tác động lỗi chất lượng dữ liệu E1-E4](results/figures/fig3_7_dq_error_impact.png)

## 4. Cấu trúc thư mục dự án

```text
.
├── bao_cao_theo_tuan/     # Báo cáo tích lũy Tuần 01–06 và B25CHHT117_BaoCaoTTTN_Final.pdf
├── configs/               # Tham số cấu hình thực nghiệm
├── data/raw/              # Dữ liệu mẫu phục vụ kiểm thử đơn vị (unittest)
├── docs/                  # Tài liệu kiến trúc 4 phân tầng OLTP, DQ Gate, Star Schema & BI
├── nhat_ky_tuan/          # Nhật ký cập nhật Tuần 01–06 theo mẫu PTIT
├── powerbi/               # Công thức DAX, Power Query M và Theme JSON
├── results/               # 07 sơ đồ & biểu đồ Olist (Hình 3.1–3.7) và summary_metrics.json
├── scripts/               # Script cài đặt PostgreSQL, nạp Olist và chạy Web App (macOS & Win 11)
├── sql/                   # Script DDL B0/M1, ETL + DQ Gate, Q1–Q5, E1–E4, Views & App
├── src/                   # Mã nguồn kiểm chứng đối soát và benchmark
├── tests/                 # Kiểm thử tự động (unittest)
├── webapp/                # Ứng dụng quản lý & dashboard BI (Flask + PostgreSQL)
├── run_macos.sh           # Khởi chạy 1 lệnh trên macOS
├── run_win11.bat          # Khởi chạy 1 nhấp chuột trên Windows 11
├── requirements.txt       # Thư viện Python phụ thuộc
└── README.md              # Tài liệu tổng quan dự án
```

## 5. Khởi chạy nhanh (macOS & Windows 11)

Yêu cầu: đã cài **Python 3.10+** và **PostgreSQL 16/17/18** đang chạy cục bộ.

**Trên macOS (Terminal):**
```bash
git clone https://github.com/MrT0one/computer-parts-retail-dw-bi.git
cd computer-parts-retail-dw-bi
bash run_macos.sh
```

**Trên Windows 11 (nhấp đúp `run_win11.bat` hoặc chạy CMD/PowerShell):**
```bat
git clone https://github.com/MrT0one/computer-parts-retail-dw-bi.git
cd computer-parts-retail-dw-bi
run_win11.bat
```

Hệ thống tự tạo CSDL `retail_dw`, tải và nạp 6 bảng **Olist** vào PostgreSQL rồi mở trình duyệt tại `http://127.0.0.1:8000` (`admin / admin123`, `nhanvien / staff123`).

## 6. Tiến độ thực hiện 06 tuần

| Tuần | Thời gian | Nội dung hoàn thành | Tài liệu |
| :---: | :---: | :--- | :--- |
| **Tuần 1** | 23/11 – 29/11/2026 | Tổng quan OLTP/OLAP, Kimball, DQ; chốt 05 KPI & RQ1–RQ3 | `Tuan01.pdf` |
| **Tuần 2** | 30/11 – 06/12/2026 | Thiết kế ERD 3NF (B0), Star Schema (M1), Data Dictionary, Q1–Q5 | `Tuan02.pdf` |
| **Tuần 3** | 07/12 – 13/12/2026 | Nạp 6 bảng Olist vào PostgreSQL; triển khai ETL + DQ Gate; đối soát 100% | `Tuan03.pdf` |
| **Tuần 4** | 14/12 – 20/12/2026 | Kết nối Power BI & Web BI, dựng 05 KPI & biểu đồ Olist; đối chiếu SQL | `Tuan04.pdf` |
| **Tuần 5** | 21/12 – 27/12/2026 | Đo hiệu năng Q1–Q5 trên PostgreSQL kèm EXPLAIN; thí nghiệm lỗi E1–E4 | `Tuan05.pdf` |
| **Tuần 6** | 28/12 – 03/01/2027 | Thảo luận RQ1–RQ3, hoàn thiện Báo cáo Final & đóng gói đa nền tảng | `Final.pdf` |
