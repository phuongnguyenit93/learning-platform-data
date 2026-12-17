# Phối hợp xử lý phiếu hỗ trợ khi billing đã hoàn tất nhưng chưa có chứng từ FI và người dùng yêu cầu chạy lại

## 1. Tình huống và nguyên tắc xử lý

Bộ phận bán hàng báo: **“Billing đã hoàn tất, khách hàng đã nhìn thấy hóa đơn, nhưng kế toán không tìm được FI document. Hãy chạy lại billing ngay.”** Đây là một sự cố liên phân hệ **SAP SD Billing – FI-AR – FI-GL**, có thể kéo theo thuế, doanh thu, **CO-PA/Margin Analysis**, chứng từ điện tử và công nợ khách hàng. Nếu nhầm **chạy lại tạo billing** với **release billing hiện có vào kế toán**, doanh nghiệp có nguy cơ phát hành trùng hóa đơn hoặc ghi nhận trùng công nợ, doanh thu và thuế.

Bài thuộc chương **Chẩn đoán sai lệch** của mô-đun **SAP_FUNCTIONAL**. Năng lực trọng tâm là cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất, logistics, cùng truy vết dữ liệu chủ và bút toán xuyên **SD – FI/CO – MM** để xác định sai lệch. Chủ đề hẹp của bài là **điều phối một phiếu hỗ trợ**, không phải hướng dẫn phát hành lại mọi hóa đơn lỗi.

Sau bài, người học có thể:

1. Phân biệt **billing document đã lưu**, **billing status Completed**, **accounting transfer/posting status** và **FI journal entry thực sự tồn tại**.
2. Phát hiện các trường hợp **không cần FI document** (ví dụ pro forma), đã hạch toán qua luồng đặc thù hoặc FI đã có nhưng người dùng tìm sai.
3. Tái hiện lỗi tại **VF03/VF02/VFX3** hoặc ứng dụng **Manage/Change Billing Documents**; truy thông báo từ **pricing, account determination, customer master, tax, posting period, accounting interface**.
4. Đề xuất cách **release đúng billing document hiện có** sau khi khắc phục nguyên nhân, có kiểm tra trước–sau để tránh xử lý trùng.
5. Phối hợp **SD, FI, Master Data, Basis/Integration và nghiệp vụ hóa đơn điện tử**, lưu bằng chứng đủ để đóng ticket và truy soát sau này.

> **Nguyên tắc an toàn:** khi chưa biết vì sao không có FI journal, **không chạy lại VF01/VF04, không copy billing, không hủy bằng VF11, không tự ghi FI thủ công và không xóa queue/update record**. Trước tiên xác nhận loại billing và đối chiếu trạng thái/chứng từ hiện hữu. Trong môi trường thật, mọi thao tác **Release to Accounting** đều là hành động có thể tạo bút toán nên cần người có quyền và quy trình phê duyệt.

**Phạm vi:** ví dụ transaction SAP GUI phù hợp với SAP ERP và SAP S/4HANA on-premise/private edition; các ứng dụng Fiori có thể có tên, quyền và luồng khác trong S/4HANA Cloud. Số liệu/mã chứng từ trong bài đều là giả lập. Nếu doanh nghiệp dùng **FI-CA, invoice list, eDocument hoặc distributed posting qua IDoc**, phải đi theo thiết kế tích hợp thực tế thay vì suy ra FI-AR journal tại cùng client.

## 2. Làm rõ từ “hoàn tất” và “chạy lại”

### 2.1. Những trạng thái có thể khác nhau

| Tầng | Người dùng có thể thấy | Điều đó chứng minh | Chưa chứng minh |
|---|---|---|---|
| **SD billing** | Billing document number đã tạo và lưu, PDF/output sinh thành công | SD đã lưu tài liệu billing | FI/AR/GL đã post. |
| **Manage Billing Documents** | **Completed** | Tài liệu đã đi đến trạng thái completed theo loại billing/luồng | Không nhất thiết có local FI journal nếu pro forma, invoice list hay IDoc. |
| **Accounting transfer/posting** | To be posted / Posting Error / Canceled / journal created | Trạng thái chuyển từ SD sang kế toán | Cần xem journal reference và hệ thống đích. |
| **FI accounting** | Accounting document / journal entry hiển thị trong Document Flow | Có tài liệu FI liên kết mà người dùng có quyền xem | Chưa đủ xác định đúng G/L, số tiền, kỳ, ledger, tax, CO. |
| **Output / eDocument** | Invoice đã gửi khách, đã cấp số hoặc trạng thái báo cáo thuế | Có phát hành/tuân thủ ở kênh tương ứng | Không tự bảo đảm FI posted đúng; việc phát hành lại có rủi ro pháp lý. |
| **AR customer open item** | Phát sinh dòng phải thu ở đúng payer | Công nợ được ghi trong FI-AR | Không chứng minh payment đã thu hoặc clearing xong. |

Ở SAP Fiori **Manage Billing Documents**, trạng thái **Completed** thường là đã post FI nhưng cũng được dùng cho một số tài liệu **không liên quan tới kế toán** (pro forma) hoặc **được xử lý qua invoice list/IDoc**. Vì vậy câu “Completed mà không FI” **có thể hợp lệ**. Cần xem **billing type**, cách giao tiếp kế toán và **Accounting Posting/Transfer Status**, không chỉ một nhãn trên màn hình.

### 2.2. “Chạy lại” là yêu cầu mơ hồ và nguy hiểm

| Người dùng nói | Có thể đang yêu cầu | Nguyên tắc xử lý |
|---|---|---|
| “Chạy lại billing” | **VF01/VF04** tạo một billing document mới từ delivery/sales order | **Không** nếu billing gốc còn hiệu lực; kiểm nguy cơ duplicate. |
| “Đẩy qua FI lần nữa” | **Release to Accounting** của **chính billing document hiện có** | Chỉ làm sau khi chứng minh chưa post, lỗi đã sửa và được phê duyệt. |
| “Gửi lại hóa đơn” | Reprint/resend output/eDocument/EDI | Là luồng output, không mặc định tạo FI journal mới. |
| “Chạy lại job” | Restart background billing/release job | Kiểm job selection, logs, đối tượng đã xử lý, trạng thái từng document; không rerun hàng loạt tùy tiện. |
| “Hủy rồi làm lại” | VF11 cancellation và lập billing mới | Chỉ khi cần hủy nghiệp vụ, được SD/FI/Tax phê duyệt; không dùng như bước chẩn đoán mặc định. |

Một ticket tốt phải ghi **billing number**, yêu cầu đầu ra cần đạt (**có FI document và bút toán đúng** hay **resend output**), cùng người phê duyệt. Người tiếp nhận **không thực hiện “run again” ngay** chỉ vì có áp lực về kỳ doanh thu.

## 3. Sơ đồ quyết định đầu tiên

```mermaid
flowchart TD
    A["Ticket: Billing Completed, không thấy FI; yêu cầu rerun"] --> B["Xác minh billing ID, loại, company code, posting status, document flow"]
    B --> C{"Billing type có thực sự FI-relevant?"}
    C -->|"Không: pro forma / loại đặc biệt"| D["Giải thích hợp lệ; kiểm luồng được thiết kế; không release mù"]
    C -->|"Có"| E{"Accounting journal đã tồn tại ở nguồn/đích?"}
    E -->|"Có"| F["Truy quyền, year/company code, linked docs, ledger/AR report; không tạo trùng"]
    E -->|"Không"| G{"SD billing bị canceled hoặc có invoice thay thế?"}
    G -->|"Có"| H["Truy document flow, cancellation/credit memo; kiểm nghiệp vụ trước"]
    G -->|"Không"| I["Đọc posting error/accounting transfer status; log"]
    I --> J["Khoanh vùng pricing / VKOA / tax / BP / posting period / auth / interface"]
    J --> K["Khắc phục có approval; xác nhận no existing FI"]
    K --> L["Release đúng billing gốc qua VF02/VFX3 hoặc Fiori"]
    L --> M{"FI journal created?"}
    M -->|"Không"| N["Giữ ticket Open; lấy lỗi mới; xử lý nguồn; không post bù"]
    M -->|"Có"| O["Đối chiếu FI AR/revenue/tax, date/currency, dimensions; đóng ticket"]
```

**Chú ý:** chứng từ **hủy** không giống chứng từ **chưa chuyển sang kế toán**. Một invoice đã hủy và cancellation document có thể đều không tạo FI nếu invoice gốc chưa từng post FI, tùy luồng chuẩn; không cố ép post FI cho invoice đã bị hủy.

## 4. Thu thập thông tin phiếu hỗ trợ

### 4.1. Tối thiểu phải có ngay từ người yêu cầu

| Trường | Ví dụ giả định | Mục đích |
|---|---|---|
| Ticket ID, người yêu cầu, thời điểm | `INC-SD-0041`; 15/12/2026 09:45 | Thứ tự điều tra và audit. |
| System/client | `QAS / 210` | Không nhầm tenant với production. |
| SD billing document | `90000741` | Khóa chính để truy; **không** dựa riêng PDF. |
| Billing type | `F2` – invoice chuẩn, nếu tenant dùng mã này | Phân biệt FI-relevant vs pro forma/special case. |
| Company code, sales org, payer | `C100`, `S100`, `CUST-720` | Chọn đúng FI source và reconciliation account. |
| Billing date, expected FI posting date | 15/12/2026 | Xác định kỳ/thuế và lỗi posting period. |
| Net, tax, gross, currency | 30.000.000 + 3.000.000 = 33.000.000 VND | Xác nhận business amount. |
| Accounting status + message | “To be posted – account determination error” (ví dụ) | Phân loại nhánh. |
| Related sales order/delivery | `40000121` / `80000121` | Truy document flow và nguồn pricing. |
| Invoice output/eDocument status | Đã gửi / chưa gửi / chưa xác minh | Nguy cơ phát hành trùng hoặc sai thuế. |
| FI accounting document link | Trống/chưa xác minh | Tránh kết luận chưa post chỉ vì một màn hình. |
| Deadline, business impact, approver | Kỳ khóa sổ, SOX/tax, owner FI/SD | Xác định mức ưu tiên, phê duyệt hành động. |

**Không cần yêu cầu người dùng cung cấp dữ liệu nhạy cảm của khách hàng ngoài những trường thực sự phục vụ điều tra.** Trong log/ticket, che thông tin thanh toán hoặc thông tin cá nhân theo quy định của doanh nghiệp.

### 4.2. Nhật ký sự kiện cần xây

| Thời điểm | Hệ thống | Sự kiện | Trạng thái | Bằng chứng |
|---|---|---|---|---|
| 15/12 09:00 | SD | Billing tạo từ delivery | Saved | VF03 + document flow. |
| 15/12 09:02 | SD/Accounting interface | Tự động chuyển FI thất bại | Posting error | Error text/log. |
| 15/12 09:05 | Output | PDF đã gửi khách | Sent | Output/eDocument status. |
| 15/12 09:45 | Service Desk | Người dùng yêu cầu rerun | New | Ticket. |
| Sau khi điều tra | SD/FI | Sửa root cause, release một lần | Posted/Failed | Approval + job/audit log. |
| Hậu kiểm | FI | Journal entry và AR open item đã khớp | Verified | FI document và report. |

Các mốc là **minh họa**. Trong case thực, phải ghi **posting date**, **system timestamp** và **business event** riêng để xác định có post vào kỳ kế toán đúng hay không.

## 5. Chẩn đoán trong SD trước khi chạm tới FI

### 5.1. Xem billing document và document flow

Trong SAP GUI:

1. Mở **`VF03` – Display Billing Document** với billing ID chính xác.
2. Ghi billing **type/category, sales organization, company code, payer, billing date, net amount, tax amount, currency, cancellation status** và tài liệu tham chiếu.
3. Mở **Document Flow / Accounting Documents** hoặc menu xem accounting documents, kiểm đã có FI/CO document liên kết hay chưa.
4. Xem **Header Details → Posting Status / Accounting Status** và thông điệp nếu có. Theo release, có thể đọc trạng thái qua ứng dụng Fiori **Manage Billing Documents** hoặc **Change Billing Documents**.
5. Kiểm **Conditions/Pricing Analysis**: net, discount, freight, tax condition, account assignment/revenue account determination. Ghi số lượng item và các pricing errors.
6. Kiểm hóa đơn có phải **cancellation document** hoặc đã bị cancel, có credit memo, invoice list, pro forma hay posting to different accounting destination không.
7. Đối chiếu output/eDocument: giấy tờ đã in/gửi hay cấp số pháp lý; nếu đã phát hành, xử lý với tax/legal trước khi sửa nội dung hóa đơn.

**Không đổi ngày billing, giá hoặc tax code ngay trong VF02** khi chưa biết vì sao lỗi. Việc đổi tax/billing date có thể ảnh hưởng hóa đơn đã gửi và kỳ kế toán.

### 5.2. Đọc posting status đúng nghĩa

Một số hệ thống biểu diễn **Accounting Transfer Status** bằng các mã như:

| Mã thường gặp | Mô tả tham khảo | Điều cần làm |
|---|---|---|
| **Blank** | Error in accounting interface | Kiểm log/error message và accounting interface. |
| **A** | Billing document blocked for forwarding to FI | Kiểm posting block tại billing hoặc billing type. |
| **B** | Journal entry not created, ví dụ account determination error | Truy pricing/account determination trước release. |
| **C** | Journal entry đã được tạo | **Dừng mọi retry**, tìm tài liệu FI đúng đối tượng/đích. |
| **E** | Canceled, trong các luồng/cấu hình hỗ trợ | Xác minh cancellation flow; không release như hóa đơn bình thường. |

**Mã và mô tả phải đối chiếu với đúng trường/release.** Ví dụ **VBRK-RFBSK** là trường trạng thái chuyển sang kế toán trong nhiều hệ SAP GUI; một Fiori app có thể hiển thị **To be posted/Completed/Posting Error** khác tên. Không chỉ nhìn nhãn tổng quát “Completed” để đoán code; việc map trạng thái cần xác nhận trên tenant.

### 5.3. Trường hợp Completed nhưng **FI không cần tạo**

Một số loại tài liệu như **pro forma invoice** (thường là F5/F8 trong SAP standard, nhưng tenant có thể custom) **không tạo FI**. Trạng thái Completed là phù hợp; không release vào AR. Tương tự, **invoice list** hoặc chuyển qua **IDoc/FI-CA** có thể khiến journal không nằm tại nguồn/đúng đối tượng người dùng đang tìm.

Kiểm tra cụ thể:

- Billing type và customizing: loại tài liệu có **relevant for accounting** không; có posting block mặc định hay không?
- Nếu **pro forma**: mục đích phục vụ hải quan/giả lập, không là yêu cầu đòi tiền. Kết luận **“không FI là expected behavior”** nếu business type đúng; cần lập hóa đơn thực riêng qua quy trình được duyệt khi nghiệp vụ đòi ghi nhận doanh thu.
- Nếu **invoice list / IDoc / FI-CA / giao diện bên ngoài**: kiểm **target system**, message status và tài liệu kế toán ở nơi nhận. **Không** yêu cầu nguồn FI-AR tại cùng client phải có journal nếu thiết kế đã chuyển trách nhiệm sang hệ khác.
- Nếu **credit/debit memo/cancellation**: xác nhận tính kế toán của tài liệu đó, dấu tiền và chứng từ tham chiếu; không gộp nhiều bản ghi vào một hóa đơn gốc.
- Nếu **user không có quyền** hoặc dùng báo cáo filter sai ledger/company code/year, “không thấy” không có nghĩa là “không tồn tại”.

**Kết quả ticket hợp lệ có thể là “No action needed – non-accounting-relevant billing document”**, kèm bằng chứng loại billing và giải thích cho người dùng.

## 6. Xác minh chứng từ FI có thật hay không

Để tránh post lại một giao dịch đã hạch toán, cần kiểm tra **hai chiều**:

**Từ SD tới FI:** billing number → accounting documents / document flow → FI document number + company code + fiscal year → journal entry.

**Từ FI về SD:** FI document / reference source → SD billing document number → xác nhận amount và payer. Khi cần tra kỹ thuật, các trường reference **AWTYP/AWKEY** trên FI header hoặc source reference ở Universal Journal có thể liên quan; việc lưu/định dạng phụ thuộc release và interface. **Không tìm trùng chỉ bằng số FI document**, vì nhiều company codes/fiscal years có thể dùng cùng dãy số.

| Kiểm tra | Điều kiện xác minh |
|---|---|
| Company code và fiscal year | Cùng company code của payer/billing transfer; năm hạch toán đúng. |
| FI document | Có journal ID thực, trạng thái **posted** và reference tới billing gốc. |
| Ledger/view | Xem đúng ledger/report và kỳ; không cộng nhầm entry view + G/L view. |
| AR subledger | Customer/payer có dòng phải thu theo billing hoặc luồng được thiết kế. |
| Revenue và tax | Account determination, tax code và amount khớp billing. |
| Reversal/cancellation | Nếu FI đã bị đảo, xem chứng từ gốc–đảo và điều kiện hiện tại. |
| External target | Nếu via IDoc/FI-CA, đối chiếu destination/acknowledgment và chứng từ đích. |

Trong SAP S/4HANA, ứng dụng **Display Journal Entries**, **Display Line Items in General Ledger**, **Manage Customer Line Items** hoặc `FB03`/`FBL5N` (nếu có) giúp kiểm. Trong trường hợp kế toán không thấy journal, hãy hỏi rõ **đã tìm theo billing source reference hay chỉ lọc G/L/period?**

**Bằng chứng ưu tiên:** liên kết tài liệu thực từ SD/FI và trạng thái accounting transfer. Một screenshot không có dòng FI dưới một filter hẹp chỉ là **bằng chứng chưa đủ**.

## 7. Những nguyên nhân lỗi chuyển SD Billing sang FI

### 7.1. Pricing và account determination

| Nhóm lỗi | Triệu chứng khi release | Điều tra chính |
|---|---|---|
| **Thiếu revenue G/L** | Không tìm account ở billing transfer | SD account determination analysis, `VKOA`, customer/material account assignment groups, account keys và chart of accounts. |
| **Pricing incomplete** | Condition bắt buộc missing/inactive, billing incomplete | `VF03/VF02` → Conditions/Analysis; access sequence, condition records, pricing date, requirement. |
| **Tax account hoặc tax code sai** | Tax G/L không có, tax category không chấp nhận code, missing tax code | Tax condition, tax code, `FTXP`, tax account key/`OB40`, G/L master. |
| **Customer reconciliation account sai/thiếu** | Không tạo dòng phải thu hoặc payer master incomplete | `BP` customer company-code data, reconciliation account, posting block, master consistency. |
| **Account master** | G/L không có trong company code, bị block, sai tax category/currency | `FS00` / Manage G/L Account Master Data và mapping. |
| **CO/profitability dimensions** | CO object, profit center, segment hoặc document splitting invalid | Account assignment, profit center derivation, controlling area, CO-PA/Margin Analysis, validation/substitution. |

**Phân biệt:**

- **`VKOA`** xác định tài khoản doanh thu trong SD theo các account assignment keys, chart/account groups và condition.
- **`OB40`** liên quan đến tài khoản thuế theo tax procedure/account key.
- **`OBYC`** thường liên quan inventory/COGS/PGI; **không** phải điểm đầu tiên để sửa lỗi **revenue account** tại billing.
- Reconciliation G/L của payer lấy từ **BP/customer master** theo company code và cấu hình; không tự thay bằng tài khoản doanh thu.
- Khi SD pricing thiếu hoặc sai, **không chữa bằng cách gán G/L thủ công trong FI**.

### 7.2. Kỳ hạch toán, ngày và currency

| Triệu chứng | Lý do có thể | Phối hợp |
|---|---|---|
| Posting period closed | Kỳ FI G/L chưa mở, loại tài khoản bị chặn, posting date thuộc kỳ đã khóa | FI Close xem cấu hình kỳ (ví dụ `OB52`); không tự mở kỳ cũ. |
| FI posting date khác billing date | Có ngày post riêng hoặc rule kế thừa ngày chứng từ | FI/SD xác nhận policy, tác động báo cáo và thuế. |
| Error currency/rate | Không có tỷ giá, exchange rate type/date sai, company code currency mismatch | FI kiểm currency customizing, tỷ giá, document/local currency. |
| Tax date vs posting date lệch | Tax procedure hoặc quy định pháp lý yêu cầu ngày khác | FI Tax/Legal xác nhận cách xử lý hợp lệ. |
| Billing cần điều chỉnh sau khi khách đã nhận | Chỉnh billing date/pricing có thể ảnh hưởng output/eDocument | SD + Finance + Tax/Legal chấp thuận; có thể cần cancellation/credit. |

SAP S/4HANA có thể cho phép đặt **FI posting date khác billing date** qua ứng dụng **Change Billing Documents** trước khi transfer, tùy release/cấu hình. Việc dùng ngày tháng khác phải đúng **period, tax và chính sách doanh thu**, không dùng thủ thuật đổi ngày để bypass khóa sổ.

### 7.3. Block, quyền và lỗi giao diện

- **Accounting posting block** có thể đặt tại billing document hoặc billing type; ngay cả khi tài khoản/tax hoàn chỉnh, việc tự động chuyển FI có thể bị chặn để cần **release thủ công**.
- Thiếu authorization hoặc trạng thái incomplete khiến release thất bại. Ghi **message ID/number, transaction/app, user, timestamp**, rồi phối hợp owner quyền, không xin cấp quyền rộng cho mọi người.
- Nếu job/background release không chạy, kiểm **Schedule Billing Release** job, selection criteria, status và logs. Trong một số mô hình có **update task** hoặc interface bất đồng bộ, xem `SM13`, `SLG1`, `SM37` hoặc interface monitor theo kiến trúc.
- **Không mặc định** mọi SD→FI nội bộ đều có qRFC hoặc IDoc. Chỉ kiểm **`WE02/WE05`, `BD87`, `SMQ1/SMQ2`, middleware** khi cấu hình và document flow thực sự dùng một kênh đó.
- Nếu có **FI-CA** hoặc target bên ngoài, owner đối chiếu phải kiểm tài liệu ở **hệ kế toán đích**, không tạo FI-AR thứ hai ở hệ nguồn chỉ vì màn hình không có document local.

## 8. Thực hành chẩn đoán trên SAP GUI/Fiori

### 8.1. Điều tra chỉ đọc (L1/L2)

1. Mở **`VF03`**, ghi billing ID/type, payer, billing date, net/tax/gross, accounting status, cancellation status.
2. Xem **Document Flow → Accounting Documents**; nếu có số FI, mở và xác minh reference. Nếu **AccountingTransferStatus C** theo release đang dùng, ưu tiên truy FI, không retry.
3. Nếu chưa thấy FI, phân loại có **FI relevant** không; kiểm pro forma, invoice list, IDoc/FI-CA.
4. Mở **`VFX3 – Release Billing Documents for Accounting / danh sách billing bị chặn** hoặc app **Manage Billing Documents** lọc **To Be Posted / Posting Error**. Xác định document và error type; không bấm release ngay khi chưa có approval.
5. Với billing Fiori, kiểm **Change Billing Documents** / **Schedule Billing Release (F1518)** và job status. Có thể chọn đúng **một billing number** thay vì selection quá rộng.
6. Nếu message error chưa rõ, ở màn hình **Change Billing Documents** có thể dùng **Billing Document → Release to Accounting** để hệ thống hiện lỗi; **đây là thao tác post thật nếu thành công**, nên chỉ thực hiện trong **test/sandbox hoặc dưới authorization và phê duyệt production**.
7. Lấy error text đầy đủ; xác định nguyên nhân theo pricing/account/period/master/tax/CO/authorization, truy cấu hình và master trong chế độ display.
8. So với một billing **tương đồng đã post thành công** (cùng company code, billing type, payer group, tax/movement, date) để tìm khác biệt có ý nghĩa; không kết luận chỉ từ số invoice khác.

### 8.2. Khắc phục, kiểm tra trước khi release

1. **SD Functional** xác nhận lỗi thật và điều kiện billing còn hợp lệ, không canceled, không pro forma. 
2. **FI Functional** xác nhận account determination/tax/period/currency và expected journal entry; nếu cần đổi cấu hình, thực hiện qua change request, test và approval.
3. **Master Data** sửa BP/G/L/pricing records nếu chứng minh thiếu/sai và được phân quyền.
4. **Tax/Legal** kiểm nếu hóa đơn đã phát hành và sửa ngày/giá/thuế có hệ quả pháp lý.
5. **Lần cuối tìm chứng từ FI** theo source billing ở đúng company code/year/đích, cùng check scheduled/background release jobs để không có xử lý song song.
6. Ghi **snapshot trạng thái trước release**, người thao tác và phạm vi chính xác **billing number**. Nếu nhiều người/automated job đang release cùng đối tượng, thống nhất một owner tránh race condition.
7. Sau khi root cause đã sửa và approval rõ ràng, dùng chức năng được hỗ trợ: **`VF02` → Billing Document → Release to Accounting**, **`VFX3`** hoặc Fiori **Manage/Change Billing Documents**. Với job **F1518**, dùng selection theo đúng billing ID và giữ job log.
8. Lưu message success/error; **không bấm release liên tục** nếu chưa xác định lần đầu đã post chưa. Nếu có lỗi, dừng, ghi error và quay lại bước điều tra.

### 8.3. Hậu kiểm bắt buộc sau release

- **SD:** accounting status chuyển sang journal created/posted theo release; document flow có accounting document liên kết, không có invoice/cancellation mới ngoài dự kiến.
- **FI-AR:** có đúng **một** customer receivable document hợp lệ cho billing theo thiết kế; payer, reconciliation account, posting date, due date đúng.
- **FI-GL:** đúng revenue G/L, output VAT, document currency/local currency, debit/credit cân, ledger, profit center/segment và các chiều bắt buộc.
- **CO/Margin Analysis:** nếu tích hợp, revenue/margin characteristics đúng; không có đối tượng cost center/profitability segment sai.
- **MM/Delivery:** **PGI và COGS** (nếu có) đã ghi riêng theo delivery; không tạo lại GI để “bù” billing.
- **Output/eDocument:** không resend hoặc phát hành hóa đơn thứ hai chỉ vì FI journal đã được tạo; kiểm tra trạng thái output và quy định địa phương.
- **Audit:** FI document number + company code + fiscal year, log release, lỗi gốc, thay đổi cấu hình và owner/approval được đính kèm ticket.

**“Release successful” vẫn chưa đủ:** ghi nhận doanh thu, thuế và AR phải **đúng tài khoản/số tiền/currency/kỳ/chiều phân tích**; nếu sai phải xử lý theo quy trình correction có phê duyệt, không chỉ đóng ticket vì status xanh.

## 9. Vai trò phối hợp trong phiếu hỗ trợ

| Vai trò | Trách nhiệm chính | Điều không nên làm |
|---|---|---|
| **Người yêu cầu / Sales Operations** | Gửi billing ID, bối cảnh khách hàng, tác động, chứng từ output/eDocument và kỳ yêu cầu | Không tự tạo billing thứ hai hoặc hủy invoice khi chưa có kết luận. |
| **Service Desk (L1)** | Kiểm input, phân loại ticket, thu trạng thái/screenshot, xác minh quyền và chuyển tuyến | Không cam kết “rerun ngay” hoặc giải thích lỗi kế toán chưa được xác minh. |
| **SD Functional (L2 owner)** | Kiểm billing type, document flow, pricing, accounting block, thao tác release theo quyền | Không thay pricing/tax đã phát hành nếu chưa có approval. |
| **FI/CO Functional** | Kiểm kỳ, revenue/tax/AR G/L, company code, dimensions, kỳ ghi nhận, journal hậu kiểm | Không post FI manual để che lỗi interface hoặc mở kỳ tùy tiện. |
| **Master Data** | Kiểm BP, G/L, condition records và tính hợp lệ | Không sửa master đại trà chỉ để một billing chạy được. |
| **Basis / Technical / Integration** | Phân tích log, job, update/RFC/IDoc nếu đúng kênh, quyền và hiệu năng | Không xóa update/queue/log để ẩn lỗi hoặc retry hàng loạt. |
| **Tax/Legal / eInvoice team** | Kiểm việc đã phát hành hóa đơn, số pháp lý, sửa/hủy và điều kiện ghi nhận thuế | Không cho phát hành lại khi có nguy cơ trùng số/vi phạm quy định. |
| **Process owner / FI Close** | Phê duyệt xử lý production, cut-off, posting date, mức ưu tiên và sign-off | Không chấp thuận skip kiểm duplicate vì deadline. |

**RACI rút gọn cho bước có thể post FI:** SD owner thực hiện/điều phối, FI owner xác nhận định khoản/kỳ và là bên phê duyệt nghiệp vụ theo phân quyền, Basis hỗ trợ kỹ thuật, người yêu cầu nhận thông tin kết quả. Chính sách RACI thực tế có thể khác, nhưng phải luôn có **một owner**, một **bằng chứng phê duyệt** và một **người kiểm tra hậu kiểm**.

### 9.1. Các trạng thái ticket đề xuất

| Trạng thái ticket | Khi nào dùng | Exit criteria |
|---|---|---|
| **New / Triage** | Nhận yêu cầu thiếu FI | Có billing ID, system, status, impact. |
| **Investigating** | Chưa rõ nguồn chênh | Đã kiểm FI relevance, duplicate, document flow, error. |
| **Waiting for Master/Config Fix** | Có root cause nhưng chưa sửa xong | Change/owner/approval rõ ràng. |
| **Ready for Authorized Release** | Đã sửa và test, FI chưa tồn tại | Pre-release checklist + approval. |
| **Validating** | Đã release, cần đối chiếu | FI/SD/AR/GL/tax/currency đúng; không duplicate. |
| **Resolved – Expected Behavior** | Pro forma hoặc luồng không phải local FI | Giải thích kèm bằng chứng và người dùng xác nhận. |
| **Resolved – FI Posted** | Tạo journal thành công và hậu kiểm PASS | Document ID/approval/export/closing note đầy đủ. |
| **Blocked / Escalated** | Chưa giải quyết root cause hoặc rủi ro pháp lý | Owner và next action; không tự rerun. |

## 10. Ca thực hành A — F2 bị lỗi revenue account, người dùng muốn rerun

### 10.1. Dữ liệu đầu vào

Công ty `C100` sử dụng billing type **`F2`** để xuất hóa đơn bán hàng chuẩn (giả định trên tenant học). Ngày **15/12/2026** đã tạo billing document **`90000741`** từ delivery **`80000121`**, sales order **`40000121`**. Currency/local currency đều **VND**, kỳ 12/2026 đang mở, thuế đầu ra **10% giả định**, không có discount hoặc phí:

| Dữ liệu | Giá trị |
|---|---|
| Bán ra | **12 EA** thành phẩm `FG-500` |
| Đơn giá net | **2.500.000 VND/EA** |
| Net | **30.000.000 VND** |
| Thuế đầu ra giả định | **3.000.000 VND** |
| Gross | **33.000.000 VND** |
| Payer / AR reconciliation G/L | `CUST-720` / `131100` |
| Revenue G/L kỳ vọng | `511100` |
| Output VAT G/L kỳ vọng | `333100` |
| Profit center / segment | `PC-SALES` / `SEG-01` |
| Billing posting status | `B` trong màn hình áp dụng: không tạo journal do account determination |
| FI accounting document link | **Chưa có** tại 09:45, đã kiểm nguồn và đích liên quan |
| Output/eDocument | PDF đã gửi; eDocument legal status phải kiểm riêng |

Nguyên nhân giả lập: **SD account determination không tìm thấy revenue G/L** vì combination của customer account assignment group + material account assignment group + chart/account key chưa được duy trì đúng tại **`VKOA`**. Đơn vị kế toán vẫn có BP và tax accounts hợp lệ.

**Thông tin bổ sung:** delivery đã **PGI** và đã có **FI material document/COGS** từ bước xuất hàng, trị giá **12 × 1.400.000 = 16.800.000 VND**. Đây là **chứng từ riêng** của PGI, không phải FI journal mà billing phải tạo.

### 10.2. Phân tích trước khi xử lý

**Người học cần:**

1. Xác nhận hóa đơn `90000741` có FI relevance và chưa canceled.
2. Mở VF03 tìm accounting status, document flow; chứng minh chưa có journal chứ không chỉ chưa tìm trong `FBL5N`.
3. Đối chiếu Sales Pricing → account assignment groups, account key → **`VKOA`**; xác định rule/mapping thiếu, không sửa `OBYC` hay tạo FI thủ công.
4. Phân tích tác động của việc PDF đã gửi; không tái tạo hóa đơn số khác.
5. Nêu cách sửa, approval, kiểm duplicate lần cuối và release đúng document.
6. Tính bút toán FI kỳ vọng sau release và các bằng chứng kết thúc.

### 10.3. Đáp án số học và bút toán

```text
Sales net         = 12 × 2.500.000 = 30.000.000 VND
Output tax        = 30.000.000 × 10% = 3.000.000 VND
Gross receivable  = 30.000.000 + 3.000.000 = 33.000.000 VND
COGS from PGI     = 12 × 1.400.000 = 16.800.000 VND
```

**FI journal của billing sau khi release đúng (số FI giả định `1900074101`/2026):**

| Line | G/L | Debit (VND) | Credit (VND) | Dữ liệu kiểm chứng |
|---|---|---:|---:|---|
| Customer AR | `131100` | **33.000.000** | | Payer `CUST-720`, đúng company code. |
| Sales revenue | `511100` | | **30.000.000** | Tài khoản revenue qua `VKOA`, `PC-SALES`. |
| Output VAT | `333100` | | **3.000.000** | Tax code/output account phù hợp. |
| **Tổng** | | **33.000.000** | **33.000.000** | FI document cân Nợ/Có. |

**FI journal PGI đã có từ trước, không được tạo lại:**

| Line PGI | G/L minh họa | Debit (VND) | Credit (VND) |
|---|---|---:|---:|
| COGS | `632100` | **16.800.000** | |
| Finished Goods Inventory | `155100` | | **16.800.000** |

**Nhận xét:** nếu L1 tạo một billing `90000742` bằng VF01, hai invoice có thể cùng tham chiếu đơn hàng/delivery hoặc gây lỗi copy control/duplicate, dẫn đến rủi ro **doanh thu, thuế, công nợ và tài liệu pháp lý trùng**. Tại ca này cần **sửa mapping qua change control và release `90000741`**; không “chạy lại” nghiệp vụ tạo billing.

### 10.4. Bảng bằng chứng trước–sau

| Trường | Trước release | Sau khắc phục và release (kỳ vọng) |
|---|---|---|
| Billing `90000741` | Tồn tại, chưa cancel | Giữ **cùng số billing** |
| Accounting status | Không tạo journal | Journal created/posted |
| FI document link | Chưa có | `1900074101` / `C100` / `2026` |
| FI-AR open item | Chưa post từ billing này | **33.000.000 VND**, payer `CUST-720` |
| Revenue | Chưa post | Có **30.000.000 VND** vào `511100` |
| VAT | Chưa post | Có **3.000.000 VND** vào `333100` |
| PC/Segment | Chưa FI | Đúng `PC-SALES`, `SEG-01` theo rule |
| PGI journal | Đã có **16.800.000 VND** | **Không** ghi thêm PGI |
| Output/eDocument | PDF đã gửi | Không tự phát hành thêm |
| Ticket | Investigating/Ready | Resolved chỉ sau readback FI |

## 11. Ca thực hành B — Completed nhưng không cần FI

**Ca B độc lập với ca A.** Billing document **`90000751`** được người dùng gọi là “hóa đơn xuất hàng”, trong thực tế là **pro forma invoice** để phục vụ chứng từ xuất khẩu; loại billing `F8` (giả định tenant dùng delivered type này). Tại app, trạng thái tổng quát **Completed**, tài liệu PDF có thể đã được phát hành, **không có FI accounting document**.

Người học cần:

1. Tra loại billing, category, mục đích và tài liệu liên quan.
2. Xác minh theo thiết kế **pro forma không chuyển số liệu sang FI**.
3. Nêu vì sao không dùng VFX3 hoặc VF02 để ép post FI.
4. Hướng dẫn người dùng nếu thực tế cần hóa đơn thương mại có FI thì thực hiện **luồng billing FI-relevant riêng, đúng approval và quy định phát hành**, không biến pro forma thành invoice thực bằng thao tác mù.

**Kết luận đúng:** không có FI từ **pro forma** là **expected behavior**. Ticket có thể **Resolved – Expected Behavior**, không được lập chứng từ FI thủ công cho pro forma để “đủ” theo yêu cầu.

## 12. Ca thực hành C — FI đã có nhưng người dùng không tìm thấy

**Ca C độc lập.** Billing `90000761` có status accounting **journal created**, số FI **`1900076101`**, company code **`C200`**, fiscal year **`2026`**. Người dùng ở FI đang tìm trong **company code C100** hoặc dùng báo cáo lọc **period 11/2026** trong khi FI posting date là **02/12/2026**.

Cách xử lý:

1. Truy **Document Flow** từ billing, ghi FI document number + **company code + fiscal year**.
2. Mở đúng FI journal và xác minh source reference billing `90000761`.
3. So **billing date** và **FI posting date**, ledger, payer, output/reversal status.
4. Kiểm **Manage Customer Line Items** theo đúng company code và posting period; không chỉ xem màn hình không có dữ liệu của C100.
5. Nếu người dùng thiếu quyền, chuyển owner cấp quyền phù hợp; không nhờ L1 chạy lại billing.

**Kết luận:** billing đã hạch toán thành công; ticket cần **hướng dẫn truy đúng journal/điều chỉnh selection**, không có thao tác release hay FI posting mới. Đừng báo thiếu FI khi nguồn đã có accounting link.

## 13. Ca thực hành D — kỳ kế toán đã khóa

**Ca D độc lập.** Một invoice bán hàng FI-relevant có billing date **30/11/2026**. Ngày 03/12/2026 người dùng phát hiện FI chưa post; thông báo chuyển kế toán cho biết **period 11/2026 closed**. Khách hàng đã nhận invoice và tài liệu điện tử có thể đã được cấp số.

**Phương án đúng phải có phê duyệt:**

- FI Close xác định có được mở lại kỳ 11 theo quy trình hay **cho phép FI posting date tháng 12** với ghi chú điều chỉnh cut-off/revenue recognition.
- Tax/Legal xem hệ quả với **ngày hóa đơn, ngày ghi nhận thuế và kỳ kê khai**; không tự thay ngày billing hoặc post date chỉ để vượt lỗi.
- Nếu cấu hình cho phép đổi FI posting date trước khi release, thao tác này phải được phê duyệt. Nếu không, cần đường xử lý chính thức của doanh nghiệp; không bypass OB52.
- Kiểm lần cuối chưa có FI; release đúng billing và đối chiếu **kỳ thực post**, GL, tax, AR và báo cáo đóng sổ; lập reconciling item cho kỳ cũ nếu được yêu cầu.

**Không có một đáp án “luôn post tháng 12” hoặc “luôn mở tháng 11” cho mọi hệ thống.** Điểm cần đạt là nhận diện nguyên nhân/kỳ đóng, nêu phương án phê duyệt phù hợp và không phát sinh giao dịch trùng.

## 14. Các nhánh đặc biệt và anti-pattern

### 14.1. Hóa đơn đã hủy hoặc credit memo đã được tạo

Nếu billing gốc đã có **cancellation document** hoặc credit memo điều chỉnh, phải xem **toàn bộ document flow**, ngày và bút toán liên quan. Với tài liệu đã post FI, cancellation có thể tạo bút toán đảo; nếu tài liệu chưa từng post FI, một số luồng standard để cả bản gốc và cancellation ở status canceled mà **không tạo journal**. Không release invoice đã hủy để tạo AR không còn hợp lệ.

### 14.2. FI-CA, invoice list và IDoc

Không phải mọi billing document đều tạo **một FI-AR journal tại cùng client**. Nếu cấu hình chuyển tới **Contract Accounts Receivable and Payable (FI-CA)**, hoặc invoice list/IDoc, cần:

- Xác nhận interface destination, message ID, posting logic, status thành công/thất bại.
- Tra tài liệu tại **hệ đích** và đối chiếu **billing source reference**, company code/contract account/partner.
- Chỉ reprocess thông điệp khi kết luận **chưa post ở target** hoặc xử lý idempotent được chứng minh.
- Không tạo một FI-AR journal thủ công song song với FI-CA hoặc invoice list để trùng doanh thu/AR.

### 14.3. Lỗi queue/job và các retry đã chạy trước đó

Khi một job tự động đang chọn billing chưa post, hành động release thủ công **có thể cạnh tranh** với job. Trước khi reprocess:

1. Kiểm job **Schedule Billing Release**, phạm vi billing ID, thời gian kế tiếp, log đã hoàn thành.
2. Kiểm target FI documents và trạng thái accounting **sau mỗi lần retry**, không chỉ status job “finished”.
3. Nếu job đã thử và lỗi chưa sửa, rerun thường chỉ tái hiện lỗi; không cần chạy nhiều lần để tạo thêm log vô ích.
4. Nếu update task/process bị lỗi nhưng kết quả cuối chưa rõ, phân quyền Basis/Integration xác định có **posted partially/commit** hay chưa; không tự xóa update records.
5. Nếu có batch selection rộng, ưu tiên **một billing ID** để kiểm soát; khi xác nhận cách sửa ổn định mới cho batch theo approval.

### 14.4. Một số cách xử lý sai

| Cách làm sai | Rủi ro | Thay thế |
|---|---|---|
| Tạo billing mới bằng `VF01` khi billing gốc còn hiệu lực | Duplicate invoice, thuế, AR, revenue, conflict output/eDocument | Release đúng billing cũ sau khi kiểm tra. |
| Chạy hàng loạt `VFX3` không chọn chính xác document | Post nhiều hóa đơn còn vướng policy hoặc không được duyệt | Chọn đúng ID và reason; approval rõ. |
| Dùng `FB01` ghi Nợ AR/Có revenue/thuế thủ công | Không có SD–FI link, rủi ro double posting và tax data sai | Chuyển qua interface chuẩn hoặc xử lý correction chính thức. |
| Mở lại kỳ `OB52` tùy tiện | Sai cut-off, kiểm soát nội bộ và legal reporting | Quy trình FI Close/approval về period. |
| Sửa `VKOA`, `OB40`, BP trên production không change | Ảnh hưởng các billing khác/chứng từ tương lai | Phân tích key, test và transport theo quy trình. |
| Hủy bằng `VF11` chỉ để làm “billing sạch” | Có thể hủy doanh thu/đơn hàng, tác động số pháp lý | Chỉ hủy khi có căn cứ nghiệp vụ/tax và approval. |
| Retry không kiểm FI reference | Dễ bỏ qua journal đã có, duplicate ở custom interface | Đối chiếu source–target và trạng thái mỗi lần. |
| Chỉ xem PGI accounting và kết luận billing FI đã có | Nhầm giá vốn với AR/revenue/tax | Phân biệt delivery 601/COGS với billing accounting. |
| “Completed” = chắc chắn đã post | Sai với pro forma/invoice list/IDoc | Kiểm billing type và accounting transfer status. |

## 15. Bài thực hành xử lý ticket hoàn chỉnh

### 15.1. Đề bài

Nhận ticket:

> “Hóa đơn `90000741` đã Complete, PDF đã gửi khách. Kế toán chưa thấy chứng từ FI. Hôm nay cần close. Hãy chạy lại invoice hoặc đẩy thủ công vào FI.”

Người học có các dữ kiện **Ca A**, thêm log báo **Revenue account not determined** trong accounting interface và xác nhận không có FI document gắn nguồn billing này. Hãy chuẩn bị:

1. **Phản hồi ngay** cho người dùng để không tạo billing mới/hủy invoice trong thời gian điều tra.
2. **Checklist trước xử lý**, có chứng minh FI relevance, accounting status, output status và kiểm duplicate.
3. **Phân công** SD/FI/Master Data/Tax/Basis và đường escalations.
4. **Quyết định xử lý** sau khi `VKOA` được sửa qua change approval và test trong môi trường thích hợp.
5. **Bảng bút toán expected vs actual** và kế hoạch hậu kiểm.
6. **Closing note** có document IDs, log release, thời gian, người phê duyệt và kết luận.

### 15.2. Đáp án: nhận diện và phê duyệt

- Đây là **billing FI-relevant đã lưu nhưng chưa được post FI**, không phải pro forma hay FI đã tồn tại.
- Nguyên nhân là **revenue account determination**, không phải thiếu số lượng hàng, không phải trục trặc PGI/COGS và không phải lỗi chứng từ FI đã có.
- **Không dùng VF01/VF04 tạo invoice mới**, không dùng VF11 hủy để tái lập, không post FI thủ công.
- **SD** xác minh tài liệu và keys tại VF03/`VKOA`; **FI** xác nhận mapping tài khoản 511100 và kỳ hạch toán; **Master Data/Configuration owner** cập nhật tổ hợp key có approval và test; **Tax** xác nhận output/eDocument không cần phát hành lại.
- Sau khi root cause sửa, **kiểm FI reference lần cuối** và thống nhất không có release job song song.
- Người có quyền dùng **VF02/VFX3/Manage Billing Documents** release **một billing `90000741`**. Lưu log của lần thực hiện; hậu kiểm FI journal, AR và tax.

### 15.3. Đáp án: bảng kiểm

| Assertion | Expected | Cách kiểm actual |
|---|---|---|
| Billing số và trạng thái | Giữ `90000741`, chưa canceled, chuyển FI posted | VF03/Manage Billing Documents và document flow. |
| FI document existence | Có **một** FI document liên kết đúng nguồn | Accounting document link và FI journal reference. |
| Payer/company code | `CUST-720 / C100` | FI-AR line item và header. |
| AR | **Nợ 33.000.000 VND** | Reconciliation G/L `131100` / customer open item. |
| Revenue | **Có 30.000.000 VND** | `511100` + PC `PC-SALES`. |
| Output VAT | **Có 3.000.000 VND** | Tax code, `333100`. |
| Debit/Credit | 33.000.000 = 33.000.000 VND | FI journal, đúng currency/view. |
| FI date/period | 15/12/2026 / 12.2026 (giả định ca A) | FI header, period open. |
| PGI/COGS | **Không phát sinh thêm**, vẫn 16.800.000 VND | Delivery material doc 601 + FI doc PGI trước đó. |
| eDocument/Output | Không tạo hóa đơn/số thuế trùng | Output log/eDocument check. |
| Ticket evidence | Error root cause, approval, change, release log, FI proof | ITSM attachment/close notes. |

**PASS** khi bút toán và tất cả kiểm soát trọng yếu đều đúng, không chỉ vì hệ thống hiện “journal entry saved”.

## 16. Mẫu phản hồi người dùng

### 16.1. Phản hồi ban đầu trước khi có kết luận

> Đã tiếp nhận yêu cầu liên quan billing `90000741`. Hiện chưa có đủ bằng chứng để kết luận cần tạo lại hóa đơn. Chúng tôi sẽ xác minh loại billing, trạng thái chuyển kế toán và chứng từ FI liên quan. Trong lúc điều tra, vui lòng không tạo/hủy hoặc gửi lại hóa đơn để tránh trùng chứng từ. Khi xác định nguyên nhân, nhóm SD và FI sẽ xử lý theo quy trình đã phê duyệt.

### 16.2. Phản hồi sau khi xác nhận root cause

> Đã xác định billing `90000741` được tạo thành công nhưng việc chuyển sang FI bị chặn tại bước xác định tài khoản doanh thu. Nhóm SD/FI sẽ sửa cấu hình liên quan qua change được phê duyệt; sau đó kiểm tra không có FI document tồn tại trước khi release chính billing gốc. Chúng tôi không tạo hóa đơn mới. Kết quả sẽ được xác nhận bằng số FI document, khoản phải thu, doanh thu và thuế tương ứng.

### 16.3. Mẫu kết luận ticket đã giải quyết

> Billing `90000741` đã được release thành công sang FI sau khi hoàn tất xử lý account determination và phê duyệt. Accounting document: `1900074101` / company code `C100` / fiscal year `2026` (số liệu ví dụ). Đối chiếu: AR Nợ 33 triệu; revenue Có 30 triệu; VAT Có 3 triệu VND; PGI/COGS giữ nguyên và không có billing/FI trùng. Đã kiểm posting period, profit center/segment, output/eDocument và lưu log xử lý trong ticket. Người dùng có thể tra FI journal theo document reference đã cung cấp.

**Lưu ý:** ba đoạn trên là **mẫu điền**. Không gửi mẫu “đã release thành công” khi chưa thực hiện và đọc lại chứng từ thật.

## 17. Checklist đóng ticket và bằng chứng kiểm toán

| Kiểm soát | Yêu cầu PASS | Bằng chứng |
|---|---|---|
| Business scope | Đúng system/client, billing ID/type, sales org, company code, payer | Ticket + VF03/app. |
| Accounting relevance | Đã xác minh có cần FI trong đúng luồng | Billing type/customizing, integration design. |
| Status | SD billing status, accounting transfer status, cancellation status nhất quán | Header + document flow. |
| No duplicate | Đã kiểm FI source reference và target, job/retry song song | FI lookup và job logs. |
| Root cause | Có lỗi rõ, giải thích được từ chứng từ đến cấu hình/master | Message ID/text, pricing/account analysis. |
| Change approval | Người phê duyệt period/account/tax và hệ quả eDocument | Change record, FI/Tax/SD sign-off. |
| Authorized execution | Release đúng tài liệu, đúng quyền, một lần được kiểm soát | VFX3/VF02/Fiori job/audit log. |
| Accounting document | FI journal thực sự tồn tại, reference tới billing | FI number/company/year và FI line items. |
| FI business content | AR, revenue, tax, debit/credit, currency, period, CO dimensions đúng | Expected vs actual worksheet. |
| Cross-module integrity | PGI/COGS, delivery, customer balance và output không bị trùng | SD document flow, MM FI docs, AR report. |
| Communication | Người yêu cầu nhận số FI hoặc lý do FI không cần tạo | Ticket reply, acceptance. |
| Residual risk | Nếu còn lỗi chưa xử lý, owner và next action rõ | Ticket chưa đóng, escalation có ngày. |

**Không đóng ticket** nếu FI journal đã tạo nhưng tài khoản thuế hoặc công nợ sai; nếu job báo success mà không có FI reference; hoặc nếu còn nghi ngờ duplicate billing/IDoc. Các trường hợp đó phải tiếp tục điều tra hoặc escalated.

### 17.1. Mẫu nhật ký điều tra cho ITSM

```text
Ticket ID:               INC-SD-0041
Environment / Client:    <system> / <client>
Billing document:        <billing number / type>
Company code / Payer:    <CCode> / <BP>
Billing date / FI date:  <dates>
Net / Tax / Gross:       <amount / currency>
SD status:               <status>
Accounting status:       <status code and text>
FI relevance:            <yes/no + evidence>
Cancellation status:     <status/doc reference>
FI source reference:     <result of lookup>
Target system / IDoc:    <if applicable>
Output/eDocument:        <status>
Error message:           <class/number/text>
Root cause:              <confirmed cause>
Change / Approval:       <CR & approver>
Pre-release FI check:    <no existing FI, when, who>
Job/retry coordination:  <owner and selection>
Release method:          <VF02/VFX3/Fiori/job>
Release result:          <success/failure and timestamp>
FI doc / year / CCode:   <IDs>
AR / Revenue / Tax:      <expected vs actual>
Currency / Period / PC:  <validation>
PGI/COGS status:         <already posted / no duplicate>
User acceptance:         <who/date>
Final status:            <Resolved/Blocked/Escalated>
```

## 18. Câu hỏi ôn tập

1. Tại sao **Completed** trong Manage Billing Documents chưa đủ chứng minh một FI-AR journal đã tồn tại?
2. Trong trường hợp billing FI-relevant có accounting transfer status **C**, người dùng nói “không thấy FI”. Bước phù hợp là retry hay tìm FI reference?
3. Khi billing type là **pro forma**, kết quả đúng khi không có FI journal là gì?
4. `VFX3` khác `VF01` ở đâu trong quy trình xử lý ticket này?
5. Hóa đơn đã gửi PDF nhưng thiếu revenue G/L do `VKOA`. Vì sao **không** tạo billing thứ hai hoặc post `FB01` bằng tay?
6. Nếu invoice billing 30 triệu net, thuế đầu ra giả định 10%, FI journal sau release phải có những dòng tài khoản và số tiền nào?
7. Delivery đã PGI có COGS FI nhưng billing vẫn thiếu FI: vì sao đây là **hai dòng chứng từ độc lập**?
8. Nếu period billing đã đóng, ai cần phê duyệt phương án ngày FI posting?
9. Thông điệp IDoc đến FI-CA đã post ở target nhưng SD user không thấy FI local. Nhóm hỗ trợ phải kiểm gì trước khi rerun?
10. Những điều kiện nào chứng minh ticket có thể đóng sau khi release?

**Gợi ý:** (1) còn trường hợp pro forma/invoice list/IDoc; (2) tìm linked FI theo company/year/target và quyền; (3) expected behavior, không force posting; (4) VFX3 release tài liệu hiện có, VF01 tạo tài liệu mới; (5) nguy cơ double invoice/AR/revenue/tax và lệch SD–FI reference; (6) Dr AR 33, Cr revenue 30, Cr VAT 3 triệu VND; (7) PGI cho inventory/COGS, billing cho AR/revenue/tax; (8) FI Close/Tax/Legal/SD theo policy; (9) đối chiếu target doc, IDoc ack và source reference; (10) đúng một journal, status/period/accounts/tax/dimensions khớp, không duplicate, audit và approval đầy đủ.

## 19. Tài liệu SAP tham khảo

Các nguồn sau mô tả các chức năng/chẩn đoán tiêu chuẩn; trong thực tế phải đối chiếu **SAP release, triển khai on-premise/cloud, billing type, localization, FI-AR vs FI-CA và kiến trúc tích hợp**:

- [SAP Help — Manage Billing Documents, các trạng thái To Be Posted, Completed, Canceled](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html).
- [SAP Help — Posting Billing Documents to Financial Accounting (Change/Manage Billing Documents)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).
- [SAP Help — Billing Documents Blocked for Accounting, các nhóm lỗi](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/ab70b6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2602.500).
- [SAP Help — Schedule Billing Release, F1518 và job log](https://help.sap.com/docs/PRODUCT_ID/7b24a64d9d0941bda1afa753263d9e39/f76ac64159514ed698e5f2921c7b19d5.html).
- [SAP Help — Billing Document Header, Accounting Transfer Status](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html).
- [SAP Help — Change Billing Documents: accounting date, release, cancellation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html).
- [SAP Help — Pro Forma Invoice: không chuyển vào Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/1b70b6535fe6b74ce10000000a174cb4.html).
- [SAP Help — Integration with Accounting (SD–FI/CO)](https://help.sap.com/docs/SAP_ERP/a2d139d094f04ad6812f613fa64640d4/9670b6535fe6b74ce10000000a174cb4.html).
- [SAP Help — Integration FI-CA and Sales and Distribution (VFX3, target FI-CA)](https://help.sap.com/docs/SUPPORT_CONTENT/uindustry/3362182621.html).
- [SAP Help — Sales Billing Document Creation to FI-AR Clearing (manual release/VFX3)](https://help.sap.com/docs/signavio-process-insights/discovery-edition-guide/sales-billing-document-creation-to-fi-ar-clearing).
