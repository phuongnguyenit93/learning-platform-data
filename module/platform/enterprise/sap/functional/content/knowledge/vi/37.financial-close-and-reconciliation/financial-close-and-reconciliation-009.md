# Kiểm soát posting period, mở lại kỳ và chứng từ ghi nhận quanh thời điểm chốt

## 1. Mục tiêu và bối cảnh

Trong chương **Đối chiếu và khóa sổ**, một vấn đề phổ biến là doanh nghiệp đã hoàn tất báo cáo tháng nhưng vẫn phát hiện hóa đơn, phiếu nhập/xuất hoặc bút toán cần ghi nhận cho kỳ trước. Nếu chỉ mở lại kỳ để “cho hệ thống ghi được”, chứng từ có thể ảnh hưởng đến báo cáo đã duyệt, tồn kho, giá vốn, công nợ và kết quả phân bổ của nhiều phân hệ.

Đối với **SAP_FUNCTIONAL**, kiểm soát posting period là công việc xác minh đồng thời **nghiệp vụ thực tế**, **ngày hạch toán**, **trạng thái các kỳ kế toán**, **quyền người dùng**, **chứng từ nguồn** và **bút toán FI/CO**. Người học cần phân biệt lỗi kỳ đóng với lỗi chứng từ, xác định đúng phương án sửa và giữ bằng chứng để có thể đối chiếu lại.

Sau bài này, người học có thể:

1. Phân biệt **document date, posting date, entry date/time, fiscal period, tax date** và các ngày nghiệp vụ khác.
2. Xác định các lớp kiểm soát kỳ ở **FI, MM-IM**, cùng kiểm soát liên quan tới **CO, AA, SD, PP** theo phạm vi hệ thống.
3. Mô tả quy trình **đóng kỳ, yêu cầu mở lại có kiểm soát, ghi chứng từ bổ sung, khóa lại và đối chiếu lại**.
4. Phân tích các ca **goods receipt**, **vendor invoice**, **accrual**, **goods issue**, **reversal** và chứng từ đến muộn quanh cut-off.
5. Thiết kế ca kiểm thử về kỳ mở/đóng, phân quyền, kỳ đặc biệt, kỳ tài chính khác kỳ MM, chứng từ ghi lùi kỳ và thay đổi sau chốt.

**Phạm vi áp dụng:** Bài dùng thuật ngữ SAP ERP/SAP S/4HANA FI, MM và các tích hợp liên quan. Các công cụ như OB52, MMPV, MMRV hoặc ứng dụng Fiori có thể khác về tên, quyền và chức năng theo phiên bản/on-premise/cloud. Ví dụ ngày tháng, số tiền, mã tổ chức là **giả lập**; chính sách chốt kỳ, luật thuế, chế độ kế toán và giới hạn ghi ngược kỳ phải theo tài liệu doanh nghiệp và quy định áp dụng.

## 2. Hiểu đúng posting period và cut-off

**Posting period** là khoảng thuộc năm tài chính mà bút toán được phép ghi vào, với điều kiện hệ thống và phân quyền cho phép. **Cut-off** là thời điểm/quy tắc xác định giao dịch nào thuộc kỳ báo cáo nào; cut-off đúng về nghiệp vụ chưa bảo đảm hệ thống đã hạch toán đúng kỳ.

Ví dụ hàng thực nhận ngày **30/12/2026**, nhân viên nhập chứng từ ngày **03/01/2027**:

- **Physical receipt date:** 30/12/2026 – hàng đã đến kho.
- **Document date:** ngày trên chứng từ nguồn, có thể là 30/12/2026.
- **Entry date/time:** 03/01/2027 – ngày/giờ chứng từ được tạo trên SAP.
- **Posting date:** do quy trình được phép lựa chọn; nếu ghi 30/12/2026 thì ảnh hưởng kỳ 12/2026 trong giả định năm tài chính theo lịch, nếu ghi 03/01/2027 thì ảnh hưởng kỳ 01/2027.
- **Fiscal period:** được xác định theo posting date và **fiscal year variant**, không thể suy từ tháng dương lịch trong mọi doanh nghiệp.

### 2.1. Từ ngày đến năm tài chính

| Khái niệm | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| **Document date** | Ngày trên hóa đơn/chứng từ nghiệp vụ | Không mặc nhiên quyết định kỳ FI |
| **Posting date** | Ngày dùng để hạch toán vào sổ | Quyết định kỳ ghi sổ theo fiscal year variant, trừ trường hợp kỳ đặc biệt phải chỉ định phù hợp |
| **Entry date và entry time** | Ngày/giờ người dùng hoặc interface thực sự tạo dữ liệu | Chỉ ra **chứng từ ghi muộn**; không tự đổi posting date |
| **Fiscal year variant** | Cấu trúc năm/kỳ tài chính; có thể lệch năm dương lịch | Năm tài chính, số kỳ thường, kỳ đặc biệt và kỳ được suy ra |
| **Tax date/tax reporting date** | Mốc xác định nghĩa vụ/báo cáo thuế theo địa phương | Có thể khác posting date; không thay tùy tiện |
| **Clearing/payment date** | Ngày thanh toán và xóa công nợ | Không thay posting period của hóa đơn gốc |
| **Physical movement/confirmation time** | Thời điểm nhận/xuất/hoàn thành thực tế | Dùng đối chiếu cut-off với MM, WM/EWM, PP, SD |
| **Reversal posting date** | Ngày của chứng từ đảo | Đảo ở kỳ sau không tự xóa biến động khỏi kỳ trước |

Trong ví dụ năm tài chính từ **01/01 đến 31/12** và kỳ thường là tháng, ngày 30/12/2026 thuộc **period 12/2026**, ngày 03/01/2027 thuộc **period 01/2027**. Nếu doanh nghiệp dùng fiscal year variant lệch năm hoặc 4-4-5, **phải tra kỳ do SAP xác định**, không dùng số tháng dương lịch thay cho fiscal period.

### 2.2. Kiểm soát kỳ không phải chỉ một công tắc

| Tầng kiểm soát | Phạm vi | Vì sao cần xét riêng |
|---|---|---|
| **FI – Financial Accounting** | Kỳ được phép ghi theo posting period variant, account type/range, authorization group và kiểm soát liên quan | Kỳ FI mở cho một loại tài khoản chưa chắc mở cho loại tài khoản khác |
| **MM – Inventory Management** | Kỳ vật tư hiện hành/trước kỳ và quyền ghi vào kỳ trước theo thiết kế | Kỳ FI mở nhưng một goods movement vẫn có thể bị MM chặn |
| **CO – Controlling** | Kiểm soát kỳ cho nghiệp vụ CO và đối tượng chi phí tương ứng | Có thể ảnh hưởng allocation, assessment, activity posting, settlement |
| **AA – Asset Accounting** | Tình trạng kỳ, khấu hao, giao dịch tài sản và kiểm soát năm tài chính | FI mở chưa bảo đảm mọi giao dịch tài sản hoặc khấu hao được xử lý |
| **SD/MM/PP và tích hợp** | Trạng thái billing, goods issue, invoice, production order, message/queue, quyền nghiệp vụ | Chứng từ nguồn có thể đang khóa, lỗi định giá hoặc chưa đủ điều kiện chuyển FI |
| **Period-end processing** | GR/IR clearing, depreciation, WIP/variance, actual costing, FX valuation, accrual | Mở lại kỳ và post bổ sung có thể khiến kết quả chạy cuối kỳ phải đánh giá/chạy lại |

Không kết luận “SAP bị lỗi OB52” nếu người dùng **MIGO** không post được: cần xem cả MM period control, material master, stock và trạng thái tích hợp.

## 3. Kiểm soát kỳ FI: posting period variant và phân quyền

### 3.1. Các thành phần cần xác định

Trong nhiều hệ thống SAP GUI on-premise, **OB52** dùng để duy trì khoảng kỳ mở trong FI; ứng dụng Fiori quản lý posting period có thể thay thế tùy phiên bản.

| Thành phần | Ý nghĩa kiểm tra |
|---|---|
| **Company code** | Đơn vị pháp nhân có fiscal year variant và posting period variant đã gán |
| **Posting period variant** | Tập quy tắc kỳ mở dùng cho company code, có thể được chia sẻ giữa các company code theo thiết kế |
| **Account type** | Phân biệt các nhóm như asset, customer, vendor, material, G/L hoặc dấu cộng cho phạm vi tổng quát trong cấu hình cụ thể |
| **Account from/to** | Khoảng tài khoản được áp dụng; kỳ mở cho một account range có thể khác khoảng khác |
| **Period/year interval** | Kỳ/năm từ–đến được phép; một số thiết kế cho nhiều khoảng mở theo đối tượng |
| **Authorization group** | Hạn chế người dùng được ghi vào một khoảng kỳ đặc biệt, phục vụ chốt kỳ có kiểm soát |
| **Special periods** | Kỳ điều chỉnh cuối năm, cần kỳ được mở và chứng từ được ghi theo đúng cơ chế |

**Không suy từ màn hình OB52 rằng mọi người đều ghi được.** Người dùng còn phải có quyền nghiệp vụ, được phép dùng account type/account range và không bị ngăn bởi validation, workflow hoặc phân hệ nguồn.

### 3.2. Mẫu thiết kế đóng dần kỳ

Ví dụ minh họa cho company code **C100**, dùng năm tài chính theo lịch:

| Giai đoạn | Kỳ FI được phép | Quyền mong muốn | Ý nghĩa |
|---|---|---|---|
| Trong tháng 12/2026 | 12/2026; có thể mở 01/2027 chuẩn bị năm mới | Nhân sự được phân quyền | Hạch toán các nghiệp vụ thường |
| Khi chuẩn bị chốt 12/2026 | 12/2026 hạn chế đối tượng/người dùng, 01/2027 cho nghiệp vụ thường | Nhóm Finance Close cho các khoản điều chỉnh | Ngăn nhập bổ sung không kiểm soát |
| Sau khi phê duyệt chốt | 12/2026 đóng theo chính sách; 01/2027 mở | Chỉ kỳ mới cho nghiệp vụ thường | Bảo vệ báo cáo đã chốt |
| Có điều chỉnh muộn hợp lệ | Mở lại phạm vi đủ hẹp cho kỳ 12/2026 | Người phê duyệt và người post được phân quyền, có thời hạn | Truy vết thay đổi và khóa lại ngay sau xử lý |

Đây là **ma trận mục tiêu kiểm soát**, không chỉ dẫn nhập sẵn các khoảng vào OB52. Cần xác định tại hệ thống thực tế **từng account type, account interval, authorization group và các company code chia sẻ variant**. Một thay đổi lên variant dùng chung có thể ảnh hưởng **nhiều pháp nhân**.

### 3.3. Kỳ đặc biệt 13–16

Một số mô hình FI dùng **các kỳ đặc biệt cuối năm** (ví dụ 13–16 trong cấu hình có 12 kỳ thường và 4 kỳ đặc biệt) để tách bút toán điều chỉnh kiểm toán khỏi kỳ hoạt động thông thường. Điểm cần nhớ:

- **Posting date vẫn thuộc ngày trong kỳ thường cuối của năm tài chính**, ví dụ 31/12/2026; **special period phải được chỉ định** theo cơ chế nhập/chuyển dữ liệu phù hợp.
- Phải mở đúng **special period, năm tài chính, account type/range và quyền**; không phải cứ nhập ngày 31/12 là hệ thống tự đưa vào period 13.
- Không dùng special period FI như cách “mở lại MM kỳ 12” cho goods movement hoặc tự kỳ vọng hệ thống IM quản lý special period tương tự.
- Kiểm tra ảnh hưởng lên **báo cáo năm, phân loại điều chỉnh, kiểm toán, carryforward** và báo cáo so sánh kỳ thường/kỳ đặc biệt.

Nếu doanh nghiệp không dùng special periods hoặc dùng fiscal year variant khác, phải theo chính sách cấu hình thực tế.

## 4. Kiểm soát kỳ MM và khác biệt với FI

### 4.1. Kỳ của material management

Trong SAP GUI truyền thống, **MMPV** thường được dùng để **chuyển kỳ MM sang kỳ tiếp theo**, còn **MMRV** dùng để kiểm tra trạng thái kỳ và thiết lập kiểm soát cho phép hạch toán vào kỳ trước trong những phạm vi được hỗ trợ. Đây là hai chức năng có tính chất khác với OB52.

Tại một thời điểm, MM có thể kiểm soát **kỳ hiện hành và kỳ trước** theo thiết kế sản phẩm. Không giả định có thể “mở lại tùy ý nhiều kỳ MM” bằng thao tác giống FI. Việc chuyển kỳ MM có thể tác động rộng đến nghiệp vụ tồn kho và vật tư; cần kiểm tra lịch vận hành, các khóa kiểm soát và tác động Material Ledger/actual costing nếu dùng.

| Trạng thái minh họa | Kết quả cần kiểm chứng |
|---|---|
| FI 12/2026 mở, MM hiện hành 01/2027 nhưng **không cho post kỳ trước** | Goods receipt posting date 30/12/2026 có thể bị **MM chặn**, dù FI cho phép |
| FI 12/2026 đóng, MM cho phép post kỳ trước | Goods movement liên quan giá trị có thể bị **FI chặn** hoặc không đủ điều kiện hạch toán; không coi MM mở là đủ |
| Cả FI và MM cho phép theo đúng phạm vi | Có thể qua kiểm tra kỳ, nhưng vẫn phải thỏa stock, material, account determination, authorizations, status |
| FI special period 13 mở, MM kỳ 12 đóng | Không đồng nghĩa có thể ghi goods movement vào special period; cần xác minh loại giao dịch |
| Chứng từ đã hạch toán kỳ 12, người dùng đảo ngày 05/01 kỳ 01 | Tác động có thể thuộc **kỳ 01**, không tự xóa số liệu đã công bố của kỳ 12 |

**Rủi ro đặc biệt:** không chạy lại MMPV hoặc thao tác can thiệp kỹ thuật để “quay lui kỳ” chỉ nhằm ghi một chứng từ cũ. Mọi giải pháp ghi lùi cần được phê duyệt theo quy trình của Finance/MM và kiểm tra hệ thống hỗ trợ.

### 4.2. Khi phát sinh lỗi trong MIGO hoặc MIRO

Phân loại trước khi sửa:

1. **Lỗi kỳ:** posting date thuộc kỳ bị đóng ở FI/MM; lấy chính xác thông báo và phân hệ đang chặn.
2. **Lỗi dữ liệu chủ:** material/plant, valuation class, tài khoản, giá, UoM không phù hợp; mở kỳ không giải quyết.
3. **Lỗi chứng từ nguồn:** PO, delivery, invoice, goods receipt hoặc trạng thái quantity chưa đạt.
4. **Lỗi tích hợp:** message/queue, interface, account determination, tax hoặc CO object; có thể xuất hiện sau khi qua kiểm soát kỳ.
5. **Lỗi phân quyền:** người dùng không được post vào kỳ/tài khoản hoặc thiếu quyền giao dịch.

Đối với **MIRO**, phải xét cả logic invoice verification và FI; đối với **MIGO** có movement định giá, kiểm soát MM và khả năng tạo bút toán FI cần được xem cùng nhau.

## 5. Vòng đời khóa sổ: từ chuẩn bị đến tái kiểm chứng

### 5.1. Luồng có điểm kiểm soát

~~~mermaid
flowchart TD
    A[Chốt lịch close, phạm vi và cut-off] --> B[Kiểm tra chứng từ nguồn chưa hoàn tất]
    B --> C[Đối chiếu subledger, kho, FI và CO]
    C --> D[Ghi accrual, valuation và adjustment được duyệt]
    D --> E[Chạy báo cáo kiểm soát và sign-off]
    E --> F[Giới hạn / khóa posting period]
    F --> G{Có đề nghị ghi bổ sung kỳ cũ?}
    G -->|Không| H[Giữ trạng thái đóng và lưu chứng cứ]
    G -->|Có| I[Phân tích nguyên nhân, tính trọng yếu và chọn xử lý]
    I --> J{Được duyệt mở lại?}
    J -->|Không| K[Xử lý theo chính sách kỳ hiện tại hoặc dồn tích/điều chỉnh]
    J -->|Có| L[Mở đúng phạm vi, thời gian và quyền]
    L --> M[Post chứng từ được duyệt]
    M --> N[Đối chiếu, đánh giá tác động, chạy lại bước cần thiết]
    N --> O[Khóa lại và ghi nhận sign-off bổ sung]
    K --> P[Đối chiếu và ghi nhận lý do ngoại lệ]
~~~

Không coi việc **mở lại** là một hành động nghiệp vụ độc lập với close. Đầu vào của việc mở lại phải là **một chứng từ hoặc nhóm chứng từ cụ thể có lý do và tác động đã được đánh giá**.

### 5.2. Kiểm soát chuẩn bị đóng kỳ

| Nhóm kiểm tra | Ví dụ nội dung |
|---|---|
| **AP/AR** | Hóa đơn/credit memo chưa ghi, giao dịch bị treo, open items, clearing, đối chiếu tài khoản kiểm soát |
| **MM/GR-IR** | GR thiếu hóa đơn, invoice đến trước GR, số lượng và giá trị GR/IR chưa đối chiếu, goods movement pending |
| **Kho và QM** | Goods issue/receipt chưa post, hàng kiểm tra chất lượng, kiểm kê, stock in transit và chênh lệch IM–WM/EWM |
| **PP/CO** | Goods issue cho lệnh, confirmation, WIP/variance, settlement và phân bổ chưa hoàn tất |
| **AA** | Ghi tăng/giảm tài sản, depreciation, reconciliation giữa Asset Accounting và G/L |
| **SD** | PGI, billing, accounting transfer, credit memo, các giao dịch bị chặn |
| **FI** | Bank reconciliation, tax, foreign currency valuation, accrual/deferral, bút toán đảo, trial balance và đối chiếu G/L |
| **Integration** | Interface/queue/job lỗi, IDoc/API chưa xử lý, chứng từ nhập sau giờ cut-off |

Chạy báo cáo với **cùng company code, fiscal year, posting period, ledger, currency và mốc dữ liệu**; các phân hệ có thể chốt theo lịch khác nhau, nên cần ghi lại điểm chốt của từng hệ thống.

## 6. Ngày chốt và chứng từ đến muộn

### 6.1. Phân loại theo thời điểm thực tế

| Tình huống | Đặt câu hỏi | Hướng kiểm chứng |
|---|---|---|
| Hàng nhận **trước** 31/12 nhưng GR vào SAP **sau** 31/12 | Công ty đã kiểm soát hàng từ thời điểm nào? Có chứng từ thực nhận không? | Proof of delivery, warehouse receipt, PO, goods movement, posting date |
| Hóa đơn nhận tháng 1 cho dịch vụ đã hoàn tất tháng 12 | Dịch vụ/chi phí phát sinh vào tháng nào? Có cần accrual không? | Contract, service entry/acceptance, invoice, accrual/reversal |
| Xuất nguyên liệu cho sản xuất tháng 12 nhưng GI ghi tháng 1 | Vật tư đã tiêu hao lúc nào? Có pending backflush/confirmation không? | Production order, confirmation, material document, stock movement |
| Hóa đơn SD xuất tháng 1 cho hàng PGI tháng 12 | Khi nào nghĩa vụ giao hàng/ghi nhận doanh thu, giá vốn phát sinh theo chính sách? | Delivery/PGI, billing, FI, điều kiện revenue recognition |
| Bank statement tháng 1 có giao dịch ngày 31/12 | Ngày giá trị ngân hàng và ngày hạch toán, có giao dịch đang chuyển không? | Bank statement, clearing, bank subledger, reconciliation |
| Chứng từ bị đảo sau ngày khóa | Đảo ảnh hưởng kỳ nào? Có chứng từ thay thế không? | Original document, reversal document/date/reason, financial impact |

**Không dùng document date hoặc ngày giao diện nhận chứng từ làm căn cứ duy nhất.** Phải xác định thời điểm nghĩa vụ kế toán/nghiệp vụ thực tế theo chính sách được phê duyệt và so với posting date.

### 6.2. Quy trình xử lý phát sinh muộn

1. **Xác minh tính có thật và đúng kỳ:** chứng từ nguồn, hàng hóa/dịch vụ thực tế, số lượng, giá, thuế, quyền sở hữu, trạng thái hoàn tất.
2. **Xác định đã hạch toán chưa:** tránh ghi trùng qua manual journal, goods movement, invoice và accrual đã có.
3. **Lượng hóa tác động:** chênh lệch tài sản, nợ phải trả, doanh thu, chi phí, thuế, báo cáo tài chính và closing run.
4. **Xem trạng thái FI/MM và các phân hệ liên quan:** kỳ cũ có mở/cho phép, tài khoản bị giới hạn, tài sản hoặc đối tượng CO có bị khóa không?
5. **Đề xuất cách xử lý đúng bản chất:** post đúng kỳ nếu được phép và duyệt, ghi accrual/adjustment hợp lệ, dùng kỳ hiện tại với giải trình, hoặc phương án khác theo chính sách.
6. **Duyệt và thực hiện:** phân tách người đề xuất, phê duyệt, người thao tác mở kỳ và người post khi khả thi.
7. **Đối chiếu lại:** kiểm tra material/warehouse docs, FI/CO journal, subledger, trial balance, close job và báo cáo đã phát hành.
8. **Khóa lại ngay khi hoàn tất:** lưu thời điểm, phạm vi thay đổi, lịch sử cấu hình và quyết định sign-off bổ sung.

Lưu ý về thuế: tax date và kỳ kê khai thuế có thể chịu quy định riêng. **Mở FI period** không tự hợp thức hóa việc khai thuế lùi kỳ.

## 7. Ví dụ A: goods receipt thực tế trước chốt, nhập SAP sau chốt

### 7.1. Dữ liệu độc lập của ca

Giả định company code **C100**, plant **P100**, năm tài chính theo lịch, đồng tiền **VND**, vật tư **RM-100** định giá **standard price 50.000 VND/EA**; không có thuế, freight, price difference, Material Ledger adjustment hoặc split valuation trong ví dụ. Một PO mua **100 EA**, giá mua khớp giá chuẩn.

| Sự kiện | Ngày | Số lượng/giá trị | Trạng thái |
|---|---|---|---|
| Hàng đến và được xác nhận nhận | **30/12/2026** | 100 EA × 50.000 = **5.000.000 VND** | Có phiếu nhận hàng và bằng chứng kho |
| Nhân viên vào SAP để ghi GR | **03/01/2027** | 100 EA | Entry date 03/01, đề nghị **posting date 30/12** |
| Invoice từ nhà cung cấp được nhập | **04/01/2027** | **5.000.000 VND** | Invoice verification, không có chênh giá |

**Kịch bản A1:** tại thời điểm xử lý 03/01, các kiểm soát cần thiết cho posting date 30/12 vẫn được mở và người dùng có quyền; chứng từ GR đáp ứng mọi điều kiện khác. Giả sử dùng quy trình **valuated goods receipt** cho tồn kho doanh nghiệp. Khi ghi GR vào kỳ 12/2026:

| Bút toán kinh tế minh họa | Nợ | Có | Kỳ |
|---|---:|---:|---|
| Tồn kho nguyên vật liệu | **5.000.000** | 0 | 12/2026 |
| GR/IR clearing | 0 | **5.000.000** | 12/2026 |

**Số lượng IM** tăng **100 EA ở kỳ 12/2026**; **giá trị kho** tăng **5.000.000 VND**. Bút toán GR/IR thể hiện hàng đã nhận nhưng hóa đơn chưa ghi, theo giả định. Khi invoice được ghi vào **04/01/2027** và khớp với GR:

| Bút toán kinh tế minh họa | Nợ | Có | Kỳ |
|---|---:|---:|---|
| GR/IR clearing | **5.000.000** | 0 | 01/2027 |
| Phải trả nhà cung cấp | 0 | **5.000.000** | 01/2027 |

Kết quả: **tồn kho 5.000.000 VND ở cuối tháng 12**, **GR/IR còn số dư Có 5.000.000 VND tại 31/12**, và hóa đơn tháng 1 chuyển khoản treo sang phải trả trong trường hợp giả định này. **Không cộng GR và IR hai lần vào tồn kho**.

### 7.2. Khi kỳ cũ đã bị khóa

**Kịch bản A2, độc lập với A1:** tại ngày 03/01, **FI 12/2026 đã đóng** hoặc **MM kỳ trước không cho phép ghi**. Chứng từ có thể bị từ chối dù hàng thực tế nhận 30/12. Người xử lý cần:

1. Lưu thông báo lỗi và trạng thái mở kỳ của **cả FI lẫn MM** tại thời điểm post.
2. Kiểm tra chứng từ nhận hàng và xem **đã có accrual/điều chỉnh cuối kỳ hoặc GR khác** hay chưa.
3. Đề xuất mở lại đúng phạm vi (nếu chính sách cho phép và hệ thống hỗ trợ) hoặc xử lý kế toán cut-off khác có phê duyệt.
4. Nếu buộc ghi GR vào kỳ 01, đánh giá **ảnh hưởng đến giá trị kho/nợ phải trả báo cáo kỳ 12** và cần điều chỉnh báo cáo theo quy trình; không lùi ngày chứng từ nguồn một cách không có căn cứ.
5. Sau xử lý, đối chiếu **PO history, material document, GR/IR, FI inventory account, stock snapshot**; tránh trùng bút toán tồn kho và accrual.

Trong thực tế, **không có một bút toán accrual chung đúng cho mọi tình huống hàng đã nhận nhưng chưa post GR**: nó phụ thuộc quyền kiểm soát hàng hóa, chính sách ghi nhận và luồng tồn kho/GR-IR. Phải có thiết kế do Finance chấp thuận.

## 8. Ví dụ B: accrual chi phí dịch vụ, hóa đơn đến kỳ sau

### 8.1. Dữ liệu ca độc lập

Company code C100 nhận dịch vụ tư vấn hoàn thành và được nghiệm thu ngày **29/12/2026**, giá trị **12.000.000 VND**, hóa đơn đến **05/01/2027**. Giả định dịch vụ đã phát sinh nghĩa vụ cuối tháng 12, khoản chi phí không vốn hóa, thuế không xét trong bài, không có accrual trước và phương án kế toán được duyệt là **dồn tích cuối kỳ rồi đảo đầu kỳ sau**.

**Ngày 31/12/2026, ghi accrual:**

| Tài khoản minh họa | Nợ (VND) | Có (VND) | Kỳ |
|---|---:|---:|---|
| Chi phí dịch vụ | **12.000.000** | 0 | 12/2026 |
| Phải trả dồn tích | 0 | **12.000.000** | 12/2026 |

**Ngày 01/01/2027, đảo accrual** theo quy trình được phê duyệt:

| Tài khoản minh họa | Nợ (VND) | Có (VND) | Kỳ |
|---|---:|---:|---|
| Phải trả dồn tích | **12.000.000** | 0 | 01/2027 |
| Chi phí dịch vụ | 0 | **12.000.000** | 01/2027 |

**Ngày 05/01/2027, ghi hóa đơn thực:**

| Tài khoản minh họa | Nợ (VND) | Có (VND) | Kỳ |
|---|---:|---:|---|
| Chi phí dịch vụ | **12.000.000** | 0 | 01/2027 |
| Phải trả nhà cung cấp | 0 | **12.000.000** | 01/2027 |

~~~text
Chi phí kỳ 12/2026 = 12.000.000 VND
Chi phí kỳ 01/2027 = -12.000.000 + 12.000.000 = 0 VND
Phải trả nhà cung cấp phát sinh ở 01/2027 = 12.000.000 VND
~~~

Đây là **một cách xử lý accrual/reversal cụ thể**, không phải quy tắc tất cả doanh nghiệp phải dùng. Nếu invoice sau kỳ khác giá dự tính, phải xác định cách điều chỉnh phần chênh; nếu hệ thống đã tự ghi dồn tích từ service entry hay purchase order, **không tạo thêm manual accrual trùng**. Các tài khoản, ngày đảo và chính sách chứng từ phải theo cấu hình thực tế.

### 8.2. Kỳ nào cần mở?

- Accrual ngày 31/12 cần **FI period 12/2026** hợp lệ ở đúng account range và user được phép.
- Chứng từ đảo ngày 01/01 cần **FI period 01/2027** mở; nếu batch job đảo thất bại vì kỳ đóng, có thể còn số dư dồn tích sai ở kỳ sau.
- Hóa đơn ngày 05/01 cần kỳ 01/2027 và các kiểm tra AP/MIRO/tax tương ứng. Nếu nghiệp vụ qua logistics invoice verification, còn phải xác minh quy tắc MM có liên quan.

## 9. Ví dụ C: goods issue sản xuất được phát hiện sau khi khóa

### 9.1. Sự kiện và hệ quả

Trong một ca **độc lập**, nhà máy P100 đã thực sự xuất dùng **20 EA** nguyên liệu RM-100 ngày **30/12/2026** cho production order **PRD-101**, nhưng goods issue chưa được ghi trong SAP cho đến khi kiểm tra ngày **07/01/2027**. Giá chuẩn là **50.000 VND/EA**; giả định nghiệp vụ xuất dùng được định giá theo giá chuẩn, bỏ qua mọi chênh lệch khác.

~~~text
Quantity omitted from period 12/2026 = 20 EA
Potential inventory overstatement    = 20 × 50.000
                                     = 1.000.000 VND
Potential production order cost understatement
                                     = 1.000.000 VND
~~~

Chưa thể sửa bằng cách tự ghi bút toán FI trực tiếp vào tài khoản tồn kho: cần đối chiếu **MM goods issue, reservation, confirmation/backflush, production order** và khả năng sinh FI/CO theo quy trình. Đồng thời phải kiểm tra có chứng từ trễ đang đợi xử lý hay không, tránh post **lần thứ hai**.

Nếu doanh nghiệp phê duyệt post đúng kỳ 12 và hệ thống cho phép, việc xử lý còn cần **FI 12 hợp lệ + MM kỳ trước được cho phép + đối tượng production order đúng + stock và account determination phù hợp**. Nếu không thể mở lại, Finance/PP/MM phải duyệt phương án điều chỉnh hợp lệ và giải thích ảnh hưởng đến kỳ 12/01; ghi GI tháng 1 **không tự sửa** báo cáo tồn kho và chi phí sản xuất của tháng 12.

### 9.2. Kiểm tra sau khi xử lý

| Đối tượng | Bằng chứng cần thấy |
|---|---|
| **Material document** | Material, plant/sloc, movement type, 20 EA, posting date, order reference, reversal nếu có |
| **Stock** | IM stock/stock history, valuation theo ngày/kỳ, warehouse task nếu quản lý bin |
| **Production order** | Reservation, goods issue history, planned vs actual components, actual cost 1.000.000 VND theo giả định |
| **FI/CO** | Bút toán giảm giá trị tồn kho và ghi chi phí đối tượng sản xuất theo cấu hình; fiscal period đúng |
| **Closing jobs** | WIP/variance/settlement/actual costing đã chạy trước đó có cần kiểm tra hoặc chạy lại hợp lệ không |

## 10. Mở lại kỳ đã khóa: quyết định và kiểm soát

### 10.1. Khi nào xem xét mở lại?

Nên xem xét khi đã chứng minh được **một nghiệp vụ thuộc kỳ cũ**, **có ảnh hưởng cần xử lý**, **không có chứng từ trùng** và phương án mở lại được chính sách cho phép. Trước khi duyệt, phải cân nhắc tính trọng yếu, quy định báo cáo, tác động lên hệ thống đã khóa và phương án xử lý không cần mở.

**Không được mặc định mở lại là giải pháp chuẩn**, vì kết quả close, báo cáo tài chính, khai thuế, Material Ledger, depreciation, WIP hoặc settlement có thể đã được chốt/publish.

### 10.2. Ma trận thẩm quyền minh họa

| Vai trò | Trách nhiệm | Bằng chứng |
|---|---|---|
| Người phát hiện (AP, AR, kho, PP…) | Nêu chứng từ, ngày thực tế, lý do đến muộn, số tiền/số lượng | Form ticket và chứng từ nguồn |
| SAP Functional | Phân tích FI/MM period, account ranges, tích hợp, lỗi hệ thống và phương án kỹ thuật | Lý do bị chặn, impact assessment, test evidence |
| Finance Close Owner / Controller | Đánh giá đúng kỳ, materiality, reporting/tax impact và đề xuất xử lý | Phê duyệt kế toán, yêu cầu mở hay không |
| Người có quyền duy trì kỳ | Chỉ thay đổi phạm vi/kỳ đã phê duyệt, ghi lịch sử và thời điểm | Change log, trạng thái trước/sau |
| Người hạch toán | Chỉ post chứng từ được duyệt, dùng ngày/tài khoản đúng | Material/FI document, user và posting date |
| Reviewer độc lập | Kiểm tra sau post, tài khoản, chứng từ đảo, đóng kỳ lại, cập nhật sign-off | Reconciliation và xác nhận close bổ sung |

Trong tổ chức nhỏ, có thể không đủ người cho mọi vai trò; vẫn cần bảo đảm **phê duyệt và dấu vết kiểm soát**, phân tách nhiệm vụ tối đa theo chính sách.

### 10.3. Hồ sơ đề nghị mở kỳ cần có

~~~text
Request ID / Company code / Ledger / Fiscal year / Posting period:
Business process and source document:
Actual business event date:
Document date / Entry date / Proposed posting date:
Material, plant, sloc / customer / vendor / cost object:
FI/MM/CO/AA period status and exact blocking message:
Quantity and amount in transaction/local currencies:
Expected debit-credit and subledger effects:
Double-posting and reversal check:
Financial statement, tax and management report impact:
Closing jobs affected (inventory, ML, AA, WIP, settlement, FX...):
Reason current-period posting or accrual cannot meet the policy:
Approver / time window / account range / permitted users:
Planned post and reversal documents:
Post-validation / re-close evidence / reviewer sign-off:
~~~

### 10.4. Thực hiện thay đổi có kiểm soát

1. **Chụp trạng thái trước:** FI periods theo variant/account type/range và MM current/previous period; lưu thời điểm và company codes liên quan.
2. **Kiểm tra tác động diện rộng:** variant có dùng chung không; có nguy cơ cho người dùng khác post vào kỳ cũ không?
3. **Giới hạn quyền và phạm vi:** chỉ mở khoảng/account/user được duyệt khi công cụ hỗ trợ; dùng thời gian mở ngắn và thông báo người chịu trách nhiệm close.
4. **Hạch toán chứng từ cụ thể:** đối chiếu số tiền, quantity, posting date, tax, FI/CO và các tham chiếu.
5. **Kiểm tra ghi trùng:** xác nhận không có bút toán accrual, GR/IR, giao diện hoặc chứng từ khác đã phản ánh cùng sự kiện.
6. **Rerun/reconcile những bước bị ảnh hưởng:** subledger, trial balance, inventory valuation, costing, reconciliation, report extracts theo yêu cầu.
7. **Khôi phục trạng thái đóng và xác minh:** bằng readback cấu hình/trạng thái, lưu chứng cứ người thay đổi và thời gian.
8. **Ghi nhận cập nhật sign-off:** người duyệt tài chính xác nhận các số mới và ảnh hưởng tới báo cáo đã phát hành.

Không dùng thao tác sửa trực tiếp cơ sở dữ liệu, lách quyền hoặc mở kỳ toàn công ty khi chỉ một chứng từ cần xử lý. Nếu một bước bị lỗi, giữ bằng chứng và truy cách hoàn tất hợp lệ thay vì lặp posting.

## 11. Chứng từ đảo và ghi nhận quanh ranh giới kỳ

### 11.1. Hai cách đảo có kết quả kỳ khác nhau

Giả sử một expense journal **3.000.000 VND** được post ngày **30/12/2026**:

| Cách đảo minh họa | Kỳ chịu ảnh hưởng | Ý nghĩa |
|---|---|---|
| Reversal với posting date **31/12/2026**, khi được phép | Kỳ 12/2026 | Điều chỉnh ngay kết quả tháng 12 |
| Reversal với posting date **05/01/2027** | Kỳ 01/2027 | Tháng 12 vẫn bao gồm bút toán gốc; tháng 1 phản ánh bút toán đảo |

Không suy rằng **đã có reversal document** thì tháng 12 tự trở về như chưa hạch toán. Cần mở cả chứng từ gốc và chứng từ đảo, đọc **posting date, fiscal period, reason code**, số tiền và mối liên kết, đồng thời xem có chứng từ sửa thay thế không.

Một số trường hợp dùng **negative posting**, **reset clearing** hoặc đảo từ nghiệp vụ nguồn (MM/SD/AA) với quy tắc riêng. Không chọn giao dịch đảo chỉ dựa trên kết quả tài khoản mong muốn; phải dùng đúng cách của phân hệ đã sinh chứng từ và quy trình hạch toán.

### 11.2. Tránh hạch toán trùng sự kiện

Những cặp dễ trùng:

- Manual accrual cuối tháng và auto-accrual từ PO/service entry.
- GR quá hạn được backpost và bút toán điều chỉnh tồn kho đã ghi trước đó.
- Goods issue chưa thấy trên một report nhưng đã post qua **backflush/interface**.
- Vendor invoice qua MIRO và một manual AP invoice cho cùng vendor invoice number.
- Chứng từ đảo đã có nhưng người dùng post thêm journal đối ứng.

Kiểm tra **reference, source document, posting date, amount, material/order, vendor/customer, transaction key** trước khi thay đổi kỳ hoặc tạo chứng từ.

## 12. Phương pháp đối chiếu sau khi mở lại hoặc ghi bổ sung

### 12.1. Chuẩn hóa cùng phạm vi

| Trục | Ví dụ câu hỏi cần trả lời |
|---|---|
| **Organizational** | Company code C100, plant P100, sloc, business area/profit center, ledger nào? |
| **Time** | Kỳ 12/2026 hay 01/2027; posting date vs entry timestamp; trước hay sau thay đổi? |
| **Source** | PO/GR/IR, production order, delivery/PGI, FI journal, accrual, asset, bank? |
| **Currencies/valuation** | Transaction currency, local/group currency, valuation area, price control, exchange rate date? |
| **Account/object** | G/L, vendor/customer subledger, cost center, internal/production order, asset number? |
| **Document state** | Open, posted, reversed, cleared, parked, held, failed interface hay pending approval? |
| **Close results** | Trial balance, G/L reconciliation, GR/IR, depreciation, WIP, inventory value, report extract thay đổi thế nào? |

### 12.2. Công thức kiểm tra dòng biến động

~~~text
Closing Balance(period)
  = Opening Balance(period)
  + Posted Debits(period)
  - Posted Credits(period)
  +/- reconciled account-specific adjustments

Inventory Closing Quantity(period)
  = Opening Quantity
  + Posted GR and transfer-in within scope
  - Posted GI and transfer-out within scope
  +/- posted stock adjustments and reversals

Report Delta After Reopen
  = Revised Report Balance - Approved Pre-reopen Balance
~~~

Dấu Nợ/Có phụ thuộc nhóm tài khoản, nên công thức tổng quát mang tính **soát sổ trên số dư Nợ quy ước**; đối với tài khoản có số dư Có tự nhiên, phải diễn giải dấu và hướng tăng giảm cho đúng. Đối chiếu FI với subledger nên dựa vào **số tài khoản, loại posting và số tiền thực**, không lấy “chênh lệch = 0” từ việc cộng cả dòng chứng từ với tổng đã bao gồm chính các dòng đó.

### 12.3. Dấu vết giao dịch

~~~mermaid
flowchart TD
    A[Sự kiện thực tế và chứng từ nguồn] --> B[Ngày ghi sổ và fiscal period]
    B --> C[Kiểm tra FI/MM/CO/AA period + user authorization]
    C --> D[Material / logistics / FI document]
    D --> E[FI postings và subledger]
    D --> F[MM/WM stock, GR-IR, PP/CO hoặc SD tùy nguồn]
    E --> G[Trial balance, reconciliation, financial reports]
    F --> G
    G --> H[So với snapshot/sign-off trước reopen]
    H --> I[Close lại và lưu audit trail]
~~~

**Bằng chứng tối thiểu:** trạng thái kỳ tại thời điểm ghi, user, source document, material/accounting document, document/posting/entry dates, amount + currency, ledger/period, đối chiếu trước/sau và chứng cứ khóa lại. Hình ảnh “OB52 đang mở” chụp sau nghiệp vụ không đủ chứng minh ai đã mở lúc post hoặc phạm vi đã đúng.

## 13. Các lỗi thường gặp và thứ tự chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng khoanh vùng |
|---|---|---|
| FI báo posting period closed | Kỳ/năm/account type/range đóng, variant sai hoặc người dùng không có quyền interval giới hạn | Company code, fiscal variant, posting date, account type, range, authorization group |
| MIGO không post được dù FI mở | MM period current/previous không cho, hoặc dữ liệu/stock/account determination khác | Trạng thái MM, message ID, movement type, material/plant, stock |
| MIRO phát sinh lỗi kỳ | Logic invoice verification, FI period, MM-related checks, document source | PO/GR/IR, document date, posting date, invoice verification, FI |
| Chứng từ kỳ 12 nhưng tạo ngày 03/01 | Entry date khác posting date; có thể là backposting hợp lệ | Source evidence, posting date, quyền/kỳ tại thời điểm post, audit log |
| Chi phí tháng 1 cao bất thường | Accrual tháng 12 thiếu, reversal tháng 1 thiếu hoặc invoice trùng | Accrual, reversal, actual invoice, account/subledger |
| Tồn kho 31/12 khác kiểm kê/costing | Goods movement ghi sai kỳ hoặc MM–WM/EWM khác cut-off | Material docs, physical date, posting date, stock, costing |
| GR/IR cuối năm không như dự kiến | GR chưa post, IR không khớp GR, reverse, document date/posting date lệch | PO history, GR/IR account, material/invoice docs |
| FI period 13 mở nhưng goods issue vẫn bị chặn | Special FI period không thay MM current/previous period | Account postings vs material period, nature of transaction |
| Reversal tháng 1 nhưng báo cáo tháng 12 không đổi | Chứng từ đảo ảnh hưởng kỳ 1, không kỳ 12 | Posting date của original/reversal, fiscal periods |
| Đã mở lại nhưng job close không khớp | WIP, settlement, depreciation, ML, FX valuation hoặc report chưa cập nhật | Close job logs, revised trial balance, relevant subledgers |
| Company code khác bị ghi lùi kỳ bất ngờ | Posting period variant được dùng chung hoặc thay đổi quyền quá rộng | Assignment variant, account intervals, configuration change log |
| Một chứng từ ghi được, chứng từ tương tự bị chặn | Khác account type, origin, authorization group hoặc phân hệ nguồn | So sánh đầy đủ document types, account objects, user, period checks |

**Thứ tự chẩn đoán:** **nghiệp vụ thực tế → source reference → document/posting/entry date → fiscal variant → FI/MM/CO/AA period → account type/range và quyền → chứng từ FI/MM → closing jobs và báo cáo**. Thứ tự này tránh sửa cấu hình trước khi biết sai lệch nằm ở ngày, quyền hay trạng thái nghiệp vụ.

## 14. Bộ ca kiểm thử chức năng

Các ca dưới đây giả định C100 có năm tài chính theo lịch; kỳ **12/2026** và **01/2027** như phần trước. Kết quả cần kiểm tra trong môi trường thử nghiệm và dựa theo trạng thái kỳ được thiết lập cho từng ca, **không coi là kết quả chuẩn cho mọi hệ thống**.

| Test ID | Điều kiện thử | Kết quả mong đợi |
|---|---|---|
| **TC01** | Post FI G/L ngày 31/12 khi đúng interval kỳ 12 mở và user có quyền | Qua kiểm soát kỳ FI; bút toán ghi đúng 12/2026 nếu các kiểm tra khác đạt |
| **TC02** | Post FI G/L ngày 31/12 sau khi kỳ 12 đóng | Hệ thống từ chối hoặc giới hạn theo cấu hình; lưu thông báo lỗi |
| **TC03** | Kỳ 12 mở cho G/L nhưng đóng cho vendor/account range liên quan | Chứng từ có AP line phải qua kiểm tra theo đúng account type/range; không suy G/L mở là đủ |
| **TC04** | Nhóm Finance Close được ủy quyền interval hạn chế, người dùng thường không có quyền | Chỉ người dùng/role hợp lệ được hạch toán theo thiết kế |
| **TC05** | Posting date 31/12, document date 03/01 | Fiscal period theo **posting date** trong ca thường; entry/document date vẫn được truy vết |
| **TC06** | Company code dùng fiscal year variant không trùng tháng dương lịch | Kỳ/năm được xác định từ cấu hình, không suy theo số tháng |
| **TC07** | MIGO posting 30/12 khi FI cho nhưng MM không cho kỳ trước | Bị kiểm soát MM chặn (nếu movement phụ thuộc MM period) |
| **TC08** | MIGO posting 30/12 khi MM cho kỳ trước nhưng FI 12 đóng | Kiểm tra FI blocking với bút toán có giá trị; không mặc định MM mở là đủ |
| **TC09** | Mở FI special period 13, nhập journal điều chỉnh năm với posting date cuối năm | Có thể ghi đúng special period nếu được cấu hình/cho quyền; không tự động thành period 13 |
| **TC10** | Thử goods movement theo logic special period FI | Kiểm tra hạn chế MM riêng; không dùng special period để vượt period control MM |
| **TC11** | Hàng 100 EA nhận 30/12, nhập SAP 03/01 với posting date 30/12 hợp lệ | GR 5m VND đúng 12/2026; có material doc, FI inventory/GRIR phù hợp |
| **TC12** | Hàng như TC11 nhưng FI/MM kỳ cũ bị đóng | Thu thập lỗi, ticket xử lý cut-off; không post trùng hoặc tự backdate |
| **TC13** | Service 12m phát sinh tháng 12, invoice tháng 1, accrual và reversal đúng thiết kế | Expense 12m ở 12/2026; tháng 1 net expense 0 trong mô hình minh họa |
| **TC14** | Reversal accrual tháng 1 bị chặn do period 01 đóng | Phát hiện outstanding accrual và điều kiện mở kỳ/chạy job phù hợp |
| **TC15** | GI sản xuất 20 EA thực tế 30/12 nhưng nhập muộn 07/01 | Phân tích ảnh hưởng 1m VND lên inventory/production cost và điều kiện FI/MM |
| **TC16** | Original expense 3m kỳ 12, reversal ngày 05/01 kỳ 01 | Tháng 12 vẫn chứa original; reversal thuộc tháng 1 |
| **TC17** | Manual accrual và interface accrual cùng một sự kiện | Phát hiện trùng source, tránh double posting |
| **TC18** | Intercompany: một company code có kỳ mở, phía kia đóng | Giao dịch liên công ty phải thỏa kiểm soát hai bên/thiết kế liên quan; không mở rộng scope tự ý |
| **TC19** | Period variant dùng chung bởi hai company code | Thay đổi interval ở một variant có thể ảnh hưởng cả hai; kiểm tra impact/authorization |
| **TC20** | Có late posting sau khi đã chạy ML/WIP/settlement/depreciation | Đánh giá và xử lý lại các bước closing bị ảnh hưởng, đối chiếu số liệu trước/sau |
| **TC21** | Source document đã posted nhưng queue báo lại sự kiện sau khi mở kỳ | Kiểm tra idempotency/source reference, không post trùng |
| **TC22** | Đóng kỳ lại ngay sau approved adjustment | Readback FI/MM period status, xác minh user thường không post được và số báo cáo đã được duyệt lại |

### 14.1. Mẫu ghi chứng cứ

~~~text
Test ID / Environment / SAP version:
Company code / Fiscal year variant / Ledger:
Business process / Document type / Account type and ranges:
Source document and actual business date:
Document date / Entry date-time / Posting date:
Expected fiscal year-period / Actual fiscal year-period:
FI posting period variant / authorization group:
MM current/previous period (if material movement):
CO/AA/other controls if applicable:
Expected amount, currency, quantity and account/cost object:
Actual material/accounting document numbers:
System message, posting user, change/approval record:
Original, reversal and accrual references (if any):
Subledger, trial balance, inventory/GRIR, closing report before-after:
Re-close evidence / Reviewer / PASS-FAIL:
~~~

Không chấp nhận test case đạt chỉ vì **cửa sổ posting period đã hiển thị mở**. Cần chứng minh chứng từ thực tế ghi đúng **fiscal period, account, amount, nguồn và quyền**, đồng thời kỳ được khóa lại sau xử lý.

## 15. Bài thực hành tự giải và đáp án đối chiếu

Các bài dưới đây **độc lập**, sử dụng năm tài chính theo lịch, đồng tiền VND và các giả định nêu rõ tại từng đề. Không cộng dồn bút toán từ các ca vào cùng một trial balance.

### Đề bài A – GR đến muộn

Ngày 30/12/2026, kho nhận **80 EA** vật tư RM-X với standard price **75.000 VND/EA**, giá PO bằng giá chuẩn, goods receipt ghi theo cơ chế valuated GR. Ngày 04/01/2027 nhân viên mới nhập vào SAP; Finance xác nhận chứng từ thuộc kỳ 12. Giả sử FI và MM đều cho phép ghi lùi kỳ đúng cách, bỏ qua thuế/price difference và không có chứng từ trùng.

**Yêu cầu:** tính giá trị GR, nêu kỳ cần ghi, tài khoản kinh tế ở hai phía của bút toán GR; cho biết ngày entry 04/01 có tự chuyển giá trị sang kỳ 01 hay không.

### Đề bài B – Accrual và đảo

Dịch vụ hoàn thành tháng 12 có giá trị **6.500.000 VND**; hóa đơn đến ngày 08/01/2027. Doanh nghiệp được duyệt accrual vào 31/12, đảo vào 01/01, invoice vào 08/01, bỏ qua thuế và chênh lệch giá.

**Yêu cầu:** nêu ba bộ bút toán và chi phí ròng của mỗi kỳ.

### Đề bài C – Đảo chứng từ ở kỳ sau

Một expense journal **2.000.000 VND** đã được ghi vào kỳ 12/2026; ngày 09/01/2027 chứng từ được reversal có posting date 09/01. Không có bút toán điều chỉnh nào khác.

**Yêu cầu:** chỉ rõ số tiền của journal gốc thuộc kỳ nào, reversal thuộc kỳ nào; liệu báo cáo kỳ 12 có tự trở về số dư như chưa có journal không?

### Đề bài D – Mở lại kỳ hay điều chỉnh?

Ngày 07/01/2027 phát hiện một goods issue thực tế trong tháng 12 chưa có chứng từ SAP. **FI 12 đang đóng; MM kỳ hiện hành là 01, chức năng post kỳ trước đang bị ngăn**. Hàng tồn kho và báo cáo đã được phê duyệt. Không có thông tin về tính trọng yếu hoặc chính sách cho phép mở lại.

**Yêu cầu:** nêu **ít nhất sáu kiểm tra/bằng chứng** phải hoàn thành trước khi có quyết định; có nên chỉ mở OB52 rồi post không?

### Tự đối chiếu

| Bài | Kết quả theo giả định | Điều kiện/giải thích |
|---|---|---|
| **A** | **80 × 75.000 = 6.000.000 VND**; posting period **12/2026**; Nợ Tồn kho, Có GR/IR | Entry ngày 04/01 **không tự quyết định** posting period; phải có posting date, quyền và FI/MM period hợp lệ |
| **B – tháng 12** | Nợ Chi phí 6.500.000; Có Phải trả dồn tích 6.500.000 | Expense thuộc kỳ 12 theo giả định đã nghiệm thu |
| **B – đảo tháng 1** | Nợ Phải trả dồn tích 6.500.000; Có Chi phí 6.500.000 | Giải phóng accrual trước invoice theo thiết kế |
| **B – invoice tháng 1** | Nợ Chi phí 6.500.000; Có AP 6.500.000 | **Chi phí kỳ 12 = 6.500.000; chi phí ròng kỳ 01 = 0** |
| **C** | Original 2m ở **12/2026**; reversal 2m ở **01/2027** | Không tự xóa ảnh hưởng tháng 12; muốn thay kết quả kỳ 12 cần xử lý riêng đúng chính sách |
| **D** | **Chưa đủ cơ sở để tự mở**; phải phân tích cả FI/MM và tác động close | Kiểm chứng ngày tiêu hao/PO hoặc order, stock, nguồn đã post, số lượng/giá trị, message FI/MM, quyền, phương án khác, ảnh hưởng tài chính, phê duyệt, rerun/re-close |

## 16. Checklist nghiệm thu kiểm soát khóa sổ

| Câu hỏi | Điều kiện đạt |
|---|---|
| Đã chốt cut-off và kỳ/năm chưa? | Có fiscal year variant, posting-date rule, lịch và người chịu trách nhiệm |
| FI period có được quản lý đúng phạm vi? | Có account type/range, variant và quyền ghi kỳ hạn chế |
| MM current/previous period có được kiểm chứng? | Có kết quả readback/kiểm thử MM, không giả định FI mở là đủ |
| Chứng từ gần ngày chốt đã được truy vết? | Có source, document/entry/posting dates và subledger/FI document flow |
| Có kiểm soát accrual và reversal? | Có liên kết với invoice/GR/IR và đối chiếu tránh trùng |
| Có kiểm soát kỳ đặc biệt? | Rõ kỳ thường/kỳ đặc biệt, quyền và tác động báo cáo |
| Yêu cầu mở lại có được duyệt? | Có lý do, phạm vi, materiality và đánh giá close/tax/reporting |
| Sau ghi lùi kỳ đã rà soát lại? | Có reconciliations, close job impact, report delta và sign-off |
| Kỳ đã được khóa lại? | Có chứng cứ cấu hình/trạng thái sau xử lý và kiểm tra quyền |
| Hồ sơ có thể truy nguyên? | Có ticket, approval, user/timestamp, source và accounting/material document |

## 17. Ghi nhớ cho SAP Functional

- **Posting date quyết định kỳ hạch toán** theo fiscal year variant và điều kiện cụ thể; **document date và entry timestamp** là dấu vết khác, rất quan trọng để nhận diện late posting.
- **FI posting period, MM material period và kiểm soát CO/AA/nguồn nghiệp vụ** phải được xem theo đúng giao dịch; một phân hệ mở không chứng minh toàn chuỗi đã cho post.
- **Special period** phục vụ điều chỉnh FI cuối năm theo cấu hình; không là lối tắt để post một goods movement qua kỳ MM đã đóng.
- **Mở lại kỳ** đòi hỏi chứng từ, đánh giá tác động, phê duyệt, phạm vi quyền, thời gian hiệu lực, đối chiếu sau post và **khóa lại**.
- **Reversal ở kỳ mới không xóa ảnh hưởng của kỳ cũ**; kiểm tra original/reversal dates, accrual và chứng từ thay thế để tránh ghi trùng.
- Truy từ **sự kiện thực tế → chứng từ nguồn → posting period → material/accounting document → FI/CO và subledger → close report** để phân biệt sai nghiệp vụ, sai ngày, sai quyền và sai hạch toán.
