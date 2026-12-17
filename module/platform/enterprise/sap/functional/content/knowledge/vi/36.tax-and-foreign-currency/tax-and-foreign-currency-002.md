# Kiểm tra tax code, điều kiện thuế và account determination liên quan

## 1. Bài toán nghiệp vụ và mục tiêu

Trong SAP, hóa đơn có thể **tính đúng tiền trước thuế** nhưng lại phát sinh một trong ba vấn đề: **thuế suất/số thuế sai**, **không tìm thấy tax code hoặc điều kiện thuế**, hoặc **thuế được tính đúng nhưng hạch toán vào sai tài khoản G/L**. Muốn sửa đúng nguyên nhân, chuyên viên SAP Functional phải tách ba bước xác định khác nhau:

1. **Tax code determination:** chứng từ được gán mã thuế nào, bằng nhập tay, kế thừa từ chứng từ trước, condition technique hay quy tắc tự xác định?
2. **Tax calculation:** tax procedure và các condition type nào tính số thuế, với tax base, rate, tax date, loại thuế, quyền khấu trừ và quy tắc làm tròn nào?
3. **Tax account determination:** số thuế đã tính được đưa vào tài khoản nào, nhờ account/transaction key, posting indicator, chart of accounts và cấu hình thuế liên quan?

Bài thuộc chương **Thuế và ngoại tệ**, phạm vi mô-đun **SAP_FUNCTIONAL**: cấu hình, kiểm chứng tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Trọng tâm ở đây là **FI Tax on Sales/Purchases, MM Purchasing/Invoice Verification, SD Pricing/Billing** và giá trị thuế khi chứng từ dùng ngoại tệ. Những nghiệp vụ như **withholding tax (WHT), thuế nhà thầu, thuế nhập khẩu, excise** có cơ chế riêng; không suy rằng chỉ cấu hình FTXP/OB40 là đủ cho mọi loại thuế.

Sau bài học, người học có thể:

- Xác định mã thuế theo **company code/country/tax procedure** và phân biệt input tax với output tax.
- Đọc sự liên hệ giữa **tax procedure – condition type – tax rate/condition record – account key – posting indicator – G/L account**.
- Lần theo điểm xác định thuế ở mua hàng (PO → invoice), bán hàng (SO → billing → FI) và bút toán FI trực tiếp.
- Kiểm tra **FTXP, OB40, OBCN, Fiori configuration activities**, condition records và tài khoản G/L trước khi đề xuất thay đổi.
- Thực hiện thử nghiệm mô phỏng có **kết quả số học và bút toán kỳ vọng**, rồi so với chứng từ thực tế.

**Môi trường áp dụng:** các transaction SAP GUI như `FTXP`, `OB40`, `FB60`, `MIRO`, `VK13` và `VF03` là ví dụ cho SAP ERP / SAP S/4HANA on-premise hoặc private edition khi người dùng được cấp quyền. SAP S/4HANA Cloud Public Edition có thể dùng **configuration activities/Fiori apps** khác. Tên menu, tax procedure, condition type, account key và tax code thực tế phụ thuộc **country localization và release**. Tất cả mã chứng từ, tài khoản, tỷ giá và **thuế suất 10%** trong bài là **dữ liệu huấn luyện giả định**, không khẳng định quy định thuế suất tại Việt Nam ở bất kỳ ngày nào.

## 2. Mô hình dữ liệu từ chứng từ tới bút toán

### 2.1. Luồng ba tầng

```mermaid
flowchart TD
    SRC["Nguồn nghiệp vụ<br/>FI invoice / MM PO-MIRO / SD Sales-Billing"]
    CODE{"Tax code được xác định như thế nào?"}
    CTRY["Company code / Country / Tax procedure"]
    FI["FI hoặc MM: MWSKZ nhập hoặc kế thừa / tự xác định"]
    SD["SD: departure country + customer & material tax classification + condition"]
    TX["Tax code + Tax procedure"]
    PROC["Condition types / records / base / rate / tax date"]
    AK["Account / transaction key + posting indicator"]
    OB["OB40 hoặc config Define Tax Accounts"]
    GL["G/L tax account, expense/asset hoặc revenue theo nghiệp vụ"]
    POST["Accounting document / tax reporting data"]
    SRC --> CODE
    CODE --> FI
    CODE --> SD
    FI --> TX
    SD --> TX
    CTRY --> TX
    TX --> PROC --> AK --> OB --> GL --> POST
```

**Lưu ý:** SD sử dụng **pricing condition** để quyết định thuế trên sales/billing; MM/FI sử dụng **tax calculation procedure** để tính và định khoản khoản thuế. Cả hai có thể dùng condition technique nhưng **không phải một cùng một pricing procedure**. Muốn sửa một hóa đơn SD bị sai thuế, cần xem cả **pricing analysis của billing** và **tax data/bút toán FI**, không chỉ nhìn FTXP.

### 2.2. Thuật ngữ và đối tượng kỹ thuật

| Thuật ngữ | Vai trò | Điểm xem cấu hình / kiểm tra |
|---|---|---|
| **Company code** | Công ty ghi nhận chứng từ, đồng tiền và country liên quan. | Company code master/customizing, company code trên chứng từ. |
| **Tax calculation procedure** | Tập condition type, trình tự, công thức, account keys xác định thuế FI/MM. | IMG: Tax on Sales/Purchases → Basic Settings → Check Calculation Procedure. |
| **Tax code / MWSKZ** | Mã thường gồm 2 ký tự, chứa loại thuế và dữ liệu phục vụ tính thuế. | `FTXP` hoặc app/config `Define Tax Codes for Sales and Purchases`. |
| **Tax type** | Ví dụ **A – output tax**, **V – input tax** trong màn hình mã thuế thường dùng. | Tax code properties; không tự hoán đổi input/output. |
| **Condition type** | Thành phần tính số thuế, phần trăm, tax base hoặc phụ phí trong procedure. | Danh sách steps/conditions của tax procedure. |
| **Condition record** | Giá trị tỷ lệ/điều kiện tra cứu theo key, validity và procedure; trên SD có tax classification. | `FTXP` cho các điều kiện mã thuế FI; `VK13` cho SD tax condition record (nếu cấu hình có). |
| **Account / transaction key** | Khóa nối amount của tax condition với logic post G/L, ví dụ `VST` hoặc `MWS`. | Tax procedure, `OBCN`, `OB40`. |
| **Posting indicator** | Phân biệt tạo dòng thuế riêng và phân bổ thuế vào chi phí/tài sản liên quan. | `OBCN` / Define Tax Processing. |
| **Tax G/L account** | Tài khoản thuế đầu vào/đầu ra hoặc account xử lý thuế khác. | `OB40` và G/L master (`FS00`/Manage G/L Account Master Data). |
| **Tax line / reporting data** | Amount, base, tax code, jurisdiction và các giá trị kê khai của chứng từ. | Display Journal Entry, `FB03`, tax data / báo cáo thuế; kỹ thuật `BSET` (tùy môi trường). |

**Quan hệ cần nhớ:** không có công thức chung “mã thuế `V1` thì phải vào tài khoản 1331” cho mọi company code. Mã thuế và các account key là cấu hình; tax G/L phải xác định từ **chart of accounts, transaction key và quy tắc account determination được kích hoạt**.

## 3. Chuẩn bị thông tin để kiểm tra

Trước khi mở sửa bất kỳ cấu hình nào, thu thập:

| Thông tin | Vì sao cần |
|---|---|
| System/client, SAP release, localization | Tax procedure và app có thể khác; tránh so hai tenant khác cấu hình. |
| Company code, country, chart of accounts | Định danh procedure và phạm vi tra account key. |
| Loại luồng: FI direct, MM PO/MIRO, SD billing | Điểm tax code determination khác nhau. |
| Số và năm chứng từ FI, MM invoice, SD billing, PO | Truy từ nghiệp vụ đến accounting document. |
| Tax code thực tế, tax date, document date, posting date | Cần xác định tỷ lệ theo đúng ngày và hiệu lực (nếu time-dependent tax được bật). |
| Net amount, taxable base, gross amount, currency, exchange rate | Phân biệt sai thuế với sai tỷ giá/cơ sở tính. |
| Tax condition type, rate, condition record, account key | Truy nguồn giá trị thuế và định khoản. |
| GLs dự kiến, GLs thực tế, business partner và material | Đối chiếu policy thuế và account determination. |
| Lỗi hệ thống đầy đủ: message class/number và simulation log | Cho biết lỗi xảy ra ở xác định code, tính toán hay posting. |

Với hóa đơn đã post, **không thay đổi trực tiếp chứng từ FI để “sửa thuế”**. Tùy chính sách, cần credit memo/reversal và tạo lại đúng quy trình; lưu chứng từ gốc–đảo và ảnh hưởng kỳ kế toán. Với hệ thống production, cấu hình nên được thiết kế, thử ở môi trường phù hợp và đưa qua transport/approval theo chính sách dự án.

## 4. Kiểm tra tax procedure và tax code trong FI/MM

### 4.1. Tax procedure gắn với country

Thao tác kiểm tra theo hướng **Display**:

1. Xác định **company code** của chứng từ và **country** được dùng cho tax procedure. Xem assignment của **country → calculation procedure** theo IMG: `Financial Accounting Global Settings → Tax on Sales/Purchases → Basic Settings → Assign Country to Calculation Procedure` (thường có transaction `OBBG` tại SAP GUI).
2. Mở tax calculation procedure, kiểm tra **step, condition type, base reference, requirement, calculation formula, account key và posting indicator**. Những tax procedures delivered (ví dụ `TAXUSX` cho external tax calculation tại Mỹ) có thiết kế đặc thù; không lấy một procedure áp cho tất cả nước.
3. Đọc dòng tính thuế thực sự active cho từng tax code; condition type có thể cho **input tax, output tax, non-deductible tax, reverse charge, deferred tax hoặc jurisdiction tax** tùy localization.
4. Ghi dấu vết **procedure ID – condition type – account key** trước khi truy `OB40`.

**Không gán một tax procedure mới cho country chỉ để khắc phục một hóa đơn**: assignment này có thể ảnh hưởng rộng tới nhiều company codes và giao dịch.

### 4.2. Tax code và điều kiện tại FTXP

Trong SAP GUI, vào **`FTXP`**:

1. Chọn **country** và nhập tax code trên chứng từ cần kiểm tra; mở display nếu có quyền. Đối chiếu mô tả mã, loại **input/output** và trạng thái sử dụng.
2. Đọc **các condition types và tax percentages** tương ứng. Không kết luận một tax code luôn có đúng một tỷ lệ: procedure có thể cộng nhiều thành phần, hỗ trợ jurisdiction, reverse charge hoặc xử lý input tax không được khấu trừ.
3. Kiểm tra tax code đã tồn tại cho procedure được gán quốc gia, **condition record** và giá trị phù hợp. SAP lưu thông tin thuộc tính mã thuế ở bảng `T007A` và một số tax condition records ở `A003` trong luồng chuẩn được mô tả ở SAP Help; không cập nhật trực tiếp bảng để sửa code.
4. Kiểm tra logic **date-sensitive/time-dependent taxes** nếu tenant có bật; xác nhận hệ thống đang dùng **tax date** nào để chọn rate và hiệu lực.
5. Phân biệt **mã thuế không tìm thấy** với **code tìm thấy nhưng rate bằng 0**, và với **thuế đúng 0 do miễn/không chịu thuế** được khai báo hợp lệ.

**Ví dụ giả định:**

| Thuộc tính | Input code `V1` | Output code `A1` |
|---|---|---|
| Loại thuế | V – input tax | A – output tax |
| Tỷ lệ kiểm thử | 10% (giả định) | 10% (giả định) |
| Tax base | 100.000.000 VND | 100.000.000 VND |
| Tax amount kỳ vọng | 10.000.000 VND | 10.000.000 VND |
| Account key thông dụng khi thuế tách dòng | `VST` (hoặc key theo procedure) | `MWS` (hoặc key theo procedure) |
| Hướng định khoản | Debit input tax receivable | Credit output tax payable |

`V1` và `A1` trong bảng chỉ là **tax code minh họa**. Một hệ thống thực có thể dùng mã khác, tính số thuế khác hoặc không dùng `VST/MWS` trong cùng quy trình.

### 4.3. Ba lỗi thường gặp ngay ở FTXP

- **Sai country/procedure:** mã cùng ký tự nhưng được tạo ở country khác; hệ thống không tìm thấy điều kiện theo procedure của company code.
- **Sai thuế suất hoặc ngày áp dụng:** rate không phù hợp với kỳ, chưa kích hoạt time-dependent tax hoặc tax date lấy sai; không dùng tỷ lệ mặc định cho mọi thời điểm.
- **Sai loại code:** mã input được gán cho hóa đơn khách hàng hoặc mã output cho hóa đơn nhà cung cấp. Ngoài cảnh báo code, G/L master và posting logic cũng có thể từ chối thuế không phù hợp.

## 5. Phân biệt điều kiện thuế trong SD và MM

### 5.1. SD: từ sales pricing đến billing

Trên **sales order** và **billing**, tax condition (thường gặp `MWST` ở nhiều quy trình) có thể được xác định qua:

- **Departure country** của nguồn giao hàng/plant;
- **Tax classification của customer/business partner**;
- **Tax classification của material/product**;
- **Tax condition record**, access sequence, validity và pricing date;
- **Pricing procedure**, condition exclusion, requirements và cấu hình tax category.

Trong SAP GUI, kiểm tra bằng **`VA03`/`VF03` → Item → Conditions → Analysis** (tùy màn hình), kiểm tra master data qua **`BP`** hoặc material master và xem condition record ở **`VK13`**. Nếu phép tính trên billing sai, truy **condition type, access sequence, access field thực nhận, valid-from/to, pricing date và tax code kết quả**.

**Điểm dễ nhầm:** **`MWST` trong SD pricing** giúp xác định tax condition/tax code trên giao dịch bán; **`MWS` trong FI tax accounting** là một account key thông dụng. Hai chuỗi ký tự giống nhau nhưng **khác vai trò**. Không mở `OB40` để “chỉnh thuế suất trên VA03” khi nguyên nhân là thiếu condition record/khác tax classification.

Trong các quy trình **external tax engine** (ví dụ tax jurisdiction tại Hoa Kỳ), chính sách tax code, jurisdiction và số tiền có thể đến từ hệ thống thuế ngoài. Khi đó phải truy cả response/log của tax engine, không chỉ rate trong FTXP.

### 5.2. Ví dụ phân tích điều kiện SD

Giả sử ở tenant đào tạo, condition `MWST` dựa vào tổ hợp **Departure country `VN` + Customer tax classification `1` + Material tax classification `1`**, có condition record hợp lệ và chỉ ra output code `A1`.

| Điểm kiểm tra | Giá trị dự kiến | Nếu sai |
|---|---|---|
| Plant/departure country | VN | Kiểm tra shipping point/plant và country thực vào pricing. |
| Customer classification | 1 | Kiểm tra sales area/BP, dữ liệu kế thừa trên order/billing. |
| Material classification | 1 | Kiểm tra material sales org data và item hiện tại. |
| Pricing date | 04/01/2027 (ví dụ) | Kiểm tra validity, thay đổi đơn hàng và redetermination. |
| Tax condition | `MWST` được tìm thấy, active | Xem analysis cho dòng bị inactive/missing. |
| Tax code đưa sang FI | `A1` (mẫu) | Kiểm tra mapping pricing → accounting tax code. |
| FI output account key | `MWS` hoặc key đã thiết kế | Đến bước `OB40` nếu tax amount đã đúng nhưng G/L sai. |

Nếu `MWST` hiển thị **0%** ở pricing nhưng tax code FTXP là 10%, chưa chắc đây là lỗi. Một số quy trình dùng rate trong SD condition record để **chọn tax code**, còn số thuế cuối được tính theo tax procedure/engine; phải kiểm tra **condition class, calculation type, rate thực, tax amount** và cấu hình hệ thống, không suy chỉ từ cột percent.

### 5.3. MM: PO → Invoice Verification

Trên **`ME23N`**, kiểm tra **tax code tại item của purchase order** và các điều kiện mua hàng liên quan. Trên **`MIRO`** (hoặc `Create Supplier Invoice`), kiểm tra code đã được đề xuất từ PO hay được nhập riêng, taxable base, số thuế hệ thống tính và khác biệt invoice thực tế. Nếu một PO có nhiều item với nhiều code, phải đối chiếu **từng item**, không chỉ nhìn tổng invoice.

MM/FI áp dụng **tax calculation procedure** của quốc gia khi tính thuế hóa đơn. **MM PO pricing conditions** (giá, chiết khấu, cước vận chuyển) có thể làm đổi **tax base**, nhưng **không đồng nghĩa** các condition thuế trong purchasing pricing giống các condition tính thuế FI. Đối với quy trình tự động xác định tax code ở MM, kiểm tra nguồn derivation theo customizing và trường hợp nghiệp vụ cụ thể; không khẳng định hệ thống tự chọn code đúng nếu PO chỉ có material/plant.

**Điểm thời gian quan trọng:** Goods receipt (`MIGO`) thường ghi **stock và GR/IR**; **input VAT có thể chỉ được ghi khi invoice/MIRO được post**, tùy localization và cách xử lý thuế/advance payment. Không kết luận “GR đã có VAT nên MIRO phải không ghi VAT” nếu chưa xem các chứng từ thực.

## 6. Kiểm tra account determination thuế trong FI

### 6.1. Từ condition type đến account key

Trong **tax calculation procedure**, condition type có thể mang **account key** để xác định khoản thuế:

- **`VST`**: ví dụ input tax được khấu trừ;
- **`MWS`**: ví dụ output tax phải nộp;
- **`NVV`**: ví dụ input tax không được khấu trừ **phân bổ vào dòng chi phí** với posting indicator thích hợp;
- Các key khác như `VS1…`, `MW1…`, `NAV`, key cho tax jurisdiction hoặc localization có thể xuất hiện. **Chỉ sử dụng key thật** trong procedure của hệ thống đang kiểm tra.

**`OBCN`** (tax processing) quản lý các process/account keys và **posting indicator**. Thông dụng, một số key có indicator tạo **dòng tax riêng**, trong khi indicator **3** phân bổ số thuế vào expense/asset line và không tìm account thuế tách dòng tương ứng trong `OB40`. Không coi mọi điều kiện thuế đều phải tìm một G/L thuế riêng.

### 6.2. OB40 và tài khoản G/L

Khi tax amount đã được tính đúng, nhưng posting lỗi hoặc vào sai tài khoản:

1. Lấy **account/transaction key thực tế** từ condition type active trong tax procedure, ví dụ `VST` hay `MWS`.
2. Mở **`OB40`** (Customizing: Tax on Sales/Purchases → Posting → Define Tax Accounts). Xác nhận **chart of accounts** liên quan và **transaction key**.
3. Xem **rules** đang dùng: một G/L chung cho key, hay phân biệt theo tax code / thuộc tính được cấu hình. Kiểm tra tổ hợp key mà chứng từ cần.
4. Kiểm tra **G/L master** (`FS00` hoặc Fiori Manage G/L Account Master Data): tài khoản tồn tại trong chart và company code, không bị khóa post, currency restriction và **tax category/tax account properties** phù hợp.
5. Mô phỏng lại bút toán tại transaction gốc. Kiểm tra số tax amount, account key resolved, G/L thực nhận và lỗi nếu chưa có.
6. Nếu cần điều chỉnh, lên thiết kế phê duyệt, thử ảnh hưởng tới **toàn bộ tax codes** dùng chung key/chart và các reporting mapping. Việc sửa OB40 có thể ảnh hưởng rộng hơn một company code.

`OB40` **chỉ là account determination cho khoản thuế** theo tax transaction key. Trong nhiều quy trình, doanh thu từ SD được xác định bằng **`VKOA`**; tài khoản tồn kho/GR/IR của MM xác định bằng **`OBYC`**. Nếu tax line đúng mà revenue, inventory hoặc GR/IR sai, phải kiểm tra **VKOA/OBYC**, không sửa OB40 để bù.

### 6.3. Bảng phân biệt account keys

| Lỗi/hạng mục | Cơ chế chính | Kiểm tra ở đâu |
|---|---|---|
| VAT input tax được tính nhưng không có tài khoản thuế | `VST`/key tương đương có tax line riêng; chưa map G/L | Procedure → OBCN → OB40 → FS00. |
| VAT output tax vào sai account | `MWS`/key tương đương ánh xạ sai chart hoặc rule tax code | Procedure → OB40 → FI line items. |
| Thuế không được khấu trừ tăng expense nhưng không có tax G/L tách | Key phân bổ theo posting indicator; **có thể đúng thiết kế** | Procedure/OBCN và tax reporting data. |
| Thuế tính đúng, revenue account sai | SD revenue account determination | Billing accounting interface → VKOA. |
| Thuế tính đúng, GR/IR sai | MM inventory/GR-IR account determination | Material valuation, valuation class → OBYC. |
| G/L thuế đúng, tax report sai chỉ tiêu | Mapping tax code/process/tax group/report | Tax reporting setup và tax data của chứng từ. |

## 7. Mẫu kiểm chứng bằng mô phỏng và bút toán

### 7.1. Ca A: Supplier invoice FI direct — thuế đầu vào được khấu trừ

**Giả định chỉ để học:** doanh nghiệp ghi chi phí dịch vụ nội bộ 100.000.000 VND, mã `V1` được cấu hình input tax 10%, cho phép khấu trừ toàn bộ, không có WHT, discount, giữ lại thanh toán hay xử lý thuế đặc thù. Các tài khoản `642000`, `133100` và `331000` **chỉ là mã minh họa**; mỗi chart có thể khác.

| Đối tượng | Giá trị |
|---|---|
| Company code | `C100`; country `VN`; document currency VND |
| Tài khoản chi phí | `642000` – Expense |
| Tài khoản thuế đầu vào | `133100` – Input VAT (minh họa account key `VST`) |
| Tài khoản nhà cung cấp | `331000` – AP reconciliation |
| Tax code | `V1` – input tax 10% giả định |
| Taxable base | 100.000.000 VND |
| Tax amount | 10.000.000 VND |
| Gross payable | 110.000.000 VND |

**Đáp án số học:**

```text
Input tax = 100.000.000 × 10% = 10.000.000 VND
Gross AP  = 100.000.000 + 10.000.000 = 110.000.000 VND
```

**Bút toán FI kỳ vọng khi post `FB60` trong tình huống giả định:**

| Tài khoản | Debit (VND) | Credit (VND) | Nguồn xác định |
|---|---:|---:|---|
| Expense `642000` | 100.000.000 | | G/L input line và tax base. |
| Input tax `133100` | 10.000.000 | | Tax procedure condition → `VST` → `OB40`. |
| AP `331000` | | 110.000.000 | Nhà cung cấp và reconciliation account. |
| **Tổng** | **110.000.000** | **110.000.000** | Cân Debit/Credit. |

Người học mở `FB60` nhập các giá trị hoặc dùng chế độ **Simulate** trước khi lưu. Sau đó dùng `FB03`/Display Journal Entry xem tax code, tax base, tax amount, accounting doc và chart account. Nếu hệ thống không hạch toán 10 triệu vào input tax account, **trước tiên** kiểm tra code `V1`, procedure và account key, rồi mới đến `OB40`/G/L master.

### 7.2. Ca B: Sales billing — thuế đầu ra

**Đây là ca độc lập với ca A.** Giả định hóa đơn bán hàng có giá trị trước thuế **100.000.000 VND**, output tax code `A1` 10%, bán trong nước, không có chiết khấu hay phí khác.

| Tài khoản minh họa | Debit (VND) | Credit (VND) |
|---|---:|---:|
| Customer AR `131000` | **110.000.000** | |
| Revenue `511000` | | **100.000.000** |
| Output tax `333100` | | **10.000.000** |
| **Tổng** | **110.000.000** | **110.000.000** |

Nếu **tax condition không xuất hiện trong billing**, tìm ở **SD pricing**: tax classifications, departure country, access sequence và `VK13`. Nếu billing tính đúng 10 triệu nhưng **tài khoản thuế đầu ra sai**, truy tax code `A1` → FI tax procedure → `MWS` (hoặc key thật) → `OB40`. Nếu **revenue** sai nhưng tax G/L đúng, truy **`VKOA`**.

### 7.3. Ca C: MM PO, GR và MIRO — tách GR/IR khỏi VAT

**Đây là ca độc lập với ca A/B.** Mua hàng tồn kho giá **100.000.000 VND**, input VAT giả định **10.000.000 VND**, thuế được khấu trừ đầy đủ, nhận đủ hàng, không có chênh lệch giá/số lượng, planned delivery costs, discount hoặc thuế đặc thù.

**Tại goods receipt** (mô hình tiêu chuẩn minh họa):

| Debit | Credit | Giá trị VND |
|---|---|---:|
| Inventory | GR/IR | 100.000.000 |

**Tại invoice receipt MIRO**:

| Debit | Credit | Giá trị VND |
|---|---|---:|
| GR/IR | | 100.000.000 |
| Input tax (`VST` → G/L) | | 10.000.000 |
| | AP vendor | 110.000.000 |

Cách hạch toán thực tế có thể khác khi **moving average/standard price, price difference, GR-based invoice verification, planned delivery costs, tax included in price, reverse charge, non-deductible tax** hoặc quốc gia áp dụng thuế tại GR. Phải kiểm tra material document và accounting documents của **cả GR lẫn MIRO** trước khi kết luận hạch toán trùng/thiếu thuế.

### 7.4. Ca D: Thuế đầu vào không được khấu trừ

Một invoice dịch vụ có **taxable base 100.000.000 VND**, tax amount giả định **10.000.000 VND** và **100% không được khấu trừ**. Nếu tax code/process key được cấu hình **phân bổ thuế vào chi phí** (thay vì tạo dòng input tax riêng), bút toán minh họa:

| Tài khoản | Debit (VND) | Credit (VND) |
|---|---:|---:|
| Expense, bao gồm phần thuế không được khấu trừ | **110.000.000** | |
| AP vendor | | **110.000.000** |

Vì vậy “không thấy 10.000.000 trên G/L 133100” **chưa chắc là lỗi**. Cần xem tax code tính toán, posting indicator (ví dụ `NVV` phân bổ vào expense) và tax reporting data. Nếu mua **hàng tồn kho/tài sản**, phần không được khấu trừ có thể được vốn hóa vào inventory/asset theo cấu hình và chính sách kế toán; không mặc định đi expense. Nếu chỉ một phần được khấu trừ, phải tách phần deductible/nondeductible và tổng debit/credit theo điều kiện thực tế.

### 7.5. Ca E: Thuế khi chứng từ ngoại tệ

**Ca độc lập:** invoice dịch vụ nước ngoài giả định **1.000 USD trước thuế**, tax rate 10% **chỉ để kiểm tra cơ chế**, tax code/input tax được cấu hình cho một giao dịch được phép chịu loại thuế đó, và tỷ giá tại thời điểm post theo giả định **1 USD = 25.000 VND**. Không có tỷ giá thuế riêng, không có khoản thuế khấu trừ tại nguồn, phí, rounding difference hoặc tax deferred. Dữ liệu không đại diện chính sách áp thuế giao dịch xuyên biên giới nào.

| Khoản | Document currency USD | Local currency VND |
|---|---:|---:|
| Taxable base | 1.000 | 25.000.000 |
| Tax amount 10% | 100 | 2.500.000 |
| Gross payable | **1.100** | **27.500.000** |

Với tax được khấu trừ và post tách dòng, bút toán minh họa:

| Tài khoản | Debit (USD) | Credit (USD) | Debit (VND) | Credit (VND) |
|---|---:|---:|---:|---:|
| Expense | 1.000 | | 25.000.000 | |
| Input tax | 100 | | 2.500.000 | |
| AP vendor | | 1.100 | | 27.500.000 |
| **Tổng** | **1.100** | **1.100** | **27.500.000** | **27.500.000** |

Trong hệ thống thực, kiểm tra **document currency, company code local currency, translation date, exchange rate type, direct/indirect quotation, currency decimals** và nếu được áp dụng **tỷ giá riêng cho thuế**. Khi tỷ giá thuế khác tỷ giá base, SAP có thể post thêm **tax exchange difference** tới account key như `KDT` theo cấu hình. Đây là **vấn đề ngoại tệ**, không phải bằng chứng tax rate 10% bị sai. Thuế hoãn (*deferred tax*), transfer khi thanh toán hoặc khấu trừ nguồn có quy trình riêng và có thể thay đổi ngày/tỷ giá ghi nhận.

## 8. Quy trình kiểm tra cấu hình trên SAP

### 8.1. Bước tiền kiểm trên một chứng từ lỗi

1. **Nhận biết nguồn:** đây là `FB60/FB70`, `MIRO` hay `VF03`? Lấy số FI document, company code, fiscal year và chứng từ tham chiếu.
2. **Xem chứng từ đã post hay simulation:** nếu chỉ là simulation, lưu thông báo lỗi và màn hình tax data; nếu đã post, xem tax line và các G/L accounts, không post thử thêm chứng từ cùng thực tế.
3. **Tính độc lập số học:** taxable base × expected rate; phân biệt giá **net/gross** và khoản không chịu thuế. Nếu net = 100 triệu, rate 10%, tax = 10 triệu. Nếu gross = 110 triệu và rate 10% tính ngược: base = 110 triệu / 1,1 = 100 triệu; tax = 10 triệu.
4. **Xác nhận phạm vi:** currency, company code, country, tax code, tax date, posting date, source document item.
5. **Chọn nhánh:** thiếu code → determination; đúng code nhưng sai amount → calculation; đúng amount nhưng sai G/L → posting/account determination.

### 8.2. Trình tự cấu hình/đối chiếu

| Thứ tự | Đối tượng | Màn hình gợi ý | Bằng chứng kỳ vọng |
|---:|---|---|---|
| 1 | Company code → country → procedure | IMG tax settings / `OBBG` nếu có | Country/procedure phù hợp chứng từ. |
| 2 | Tax code/tax type/condition rate | `FTXP` | Code có thật, input/output đúng, condition rate và date phù hợp. |
| 3 | SD pricing condition (nếu là SD) | `VA03/VF03` → Conditions Analysis; `VK13` | Tax condition record được tìm thấy cho tổ hợp key, tax code trên billing đúng. |
| 4 | PO/MIRO tax code (nếu là MM) | `ME23N`, `MIRO` | Tax code trên PO và invoice hợp lệ; tax base không bị cộng trùng phí. |
| 5 | Tax procedure condition → account key | IMG Check Calculation Procedure | Condition active, account key thực tế rõ ràng. |
| 6 | Process/posting indicator | `OBCN` | Có tạo tax line riêng hay phân bổ chi phí/tài sản đúng thiết kế. |
| 7 | Tax G/L determination | `OB40` | G/L được khai báo cho đúng chart, key, tax code nếu dùng rule này. |
| 8 | G/L master và authorization | `FS00` / Fiori G/L master | Account active, tax category, posting block/currency hợp lệ. |
| 9 | Test/SIMULATE và journal entry | `FB60`/`MIRO`/`VF03`, `FB03` | Số thuế, G/L, debit/credit, currency, tax data và FI document khớp. |
| 10 | Báo cáo thuế/công nợ/GR-IR | Tax reporting app; G/L line items; PO history | Số trên chứng từ gốc và báo cáo cùng phạm vi không lệch. |

**Không sửa toàn bộ cấu hình ngay khi thấy GL sai**. Trước hết kiểm tra đúng **account key** và loại posting indicator; nếu key có distribute-to-expense, việc không có G/L tax riêng là hành vi có thể được thiết kế.

## 9. Chẩn đoán lỗi theo triệu chứng

| Hiện tượng | Nguyên nhân khả dĩ | Cách khoanh vùng |
|---|---|---|
| “Tax code không tồn tại” | Code thiếu ở country/procedure, code sai loại, sai ký tự | `FTXP` theo đúng country và tax procedure; chứng từ FI/MM/SD. |
| Tax code được điền nhưng thuế bằng 0 | Tax code 0%, exemption, taxable base 0, condition inactive, pricing requirement | Kiểm tra tax base, procedure, condition và SD pricing analysis. |
| SD billing không tìm thấy `MWST` | Thiếu condition record, tax classification, departure country hoặc sai pricing date | `VF03` Conditions Analysis, `VK13`, BP/material, validity. |
| MIRO rate khác PO | Tax code bị override, PO khác item, tax date/procedure khác, vendor invoice gross/net khác | `ME23N` item tax code, `MIRO` tax data, base tính thuế. |
| Tax base cao hơn giá net PO | Freight/discount/condition tham gia base, gross price, invoice difference | Xem MM pricing, tax base step và invoice item details. |
| Không tìm được G/L cho transaction key | Chưa khai `OB40` cho key/chart/rule hoặc GL master không hợp lệ | Procedure → `OBCN` → `OB40` → `FS00`. |
| Output tax đưa vào input VAT account | Sai input/output code, account key hoặc `OB40` mapping | Xem type `A/V`, FI tax condition/account key, G/L. |
| Thuế không được khấu trừ nhưng không có tax line | Process key phân bổ vào expense/asset; **có thể đúng** | Check posting indicator, non-deductible setting và base G/L. |
| Thuế đúng nhưng doanh thu sai G/L | SD revenue determination sai | `VKOA` thay vì `OB40`. |
| Thuế đúng nhưng inventory/GR-IR sai G/L | Valuation class, MM transaction key hoặc `OBYC` sai | `OBYC` / material valuation / PO history. |
| Số thuế USD đúng nhưng VND khác kỳ vọng | Translation date, tax exchange rate, decimal, time-dependent rate | Document currency/local currency, exchange rate source và tax date. |
| Tax account đúng nhưng tax report sai ô | Tax reporting mapping/report code thiếu | Báo cáo thuế và tax data; không tự thay OB40 chỉ vì report mapping. |
| Invoice tổng không cân sau rounding | Currency decimals, tax rounding/multiple items, manual amount khác auto amount | Re-simulate từng item và xem rounding/calculate tax flag. |
| Chứng từ cũ và mới cùng tax code khác rate | Time-dependent tax, thay đổi condition records hoặc tax date | Check tax date, validity/rate history, policy thay đổi. |

## 10. Bài thực hành tổng hợp

### 10.1. Đề bài

Trong hệ thống test, công ty `C100` được giả định có tax procedure đã được gán cho country của company code và hai mã thuế **`V1` input**, **`A1` output** với rate **10% giả định**. Hệ thống dùng key input `VST` và output `MWS` cho hai mã này; tax amount được post thành tax line riêng. Chart G/L huấn luyện có:

| Key và tài khoản | Ý nghĩa |
|---|---|
| `VST` → G/L `133100` | Input VAT receivable (giả định). |
| `MWS` → G/L `333100` | Output VAT payable (giả định). |
| `642000` | Expense. |
| `331000` | AP. |
| `131000` | AR. |
| `511000` | Revenue. |

**Nghiệp vụ 1 – nhà cung cấp:** hóa đơn dịch vụ trong nước có net amount **80.000.000 VND**, tax code **`V1`**, không có discount/WHT.

**Nghiệp vụ 2 – khách hàng:** billing bán hàng có net **150.000.000 VND**, tax code **`A1`**, không có discount; giả sử SD pricing đã xác định đúng mã thuế.

Trên tenant, người học cần:

1. Đọc `FTXP`, ghi bằng chứng tax type, tax percentage, calculation condition được dùng.
2. Truy tax procedure và account key, đối chiếu `OBCN`/`OB40` theo chart.
3. Mô phỏng hai nghiệp vụ độc lập, giải thích tax base, tax amount, gross, debit/credit.
4. Cố ý phân tích hai tình huống (không cần đổi cấu hình): (a) invoice có đúng tax rate nhưng báo lỗi missing tax account; (b) billing không có tax condition. Chọn chính xác nơi kiểm tra đầu tiên cho từng tình huống.
5. Lưu kết quả mô phỏng và mẫu đối chiếu G/L tax line với tax code trên chứng từ.

### 10.2. Đáp án tự đối chiếu

| Kết quả | Nghiệp vụ 1 – AP input tax | Nghiệp vụ 2 – AR output tax |
|---|---:|---:|
| Tax base | 80.000.000 VND | 150.000.000 VND |
| Tax amount 10% | **8.000.000 VND** | **15.000.000 VND** |
| Gross amount | **88.000.000 VND** | **165.000.000 VND** |
| Tax G/L | Input `133100`, **Debit 8.000.000** | Output `333100`, **Credit 15.000.000** |
| Đối ứng | Expense Debit 80.000.000; AP Credit 88.000.000 | AR Debit 165.000.000; Revenue Credit 150.000.000 |
| Dòng thuế xuất hiện? | Có, vì giả định `VST` post separate tax line | Có, vì giả định `MWS` post separate tax line |

Hai nghiệp vụ là **hai phép thử độc lập**. Không cộng dồn debit/credit giữa AP và AR để “cân” một chứng từ. **Missing tax account** cần tìm tại account key/`OB40`/G/L; **missing tax condition trên billing** cần bắt đầu từ SD pricing analysis, tax classifications và `VK13`.

### 10.3. Mẫu bằng chứng chấp nhận

| Hạng mục | Kết quả cần lưu | Trạng thái |
|---|---|---|
| Company code/country/tax procedure | ID và screen cấu hình/đọc | PASS nếu đúng assignment. |
| Tax code input/output | `V1`, `A1` và loại/rate/condition | PASS nếu đúng giả định test. |
| Account key / posting indicator | `VST`, `MWS`, separate tax lines | PASS nếu khớp procedure. |
| OB40 | Key/chart/tax code rule → đúng tài khoản | PASS nếu có mapping hợp lệ. |
| FI simulation | Net, tax, gross, debit = credit | PASS nếu khớp số học. |
| Tax report / FI line item | Code, tax base, amount, GL và kỳ | PASS nếu truy được nguồn gốc. |
| Chênh lệch được phát hiện | Lỗi + nguyên nhân + bằng chứng + owner | Không đánh PASS khi chưa giải thích được. |

## 11. Kiểm soát thay đổi và đối chiếu sau triển khai

- Tax code dùng chung có thể đã xuất hiện trong **PO, sales orders, condition records, pricing documents, open invoices và tax reports**. Trước thay đổi, đánh giá doanh nghiệp có cần **tax code mới** cho mức thuế khác thay vì sửa rate cũ hay không; với time-dependent taxes, đánh giá khả năng áp dụng theo ngày.
- **Transport/configuration** phải được thử ở cùng localization và company codes mục tiêu, có sign-off của FI/MM/SD và bộ phận thuế. Không tự đổi rate hoặc chart account trên production khi chưa có chính sách nghiệp vụ và thủ tục phê duyệt.
- Kiểm tra các chứng từ **reverse charge, deferred tax, import VAT, non-deductible tax, WHT** riêng; chúng có thể tạo nhiều tax condition lines và account keys, không suy từ hai ví dụ input/output đơn giản.
- Khi tax amount tính bằng **ngoại tệ**, đối chiếu số ở document currency và local currency, ngày dịch tỷ giá, tax conversion, exchange difference và rounding; không thay thuế suất để chữa lỗi quy đổi.
- Trước và sau thay đổi, lưu **tax code, condition type/rate, account key, GL mapping, test invoice/credit memo, tax report output**. Có cơ chế đối chiếu giữa **SD billing/MM invoice, FI tax document và tax reporting**; nếu số lượng chứng từ hoặc bút toán khác nhau, truy document flow thay vì chỉ so tổng.
- Dữ liệu **thuế đầu vào không được khấu trừ** có thể phân bổ vào expense/inventory; điều kiện khấu trừ phải được phòng thuế xác nhận theo quy định áp dụng cho doanh nghiệp. SAP Functional kiểm chứng cơ chế đã được phê duyệt, không tự đặt thuế suất pháp lý.

## 12. Câu hỏi ôn tập

1. Vì sao sửa **`OB40`** không giải quyết trường hợp SD billing không tìm được tax condition `MWST`?
2. `VST` và `MWS` là loại đối tượng nào và ở đâu xác định tài khoản thuế của chúng?
3. Khi mã thuế có phần không được khấu trừ, vì sao số thuế có thể cộng vào expense/inventory thay vì một tax G/L riêng?
4. Tax code đúng nhưng số thuế vẫn sai; bạn cần kiểm tra thêm những **date**, **base**, **condition** và **rounding** nào?
5. Nếu MIRO VAT đúng nhưng GR/IR G/L sai, sẽ kiểm tra `OB40` hay `OBYC`?
6. Một chứng từ USD có số thuế USD đúng nhưng local currency khác phép tính tỷ giá ở header. Có thể có những nguyên nhân nào?
7. Tại sao trên FI simulation có debit = credit vẫn chưa đủ chứng minh đã áp thuế đúng nghiệp vụ?

**Gợi ý trả lời:** (1) `OB40` xác định tax G/L, còn billing condition phụ thuộc SD pricing; (2) account/transaction keys từ tax procedure, map ở `OB40`; (3) posting indicator và chính sách non-deductible; (4) tax date, pricing date, tax base, code rate, time-dependent validity, currency/rounding; (5) `OBYC` và MM valuation; (6) tax exchange rate riêng, translation date, currency decimals hoặc rounding; (7) phải kiểm tra tax code, tax type, base và tax reporting có khớp nghiệp vụ.

## 13. Tài liệu SAP tham khảo

Các trang tài liệu sau mô tả cơ chế nền tảng. Khi làm trên tenant, luôn chọn **release, country version, SAP S/4HANA deployment model và tax procedure** thực tế:

- [SAP Help – Maintaining Tax Code Properties (FTXP và bảng T007A)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/0e6bd0531d8b4208e10000000a174cb4.html).
- [SAP Help – Maintaining Tax Code Condition Records (FTXP, A003)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/116bd0531d8b4208e10000000a174cb4.html).
- [SAP Help – Tax Calculation in MM and FI](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/9b6bd0531d8b4208e10000000a174cb4.html).
- [SAP Help – Maintaining Tax Accounts for Tax Codes (OBCN, OB40, transaction key)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/146bd0531d8b4208e10000000a174cb4.html).
- [SAP Help – Input Tax in Vendor Line Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/9e4bd953189a424de10000000a174cb4.html).
- [SAP Help – Customizing Master Data Tax Indicators in SD](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/506bd0531d8b4208e10000000a174cb4.html).
- [SAP Help – Tax Code Determination via Condition Records](https://help.sap.com/docs/SUPPORT_CONTENT/ssm/3362944191.html).
- [SAP Help – Posting Documents in a Foreign Currency](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/2f2bd353c6244308e10000000a174cb4.html).
- [SAP Help – Example: Conversion of Taxes at Official Exchange Rate](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/5476d0531d8b4208e10000000a174cb4.html).
