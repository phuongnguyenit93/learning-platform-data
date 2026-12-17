# Chuẩn bị kỳ, phiên bản và tiền tệ báo cáo cho bộ số liệu hợp nhất mẫu

## 1. Vì sao bước chuẩn bị quyết định độ tin cậy của báo cáo tập đoàn?

Trong **SAP S/4HANA for Group Reporting**, kết quả hợp nhất phụ thuộc trước hết vào việc mọi đơn vị dùng **đúng kỳ**, **đúng consolidation version**, **đúng consolidation group** và **đúng loại tiền tệ**. Một đơn vị có thể gửi dữ liệu kế toán hoàn toàn cân đối nhưng vẫn làm báo cáo tập đoàn sai nếu dùng số liệu tháng trước, báo cáo nhầm phiên bản kế hoạch hoặc quy đổi USD sang VND bằng tỷ giá của kỳ khác. Sai lệch còn có thể bị che đi khi một khoản chênh được đẩy vào **currency translation adjustment (CTA)** mà không kiểm chứng nguồn dữ liệu.

Bài học thuộc chương **Báo cáo tập đoàn** của module `SAP_FUNCTIONAL`. Người học sẽ kết nối dữ liệu nguồn từ **FI/Universal Journal**, phân loại **financial statement item (FS item)**, kiểm kỳ kế toán, kết chuyển số dư, thiết lập phiên bản và tiền tệ báo cáo, rồi đối chiếu kết quả chuẩn bị cho bước hợp nhất. Mục tiêu sau bài:

1. Định nghĩa bộ khóa **fiscal year/period × consolidation version × consolidation group × consolidation unit × FS item × currency** trước khi xử lý dữ liệu.
2. Chuẩn bị cùng một báo cáo mẫu cho hai đơn vị có **local currency khác nhau**, xác định tỷ giá theo nhóm khoản mục và tính được **CTA** minh họa.
3. Phân biệt **local currency**, **group/reporting currency**, **document currency** và số liệu đã quy đổi; tránh cộng các đồng tiền chưa quy đổi.
4. Phân biệt **bộ dữ liệu chuẩn bị và cộng ngang sau quy đổi** với **kết quả hợp nhất cuối cùng sau loại trừ nội bộ và consolidation of investments**.
5. Truy vết sai lệch về dữ liệu nguồn, mapping FS item, kỳ chốt, phiên bản, loại tỷ giá, currency translation task và trạng thái xử lý.

Tên group, unit, version và FS item trong bài là **mã giả định để học**. Mỗi tenant có thiết kế consolidation area, phương pháp quy đổi, data monitor/consolidation monitor, quy tắc kiểm tra, số kỳ đặc biệt và phân quyền riêng. Giao diện có thể khác giữa các release SAP S/4HANA và Fiori app; không coi một tên field hoặc task ở ví dụ là cấu hình bắt buộc trên mọi hệ thống. Bài tập không thay thế chính sách hợp nhất được đơn vị phê duyệt theo chuẩn mực kế toán áp dụng.

## 2. Bộ tham số bắt buộc trước khi chạy dữ liệu

### 2.1. Phân biệt đối tượng và ý nghĩa

| Đối tượng | Ý nghĩa thực hành | Lỗi phổ biến khi thiếu kiểm soát |
|---|---|---|
| **Consolidation group** | Phạm vi tập đoàn/nhóm công ty cần báo cáo | Truy nhóm khác hoặc thiếu một đơn vị |
| **Consolidation unit** | Đơn vị đóng góp dữ liệu hợp nhất, có thể ánh xạ với company code/hệ thống nguồn | Nhầm đơn vị với một company code hoặc bỏ đơn vị dữ liệu ngoài SAP |
| **Fiscal year và period** | Kỳ báo cáo của dữ liệu nguồn và kỳ xử lý hợp nhất | P10 bị đưa vào P11; dùng YTD như dòng biến động tháng |
| **Consolidation version** | Bộ dữ liệu/giả định xử lý được dùng khi chạy và trình bày báo cáo | Lẫn Actual với Budget/Simulation |
| **Local currency** | Tiền tệ mà đơn vị cung cấp/ghi nhận số liệu theo cấu hình | Cộng VND trực tiếp với USD |
| **Group currency** | Đồng tiền được dùng để hợp nhất và trình bày số liệu tập đoàn trong case | Báo cáo USD bị đặt nhãn VND hoặc ngược lại |
| **Document/transaction currency** | Tiền của nghiệp vụ gốc ở FI, không nhất thiết bằng local currency | Lấy số USD của giao dịch nguồn thay cho giá trị local của unit |
| **FS item và breakdown** | Phân loại B/S, P&L, equity, movement type/subitem, partner unit... để xử lý hợp nhất | Khoản mục bị map nhầm, số dư cân nhưng logic quy đổi sai |
| **Exchange-rate type/date** | Quy tắc chọn tỷ giá closing, average, historical hoặc phương pháp khác theo FS item | Dùng một tỷ giá cho tất cả equity và P&L |
| **Task status / run ID** | Bằng chứng data collection, validation, currency translation, consolidation tasks đã chạy | Báo cáo lấy kết quả cũ sau khi số nguồn thay đổi |

**Lưu ý thuật ngữ:** trong triển khai thực tế, cấu hình currency có thể gắn với group, version, ledger hoặc thiết lập báo cáo tùy thiết kế SAP; luôn **đọc cấu hình hiệu lực** thay vì kết luận chỉ từ tên màn hình. Đối tượng **consolidation unit** cũng không tự động đồng nhất với `company code`; có thể cần mapping, data collection hoặc các nguồn ngoài SAP.

### 2.2. Ba “đồng hồ” cần thống nhất

Một báo cáo có thể đồng thời có:

- **Ngày phát sinh/ngày hạch toán của giao dịch** trong FI, ví dụ 28/11/2026.
- **Kỳ hợp nhất** đang chạy, ví dụ fiscal year **2026**, period **11** với cutoff **30/11/2026**.
- **Thời điểm trích xuất, nạp và đóng băng snapshot**, ví dụ dữ liệu được trích 01/12/2026 lúc 02:00 theo múi giờ hệ thống.

Nếu sổ nguồn được chốt theo P11 nhưng trích xuất trước khi bút toán cuối kỳ được post, số liệu **đúng nhãn P11 mà thiếu chứng từ**. Ngược lại, một journal post vào P12 không được tự mang vào P11 chỉ vì nhập dữ liệu đầu tháng 12. Cần kiểm theo **posting period, fiscal calendar, posting status và thời điểm snapshot**, kèm timezone thực tế khi đối soát log.

## 3. Bộ dữ liệu hợp nhất mẫu: hai đơn vị và một kỳ

### 3.1. Tham số đã chốt

| Trường | Giá trị bài tập |
|---|---|
| Consolidation group | `GRP-TRAIN` |
| Fiscal year / period | **2026 / 11** |
| Kỳ dữ liệu cân đối kế toán | Số dư tại **30/11/2026** |
| Số liệu P&L | **Lũy kế từ 01/01 đến 30/11/2026 (YTD)** |
| Consolidation version thực hiện | `V-ACT` — Actual |
| Phiên bản để đối chiếu, không được trộn | `V-BUD` — Budget; `V-SIM` — mô phỏng |
| Group currency | **VND** |
| Consolidation unit Việt Nam | `CU-VN`, local currency **VND** |
| Consolidation unit nước ngoài | `CU-US`, local currency **USD** |
| Nguyên tắc phạm vi | Cả hai unit cùng thuộc `GRP-TRAIN` trong bài, không có khoản nội bộ hay goodwill được đưa vào bộ số liệu minh họa |
| Giá trị quy đổi | Dùng đơn vị tiền chính xác theo bảng, không làm tròn lên triệu khi tính |

**Ranh giới kế toán:** bảng của hai đơn vị dùng để luyện **chuẩn bị/đồng nhất dữ liệu và cộng ngang sau quy đổi** (*pre-consolidation aggregation*). Chưa thực hiện loại trừ khoản đầu tư vào công ty con, vốn chủ sở hữu tại ngày mua, intercompany balances, lợi nhuận chưa thực hiện hay quyền lợi không kiểm soát. Vì thế các tổng ở bài **chưa được gọi là báo cáo hợp nhất chính thức**. Với thực tế có ownership và intercompany, phải bổ sung consolidation of investments và elimination theo chính sách áp dụng.

### 3.2. Bảng cân đối và P&L của `CU-VN`

Đơn vị `CU-VN` đã chốt P11 Actual bằng **VND**. Tất cả số tiền dưới đây tính bằng **triệu VND**, chỉ để bảng dễ đọc; khi nạp hệ thống cần xác nhận scale/currency unit chính xác.

| Khoản mục / FS item minh họa | Nhóm | Giá trị (triệu VND) |
|---|---|---:|
| Cash | Tài sản | 100 |
| Trade receivables | Tài sản | 50 |
| Inventory | Tài sản | 40 |
| PPE | Tài sản | 80 |
| **Tổng tài sản** | **Assets** | **270** |
| Trade payables | Nợ phải trả | 60 |
| Borrowings | Nợ phải trả | 30 |
| **Tổng nợ phải trả** | **Liabilities** | **90** |
| Share capital | Vốn | 130 |
| Retained earnings đầu năm/đã kết chuyển | Vốn | 35 |
| Lợi nhuận lũy kế năm hiện tại | Vốn hình thành từ P&L | 15 |
| **Tổng nợ và vốn chủ** | **Liabilities + equity** | **270** |

Đối chiếu P&L lũy kế: **Revenue 100 − Expense 85 = Profit 15 triệu VND**. Dòng lợi nhuận lũy kế trong bảng cân đối là **giá trị rút ra từ P&L để kiểm cân**, không được cộng doanh thu và chi phí thêm một lần vào tài sản. Giả định số retained earnings 35 đã phản ánh phần thuộc kỳ trước, tránh tính trùng lợi nhuận năm hiện tại.

### 3.3. Bảng cân đối và P&L của `CU-US`

Đơn vị `CU-US` ghi số local bằng **USD**; bảng là trạng thái ngày 30/11 và P&L YTD, không phải chỉ tháng 11.

| Khoản mục / FS item minh họa | Nhóm | Giá trị (USD) |
|---|---|---:|
| Cash | Tài sản | 2.000 |
| Trade receivables | Tài sản | 1.000 |
| Inventory | Tài sản | 1.500 |
| PPE | Tài sản | 2.500 |
| **Tổng tài sản** | **Assets** | **7.000** |
| Trade payables | Nợ phải trả | 1.500 |
| Borrowings | Nợ phải trả | 1.000 |
| **Tổng nợ phải trả** | **Liabilities** | **2.500** |
| Share capital | Vốn | 3.000 |
| Retained earnings đầu năm/đã kết chuyển | Vốn | 900 |
| Lợi nhuận lũy kế năm hiện tại | Vốn hình thành từ P&L | 600 |
| **Tổng nợ và vốn chủ** | **Liabilities + equity** | **7.000** |

P&L lũy kế của `CU-US`: **Revenue 4.000 USD − Expense 3.400 USD = Profit 600 USD**. Kiểm kế toán local:

```text
Assets = 2.000 + 1.000 + 1.500 + 2.500 = 7.000 USD
Liabilities = 1.500 + 1.000 = 2.500 USD
Equity + YTD profit = 3.000 + 900 + 600 = 4.500 USD
Assets - Liabilities - Equity - Profit = 0 USD
```

**Không cộng trực tiếp** `270 triệu VND` với `7.000 USD`. Mọi khoản mục của `CU-US` cần được chuyển thành group currency VND bằng quy tắc tương ứng trước khi tổng hợp.

## 4. Chuẩn bị kỳ và phiên bản trên SAP Group Reporting

### Bước 1 — Xác minh phạm vi tổ chức và FS item

Mở cấu hình/danh mục consolidation group và các consolidation units đang hiệu lực. Kiểm `GRP-TRAIN` chứa đúng `CU-VN`, `CU-US` trong P11/2026, mã nguồn/company code mapping, local currency, reporting method và ngày hiệu lực. Với unit ngoài SAP, kiểm data collection template, nguồn số liệu và người xác nhận.

Xác minh G/L accounts nguồn đã được ánh xạ đúng **FS items**, bao gồm các tính chất balance sheet, P&L, equity, movement/subitem và partner unit khi áp dụng. Ví dụ:

| Nhóm kế toán nguồn | FS item trong bộ mẫu (nhãn mô phỏng) | Loại xử lý |
|---|---|---|
| Bank/cash | `FS-CASH` | B/S assets |
| Trade receivables | `FS-AR` | B/S assets; cần partner nếu thuộc đối chiếu nội bộ |
| Inventory / PPE | `FS-INV`, `FS-PPE` | B/S assets |
| Trade payables / debt | `FS-AP`, `FS-LOAN` | B/S liabilities |
| Share capital | `FS-CAPITAL` | Equity; phương pháp lịch sử trong bài |
| Retained earnings | `FS-RETAINED` | Equity; tỷ giá số dư chuyển tiếp theo giả định |
| Revenue / expenses | `FS-REV`, `FS-EXP` | P&L flow |
| Translation adjustment | `FS-CTA` | Equity/translation difference theo cấu hình |

Các `FS-*` là **nhãn học thuật** chứ không phải mã FS item chuẩn. Trong thực tế mapping phải dựa trên chart of accounts, financial statement item master, hierarchy, breakdown category và validation rules của hệ thống đang vận hành.

### Bước 2 — Đặt kỳ và consolidation version nhất quán

Chọn chính xác:

```text
Consolidation group: GRP-TRAIN
Consolidation version: V-ACT
Fiscal year: 2026
Posting/reporting period: 011
Cutoff for balance sheet: 2026-11-30
P&L basis: YTD Jan-Nov 2026
Group currency: VND
```

Trên tenant thực tế, dùng **global parameters**, monitor hoặc công cụ chọn phạm vi tương ứng. Các nhãn như `V-ACT`, `V-BUD` và `V-SIM` **chỉ hợp lệ nếu đã được cấu hình**; không tự đoán SAP tạo chúng mặc định. Khi chạy một task và khi mở báo cáo, phải giữ **cùng version/kỳ/group**. Nếu dùng forecast/budget riêng, không copy lẫn số vào Actual khi chưa có chính sách và quy trình duyệt.

### Bước 3 — Chốt dữ liệu nguồn và kiểm số dư ban đầu

Kiểm `CU-VN` tổng tài sản 270 triệu VND, `CU-US` tổng tài sản 7.000 USD. Cả hai cân local như bảng mục 3. Kiểm FI source có đầy đủ bút toán closing, phân bổ, accrual, reversal, stock valuation và cập nhật số dư; nếu dữ liệu đến từ Universal Journal hoặc upload file, đối chiếu **source snapshot, timestamp, version và log nạp**.

Đối chiếu **periodic amount** với **YTD amount**: nếu file nguồn chứa doanh thu YTD 4.000 USD ở P11, không nạp lại toàn bộ 4.000 USD như **biến động riêng tháng 11** khi phương pháp data collection yêu cầu periodic values. Điều này sẽ cộng dồn sai ở kỳ sau. Ngược lại, báo cáo chỉ lấy P11 movement rồi gọi là YTD cũng không đúng.

### Bước 4 — Kiểm tham số tiền tệ và bảng tỷ giá trước khi chạy

Xác minh local currency của từng unit, group currency VND, currency translation method được gán cho FS items, **exchange-rate type**, fiscal period, ngày hiệu lực, tỷ giá, chiều tỷ giá, decimal places và số dư đầu kỳ. Bất kỳ khóa tỷ giá thiếu, sai chiều hay hết hiệu lực phải được giải thích trước khi chấp nhận kết quả.

### Bước 5 — Thực hiện/kiểm các task và lưu bằng chứng

Theo trình tự được thiết kế, chạy/kiểm các bước **data release/collection → validation → currency translation → consolidation tasks/validation** trong Data Monitor/Consolidation Monitor hoặc app tương đương. Lưu mỗi task **status, run ID, user, timestamp, log message, selection và version**. Một trạng thái thành công chỉ chứng minh task đã xử lý theo thiết kế; vẫn cần so chứng từ nguồn, FS item totals và các ngoại lệ bị loại.

## 5. Quy đổi `CU-US` sang VND và tính CTA

### 5.1. Bộ tỷ giá được phê duyệt trong bài tập

Để số liệu tự kiểm được, chính sách mô phỏng quy định:

| Nhóm khoản mục | Cách áp dụng **riêng cho case** | Tỷ giá |
|---|---|---:|
| Tài sản, nợ phải trả tại 30/11 | Closing rate tại ngày báo cáo | **25.000 VND/USD** |
| Doanh thu và chi phí P&L YTD | **Tỷ giá bình quân hiệu dụng YTD** đã giả định tính/duyệt | **24.800 VND/USD** |
| Share capital | Historical rate của phần vốn này | **23.000 VND/USD** |
| Retained earnings đầu năm | Giá trị số dư chuyển tiếp theo tỷ giá lịch sử/carryforward giả định | **22.000 VND/USD** |
| Đơn vị `CU-VN` | Local = group currency | **1 VND/VND** |

**Đây là phương pháp đào tạo, không phải một bộ tỷ giá bắt buộc của SAP hoặc mọi chuẩn mực.** Trong hệ thống vận hành, P&L có thể được dịch **theo từng kỳ** với average rates từng tháng và cộng lũy kế, equity có movements theo lịch sử, retained earnings có carryforward đã dịch từ năm trước, và CTA do currency translation method tính theo FS item/subitem. Vì thế **24.800 VND/USD là tỷ giá YTD hiệu dụng được giả định rõ**, không được lấy một average rate của riêng tháng 11 nhân với mọi khoản P&L YTD mà không kiểm nghiệp vụ.

### 5.2. Quy đổi tài sản và nợ phải trả cuối kỳ

| FS item | Số local (USD) | Rate (VND/USD) | Số group (VND) |
|---|---:|---:|---:|
| Cash | 2.000 | 25.000 | 50.000.000 |
| Trade receivables | 1.000 | 25.000 | 25.000.000 |
| Inventory | 1.500 | 25.000 | 37.500.000 |
| PPE | 2.500 | 25.000 | 62.500.000 |
| **Tổng tài sản** | **7.000** | | **175.000.000** |
| Trade payables | 1.500 | 25.000 | 37.500.000 |
| Borrowings | 1.000 | 25.000 | 25.000.000 |
| **Tổng nợ phải trả** | **2.500** | | **62.500.000** |

Phép kiểm:

```text
Assets_Group = 7.000 USD × 25.000 VND/USD = 175.000.000 VND
Liabilities_Group = 2.500 USD × 25.000 VND/USD = 62.500.000 VND
```

### 5.3. Quy đổi P&L và phần vốn lịch sử

| FS item | Số local (USD) | Rate (VND/USD) | Số group (VND) |
|---|---:|---:|---:|
| Revenue YTD | 4.000 | 24.800 | 99.200.000 |
| Expenses YTD | 3.400 | 24.800 | 84.320.000 |
| **YTD profit** | **600** | **24.800** | **14.880.000** |
| Share capital | 3.000 | 23.000 | 69.000.000 |
| Retained earnings đầu năm | 900 | 22.000 | 19.800.000 |

Kết quả chưa tự cân nếu chỉ dùng những tỷ giá khác nhau và bỏ qua phần **chênh lệch chuyển đổi tiền tệ**. Đây là điều kỳ vọng trong bài: không được lấy tỷ giá closing nhân share capital hoặc P&L để buộc bảng cân mà không có quy tắc.

### 5.4. Tính currency translation adjustment (CTA) minh họa

Ở mức bảng cân đối của `CU-US`, trước CTA:

```text
Assets_Group           = 175.000.000 VND
Liabilities_Group      =  62.500.000 VND
ShareCapital_Group     =  69.000.000 VND
RetainedEarnings_Group =  19.800.000 VND
YTDProfit_Group        =  14.880.000 VND

CTA = Assets_Group
    - Liabilities_Group
    - ShareCapital_Group
    - RetainedEarnings_Group
    - YTDProfit_Group

CTA = 175.000.000
    - 62.500.000 - 69.000.000 - 19.800.000 - 14.880.000
    = 8.820.000 VND
```

Theo **quy ước trình bày của case**, CTA **8.820.000 VND** là thành phần **Có vốn chủ sở hữu** để bảng cân đối sau quy đổi cân. Tên FS item, debit/credit sign của system và cách tạo translation difference journal **phụ thuộc cấu hình SAP**; số dương ở đây là **giá trị trình bày**, không phải khẳng định engine sẽ lưu bút toán với dấu “+” trong mọi bảng dữ liệu.

Kiểm cân sau CTA:

```text
Assets             175.000.000
= Liabilities       62.500.000
+ Share capital     69.000.000
+ Retained earnings 19.800.000
+ YTD profit        14.880.000
+ CTA                8.820.000
                   -----------
                    175.000.000 VND
```

**CTA không phải “tài khoản sửa sai” tự do.** Nếu số liệu local không cân hoặc tỷ giá bị sai, hệ thống có thể vẫn tạo translation difference nhưng kết quả không đáng tin cậy. Phải xác minh local balance, FS item mapping, historical carryforward, tỷ giá theo phương pháp và currency translation run trước khi chấp nhận CTA.

## 6. Cộng ngang hai đơn vị sau quy đổi: kiểm tra bộ hợp nhất mẫu

Vì `CU-VN` đã dùng VND, số liệu unit này giữ nguyên. Đưa cả hai đơn vị về **cùng group currency VND**, **cùng V-ACT**, **P11/2026** rồi mới tổng hợp.

| Nhóm chỉ tiêu | `CU-VN` (VND) | `CU-US` đã dịch (VND) | Tổng nhóm mẫu (VND) |
|---|---:|---:|---:|
| Assets | 270.000.000 | 175.000.000 | **445.000.000** |
| Liabilities | 90.000.000 | 62.500.000 | **152.500.000** |
| Share capital | 130.000.000 | 69.000.000 | **199.000.000** |
| Retained earnings đầu năm | 35.000.000 | 19.800.000 | **54.800.000** |
| YTD profit | 15.000.000 | 14.880.000 | **29.880.000** |
| CTA | 0 | 8.820.000 | **8.820.000** |

Kiểm cân:

```text
Tổng Assets = 270.000.000 + 175.000.000 = 445.000.000 VND

Nợ + Vốn + Lợi nhuận + CTA =
  152.500.000 + 199.000.000 + 54.800.000
  + 29.880.000 + 8.820.000
= 445.000.000 VND

Chênh lệch cân đối = 0 VND
```

Bổ sung đối chiếu P&L: revenue nhóm **100.000.000 + 99.200.000 = 199.200.000 VND**, expense nhóm **85.000.000 + 84.320.000 = 169.320.000 VND**; lợi nhuận **29.880.000 VND**. Tổng này tương ứng đúng với dòng YTD profit trong bảng cân.

**Cách gọi kết quả:** đây là **tổng dữ liệu hai unit sau chuẩn hóa và quy đổi**. Dù bảng cân, vẫn **chưa đủ để phát hành hợp nhất chính thức**; các bước loại trừ số dư/giao dịch nội bộ, khoản đầu tư vào công ty con, xác định lợi ích không kiểm soát và điều chỉnh chính sách kế toán (nếu có) cần được xử lý theo phạm vi consolidation group.

## 7. Trình tự kiểm chứng trong hệ thống

### 7.1. Khóa bộ lọc trước khi so báo cáo

Ghi cùng một bộ lựa chọn ở report, monitor và log:

```text
Group        = GRP-TRAIN
Units        = CU-VN, CU-US
Year/period  = 2026 / 011
Version      = V-ACT
Currency     = VND (group currency)
Basis        = B/S closing balance; P&L YTD
Data snapshot= source close 30/11/2026, lấy bản nạp đã kiểm
```

Một view đang hiển thị **local currency USD** của `CU-US` và một view đang hiển thị **group currency VND** không thể so số trực tiếp. Phải làm rõ currency type và conversion status. Trên hệ thống có nhiều consolidation versions, currency types, consolidation ledgers hoặc extension ledgers, so chính xác version/dataset.

### 7.2. Kiểm nguồn số liệu từ FI

Đối chiếu trial balance, opening balance, YTD profit, ledger/group ledger nếu thuộc scope, posting period, kế hoạch chart of accounts và FS item mapping:

- Xác minh totals `CU-VN` **270 triệu VND assets**, `CU-US` **7.000 USD assets**, cân bằng với nợ/vốn/profit.
- Bảo đảm khoản mục **Cash, AR, Inventory, PPE, AP, Borrowings, Share capital, Retained, Revenue, Expense** không bị thiếu hoặc gán hai FS items.
- Nếu số liệu được release từ Universal Journal, kiểm journal đã post và cơ chế lấy số dư; với upload file, kiểm mẫu import, unit, sign convention, conversion và duplicate.
- Kiểm **opening balance/carryforward** và tài khoản lợi nhuận năm hiện tại, tránh vừa mang lợi nhuận vào retained earnings vừa cộng lại qua P&L.

### 7.3. Kiểm currency translation ở mức FS item

Đối chiếu phương pháp dịch theo FS item, rate type, rate value/validity, exchange rate direction, rounding, equity history và balance carryforward. Đối với `CU-US` trong case:

- Assets **175.000.000 VND** và Liabilities **62.500.000 VND** theo closing `25.000`.
- P&L profit **14.880.000 VND** theo YTD effective `24.800`.
- Share capital **69.000.000 VND**, retained **19.800.000 VND** theo lịch sử giả định.
- CTA **8.820.000 VND** theo công thức và convention bài.

Khi có số thực tế khác, kiểm **run log và FS item detail**; không chỉ nhìn vào tổng CTA và đánh dấu đã chạy.

### 7.4. Kiểm trạng thái dữ liệu và bàn giao

Người lập báo cáo ghi ít nhất: version/kỳ/group/unit, nguồn FI, source snapshot, số record nạp, số record rejected, task status, currency translation run, exchange-rate set, bảng đối chiếu trước–sau, người xác nhận FI của từng unit và Group Accounting owner. **Không khóa/kết luận P11 hoàn tất chỉ vì dashboard hiển thị task xanh** nếu còn sai khác unexplained ở trial balance hoặc currency translation.

## 8. Các ca lỗi độc lập và phương pháp truy nguyên

**Mỗi ca A–E bắt đầu từ bộ dữ liệu chuẩn ở mục 3–6; chỉ thay đúng yếu tố nêu trong ca. Không cộng dồn lỗi giữa các ca.**

### Ca A — Chọn nhầm phiên bản `V-BUD` thay `V-ACT`

Group accountant dự kiến xem Actual P11/2026, nhưng report filter để `V-BUD` hoặc `V-SIM`. Chẳng hạn budget của `CU-US` không có cùng số revenue/expenses với Actual. Dù report tự cân, số **không trả lời câu hỏi Actual**.

Truy **consolidation version** ở header, report variant, monitor run, task log, nguồn release và dữ liệu FS item. So `V-ACT` với bản báo cáo trước khi điều chỉnh, không copy/chỉnh Actual chỉ để khiến hai phiên bản bằng nhau. Version đúng trong case là **`V-ACT`**; các con số P&L và CTA chỉ hợp lệ cho phiên bản này.

### Ca B — Một đơn vị còn dữ liệu kỳ P10 hoặc snapshot cũ

Giả sử `CU-VN` đã nạp P11, `CU-US` vẫn đang hiển thị dữ liệu P10 do release/import chưa chạy hoặc report không có period filter đúng. Cộng ngang khi đó là **khác kỳ**, ngay cả khi từng unit tự cân.

Kiểm `fiscal year/period`, posting date của journal nguồn, YTD/periodic indicator, last successful load, file import batch, task run ID và snapshot. Chỉ nạp lại **đúng P11**, xác minh không duplicate và kiểm bảng P11 đúng trước khi tính translation. Nếu có bút toán P11 post sau cutoff, xử lý theo lịch chốt sổ/approval và chạy lại dữ liệu liên quan; không tự đổi ngày chứng từ để ép khớp.

### Ca C — Sai closing rate của `CU-US`: 25.200 thay vì 25.000

**Chỉ thay closing rate** dùng cho B/S, các tỷ giá average YTD và historical giữ nguyên như case gốc. Nếu engine dùng nhầm **25.200 VND/USD**:

| Chỉ tiêu của `CU-US` | Đúng 25.000 (VND) | Sai 25.200 (VND) | Sai lệch |
|---|---:|---:|---:|
| Assets 7.000 USD | 175.000.000 | **176.400.000** | **+1.400.000** |
| Liabilities 2.500 USD | 62.500.000 | **63.000.000** | **+500.000** |
| Equity lịch sử + YTD profit chưa CTA | 103.680.000 | 103.680.000 | 0 |
| CTA để cân theo quy ước case | 8.820.000 | **9.720.000** | **+900.000** |

Phép kiểm CTA sai: `176.400.000 − 63.000.000 − 69.000.000 − 19.800.000 − 14.880.000 = 9.720.000 VND`. **Bảng vẫn cân**; đây chính là lý do không được coi balance check bằng 0 là bằng chứng tỷ giá đúng.

Truy rate source, rate type, period validity, rate direction (`VND/USD`), timestamp cập nhật, currency translation method và task run. Chỉ khi owner xác nhận 25.000 là rate đã phê duyệt mới sửa đầu vào/rerun theo quyền; không tự điều chỉnh CTA bằng journal đối ứng để che tỷ giá sai.

### Ca D — Dùng closing rate cho vốn lịch sử

**Chỉ thay cách quy đổi equity của `CU-US`**: một cấu hình sai dùng closing 25.000 cho cả Share capital **3.000 USD** và Retained earnings **900 USD**, thay vì historical rates 23.000 và 22.000 đã định nghĩa.

```text
Share capital sai = 3.000 × 25.000 = 75.000.000 VND
  Đúng = 69.000.000 VND; ghi cao hơn 6.000.000 VND

Retained earnings sai = 900 × 25.000 = 22.500.000 VND
  Đúng = 19.800.000 VND; ghi cao hơn 2.700.000 VND

CTA sai = 175.000.000 - 62.500.000 - 75.000.000
          - 22.500.000 - 14.880.000
        = 120.000 VND

CTA giảm so case đúng = 8.820.000 - 120.000 = 8.700.000 VND
```

Số dư vẫn cân, nhưng **cơ cấu equity và CTA sai**. Truy equity movements/historical rates, carryforward, FS item classification, translation method, rate source và source ledger. Không suy mọi khoản retained phải nhân với một “historical rate” cố định trong thực tế: theo chính sách vận hành, retained có thể mang nguyên **group-currency carryforward** từ kỳ/năm trước và các movements có tỷ giá khác nhau.

### Ca E — P&L YTD bị nạp như một tháng

`CU-US` có doanh thu lũy kế **4.000 USD** và chi phí lũy kế **3.400 USD** đến P11. File import của unit lại đánh dấu số **YTD** là **periodic movement của riêng P11** trong thiết kế yêu cầu periodic input. Nếu P01–P10 đã có dữ liệu trước đó, hệ thống có thể **cộng trùng dòng doanh thu và chi phí từ các kỳ cũ**.

Kiểm source value type (periodic/YTD), mapping interface, logic delta, run history, record count, version, consolidation unit và data monitor. Truy các amount tháng thực sự; **không lấy 4.000 USD và 3.400 USD làm P11 movement** chỉ để khớp số YTD. Sau correction, rebuild YTD từ đúng dữ liệu kỳ và rerun translation nếu các số đầu vào thay đổi.

### Ca F — FS item hoặc currency type bị chọn sai

Một tài khoản share capital bị map thành P&L, hoặc report lấy USD local amounts của `CU-US` nhưng gắn nhãn VND; đôi khi dữ liệu vẫn cân vì các dòng khác bù trừ, trong khi cách dịch đã sai.

So G/L-to-FS item mapping, effective date, FS item type, breakdown category, currency key, amount scale, account sign, unit và **report definition**. Đối chiếu một record từ **source FI → group reporting data → translated value → báo cáo** theo cùng khóa. Dấu âm trong table kỹ thuật có thể khác với dấu trình bày nợ/có trên màn hình; cần thống nhất quy ước trước khi kết luận.

### Bảng nhận diện nhanh

| Dấu hiệu | Kiểm tra quyết định | Nhóm nguyên nhân |
|---|---|---|
| Actual khác số FI dù đơn vị đã chốt | Version, period, snapshot, data release, rejected records | Sai phạm vi hoặc chưa nạp đủ |
| Số local đúng nhưng group amount sai | Currency, rate type/date, translation method, rounding | Sai quy đổi |
| Assets và liabilities đã quy đổi khác chuẩn đúng `1,4m`/`0,5m` | Closing rate 25.200 vs 25.000 trong case | Lỗi tỷ giá |
| Balance bằng 0 nhưng CTA thấp bất thường | Historical equity/carryforward và P&L rate | Phương pháp dịch hoặc FS item sai |
| P11 revenue tăng vọt khi import YTD | YTD vs periodic, delta mode, duplicate run | Nạp trùng dòng kỳ |
| Tổng group thiếu toàn bộ `CU-US` | Unit in group, task status, version/period filter | Thiếu đơn vị trong selection |

## 9. Bài tập thực hành

Dùng dữ kiện `GRP-TRAIN`, `V-ACT`, P11/2026 và các bảng ở mục 3. Có thể thao tác trên sandbox Group Reporting hoặc tính bảng Excel/bảng tay; các kết quả phải thể hiện **unit, version, fiscal period, FS item, local/group currency và tỷ giá**. **Không cộng dồn các ca A–F**.

### Phần A — Chuẩn bị bộ số liệu

1. Liệt kê đầy đủ bộ khóa cần dùng để so sánh hai unit, xác định đúng bản Actual và ngày cutoff.
2. Chứng minh trial balance của `CU-VN` và `CU-US` cân trước quy đổi; giải thích P&L là **YTD** và profit không được cộng hai lần.
3. Lập bảng quy đổi tất cả asset, liability, equity, revenue, expense của `CU-US` theo rate đã cho.
4. Tính CTA và bảng tổng hai đơn vị sau quy đổi. Đánh dấu rõ kết quả đang là **pre-consolidation aggregation**.

### Phần B — Tìm sai lệch

1. **Ca C:** nếu closing rate sai thành 25.200, tính assets, liabilities, CTA mới và xác định số sai ở tổng nhóm.
2. **Ca D:** nếu share capital và retained cùng dùng closing rate, tính hai nhóm vốn sai, CTA sai và chênh lệch CTA so chuẩn.
3. **Ca A/B:** nếu báo cáo nhầm `V-BUD` hoặc P10, nêu các trường/hệ thống cần đối chiếu trước khi kết luận số local sai.
4. **Ca E:** giải thích nguy cơ nạp P11 YTD như periodic movement và cách sửa mà không nhân đôi số liệu.

### Phần C — Truy vết và nghiệm thu

Lập hồ sơ kết quả gồm **group, version, FY/period, source snapshot, data release/import log, FS item mapping, currency/rate type/validity, translation task, CTA, reconciliation, owner và trạng thái phê duyệt**. Chỉ rõ bước nào còn cần làm để chuyển từ bộ dữ liệu đã chuẩn bị sang báo cáo hợp nhất chính thức khi có ownership và intercompany.

## 10. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Chỉ mở đáp án sau khi tự tính và đối chiếu bộ dữ liệu</summary>

### Phần A — Kết quả chuẩn

- Bộ lọc: **`GRP-TRAIN` / `V-ACT` / 2026 P11 / `CU-VN`, `CU-US` / group currency `VND` / B/S 30/11 / P&L YTD 01–11**.
- `CU-VN`: assets **270.000.000 VND** = liabilities **90.000.000** + share capital **130.000.000** + retained **35.000.000** + YTD profit **15.000.000**.
- `CU-US`: assets **7.000 USD** = liabilities **2.500** + share capital **3.000** + retained **900** + YTD profit **600** USD.
- `CU-US` sau dịch: assets **175.000.000**, liabilities **62.500.000**, capital **69.000.000**, retained **19.800.000**, YTD profit **14.880.000**, CTA **8.820.000 VND**.
- Tổng nhóm: assets **445.000.000 VND**; liabilities **152.500.000**; share capital **199.000.000**; retained **54.800.000**; YTD profit **29.880.000**; CTA **8.820.000**. Tổng nợ/vốn/profit/CTA đúng **445.000.000**.
- P&L nhóm sau dịch: revenue **199.200.000 VND**, expense **169.320.000 VND**, YTD profit **29.880.000 VND**.

### Phần B — Ca lỗi

- **Closing 25.200:** `CU-US` assets **176.400.000**, liabilities **63.000.000**, CTA **9.720.000 VND**. So chuẩn: assets **+1.400.000**, liabilities **+500.000**, CTA **+900.000**. Tổng group assets thành **446.400.000**, liabilities thành **153.000.000**, CTA **9.720.000**; các phần khác giữ nguyên.
- **Equity áp closing:** share capital của `CU-US` **75.000.000** thay 69.000.000, retained **22.500.000** thay 19.800.000, CTA **120.000 VND** thay 8.820.000; tỷ lệ sai **8.700.000 VND** được chuyển giữa equity lịch sử và CTA.
- **Nhầm version/kỳ:** `V-BUD` hoặc P10 có thể tự cân, nhưng không đúng dữ liệu Actual P11. Kiểm header report, monitor selection, unit status, source snapshot và task run trước khi sửa bất kỳ journal nào.
- **YTD nạp periodic:** khi các kỳ trước đã có số, sẽ gây double count; cần kiểm file source, amount type, mapping và load mode; chạy lại đúng dữ liệu theo phê duyệt.

### Phần C — Bằng chứng

Hồ sơ tối thiểu có selection cố định; signed-off trial balances của từng unit; log release/import và mapping FS items; bảng tỷ giá có nguồn, effective date, rate type; currency translation task/run; bảng local–group amount và CTA; báo cáo ngoại lệ; người duyệt. **Chưa gọi tổng ngang là consolidated financial statements** nếu chưa có các loại trừ/điều chỉnh hợp nhất bắt buộc.

</details>

## 11. Checklist đóng bước chuẩn bị báo cáo tập đoàn

- [ ] Scope group `GRP-TRAIN` và hai consolidation units đã kiểm ngày hiệu lực, local currency và ánh xạ nguồn.
- [ ] Fiscal year **2026**, period **11**, cutoff **30/11**, số B/S và P&L YTD/periodic được xác định rõ.
- [ ] Consolidation version **`V-ACT`** giống nhau giữa data source, monitors, translation và reporting.
- [ ] Trial balance của từng unit cân local; opening/carryforward, current-year profit không bị tính hai lần.
- [ ] G/L-to-FS item mapping có đúng loại B/S, P&L, equity, breakdown/subitem, partner unit nếu dùng.
- [ ] Dữ liệu nguồn đã release/import đúng snapshot, không còn record rejected/duplicate chưa xử lý.
- [ ] Group currency là **VND**, unit currency USD/VND đã phân biệt; report không trộn các currency type.
- [ ] Rate closing, average YTD, historical/carryforward có nguồn, rate type, kỳ, chiều tỷ giá và phê duyệt rõ ràng.
- [ ] Currency translation task đã chạy với cùng selection; output `CU-US` và CTA được so với bảng độc lập.
- [ ] **CTA 8.820.000 VND** của ví dụ chỉ được chấp nhận khi dữ liệu và rates đúng; không dùng nó để che lỗi.
- [ ] Báo cáo cộng ngang cân **445.000.000 VND**; doanh thu, chi phí và YTD profit cũng được đối chiếu.
- [ ] Các bước hợp nhất tiếp theo như intercompany elimination, investment consolidation, NCI và policy adjustments được liệt kê theo nghiệp vụ thực tế, chưa bị nhầm là đã hoàn tất.
- [ ] Có người xác nhận FI từng unit và Group Accounting owner, snapshot/log/task evidence và bản ghi ngoại lệ trước–sau.

**Nguyên tắc thực hành:** chuẩn bị số liệu hợp nhất bắt đầu từ **đúng kỳ, đúng version, đúng consolidation units và đúng group currency**, sau đó mới chạy quy đổi và các bước hợp nhất. Bảng số cân đối là điều kiện cần nhưng chưa đủ: phải giải thích được **mọi số local, tỷ giá, FS item, CTA và luồng dữ liệu nguồn** trước khi phê duyệt báo cáo tập đoàn.
