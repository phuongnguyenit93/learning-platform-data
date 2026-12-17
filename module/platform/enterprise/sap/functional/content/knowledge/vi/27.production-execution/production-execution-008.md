# Theo dõi chi phí thực tế, trạng thái kỹ thuật và điều kiện đóng lệnh

## 1. Bối cảnh và mục tiêu

Trong chủ đề **Thực hiện sản xuất** của **SAP Functional**, một lệnh sản xuất là điểm giao nhau giữa **PP** (điều độ, xác nhận công đoạn), **MM** (xuất nguyên liệu, nhập thành phẩm), **CO** (tập hợp và kết chuyển chi phí), **FI** (bút toán liên quan đến vật tư và giá trị), cùng các quy trình **QM**, bảo trì và logistics khi có áp dụng. Theo dõi lệnh chỉ qua số lượng đã sản xuất sẽ bỏ sót nguyên vật liệu chưa hạch toán, hoạt động chưa xác nhận, chênh lệch chi phí hoặc chứng từ phát sinh sau khi sản xuất thực tế đã dừng.

Tư vấn **SAP_FUNCTIONAL** cần **cấu hình và kiểm chứng quy trình nghiệp vụ về sản xuất, kiểm soát chi phí và logistics**, đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch**. Khi đánh giá một lệnh đã sẵn sàng đóng hay chưa, phải phân biệt ba câu hỏi:

1. **Thực hiện sản xuất:** Khối lượng, công đoạn, nguyên liệu, nhập kho, hao hụt, hàng lỗi và chứng từ ngoại lệ đã được phản ánh đúng chưa?
2. **Kỹ thuật:** Lệnh đang ở những *system status* và *user status* nào; có thể chuyển sang **TECO** (*Technically Completed*) không?
3. **Tài chính:** Chi phí thực tế, WIP, chênh lệch, cam kết còn mở và kết chuyển (*settlement*) đã được xử lý để đạt điều kiện **CLSD** (*Closed*) theo chính sách hệ thống chưa?

Sau bài này, người học có thể đọc vòng đời trạng thái lệnh, truy nguồn các khoản Nợ/Có chi phí, so sánh kế hoạch với thực tế, kiểm soát TECO và CLSD bằng chứng cứ, phát hiện bút toán còn thiếu và lập biên bản đóng lệnh có thể kiểm toán.

> **Phạm vi:** Bài chủ yếu xét **production order** của sản xuất rời rạc trên SAP S/4HANA. Nguyên lý tương tự áp dụng cho **process order** trong sản xuất quy trình, nhưng đối tượng, giao dịch và cách thực hiện cụ thể khác nhau. Cách tính WIP, variance, settlement, công cụ Fiori và khả năng xử lý sau TECO phụ thuộc phiên bản, mô hình SAP S/4HANA, cấu hình controlling và quyền người dùng. Ví dụ số liệu hoàn toàn giả định; không coi các giao dịch màn hình nêu trong bài là bắt buộc với mọi bản triển khai.

## 2. Vòng đời lệnh: trạng thái nào chứng minh điều gì?

### 2.1. Trạng thái hệ thống và ý nghĩa nghiệp vụ

Trạng thái lệnh trong SAP là tập hợp **nhiều cờ có thể đồng thời hiện diện**, không phải luôn là một dòng tiến độ đơn. Ví dụ, cùng một lệnh có thể được **REL**, **PCNF**, **PDLV**; một lệnh khác vừa **CNF** vừa **DLV**. Một số trạng thái quan trọng:

| Trạng thái | Tên thường dùng | Diễn giải và điểm cần kiểm tra |
|---|---|---|
| **CRTD** | Created | Lệnh đã tạo; thông thường chưa được phát hành để thực hiện. Kiểm tra BOM, routing, sản lượng và định mức. |
| **REL** | Released | Đã phát hành; cho phép hoạt động sản xuất liên quan theo cấu hình. Đây không phải bằng chứng đã phát sinh chi phí. |
| **PCNF** | Partially Confirmed | Có ít nhất một xác nhận chưa hoàn tất ở phạm vi tương ứng; kiểm tra công đoạn, sản lượng, giờ máy/công và các xác nhận thiếu. |
| **CNF** | Confirmed | Xác nhận được xem là hoàn tất theo logic trạng thái; **không tự chứng minh** thành phẩm đã nhập kho đầy đủ. |
| **PDLV** | Partially Delivered | Đã có nhập hàng nhưng chưa đạt điều kiện xác định là giao/nhập hoàn tất. |
| **DLV** | Delivered | Đạt điều kiện trạng thái giao hàng/nhập kho hoàn tất theo lượng, dung sai hoặc chỉ báo hoàn tất; **không đồng nghĩa** mọi khoản chi phí đã vào sổ. |
| **TECO** | Technically Completed | Kết thúc kỹ thuật: lệnh được đánh dấu không còn là đối tượng thực hiện/kế hoạch thông thường. Tác dụng đối với reservation, capacity requirement và giao dịch sau đó phụ thuộc chức năng/cấu hình. |
| **CLSD** | Closed | Đóng hành chính/tài chính sau các kiểm tra áp dụng; hạn chế xử lý tiếp theo theo quy tắc hệ thống. Không nên đặt khi còn chứng từ hoặc chi phí cần xử lý. |

**System status** do hệ thống cập nhật theo nghiệp vụ; **user status** do doanh nghiệp cấu hình theo *status profile* để bổ sung quy tắc như “QA chưa duyệt”, “Chờ CO chốt” hoặc “Không cho TECO khi còn lỗi backflush”. Tên và mã user status do từng doanh nghiệp định nghĩa; không suy diễn từ bảng trạng thái chuẩn.

**Một số trường hợp dễ nhầm:**

- **CNF nhưng chưa DLV:** Có thể đã xác nhận đủ công đoạn nhưng chưa ghi nhận thành phẩm; cần xem goods receipt, stock type và lỗi hạch toán.
- **DLV nhưng còn thiếu chi phí:** Hàng đã nhập đủ, nhưng hóa đơn gia công, giờ công hoặc overhead chưa vào sổ.
- **TECO khi còn thiếu nhập hàng:** Có thể xảy ra do quyết định ngừng lệnh hoặc chuyển sang sản xuất lại; cần bằng chứng nghiệp vụ và đánh giá ảnh hưởng. TECO **không phải cam kết số lượng hoàn tất**, cũng không tự tạo bút toán settlement.
- **CLSD không đồng nghĩa “chi phí thực tế bằng kế hoạch”:** Chênh lệch hợp lệ vẫn có thể tồn tại nhưng đã được tính và kết chuyển đúng nơi.

### 2.2. Sơ đồ logic trạng thái

```mermaid
flowchart TD
    A["CRTD: tạo lệnh"] --> B["REL: phát hành"]
    B --> C["Xác nhận công đoạn: PCNF / CNF"]
    B --> D["Nhập thành phẩm: PDLV / DLV"]
    C --> E["Rà soát hoàn tất kỹ thuật"]
    D --> E
    E --> F{"Đủ điều kiện TECO?"}
    F -->|Chưa| G["Sửa thiếu xác nhận, vật tư, GR hoặc ngoại lệ"]
    G --> E
    F -->|Có, theo phê duyệt| H["TECO"]
    H --> I["Xử lý chi phí cuối kỳ, WIP / variance, settlement"]
    I --> J{"Đủ điều kiện CLSD?"}
    J -->|Chưa| K["Giải quyết chi phí / chứng từ còn mở"]
    K --> I
    J -->|Có| L["CLSD"]
```

Sơ đồ mô tả **trình tự kiểm soát khuyến nghị**. Thực tế, xác nhận công đoạn và nhập kho có thể xảy ra đan xen; TECO có thể thực hiện khi sản lượng không đạt dự kiến nếu lý do được chấp thuận. Những khoản chi phí phát sinh muộn cần giải quyết theo đúng chức năng cho phép và quy trình kiểm soát, không mặc nhiên tin rằng TECO chặn mọi bút toán.

## 3. Dòng dữ liệu phát sinh chi phí thực tế

### 3.1. Production order là đối tượng tập hợp chi phí

Khi dùng mô hình **Product Cost by Order**, production order thường là *cost object* nhận các phát sinh trong quá trình chế tạo. Với **Product Cost by Period**, đối tượng/tuyến xử lý chi phí có thể xoay quanh *product cost collector*, nên không được áp dụng máy móc quy tắc settlement của từng production order cho mọi nhà máy.

Các chi phí cần nhận diện theo **loại giao dịch và nguồn**:

| Nguồn phát sinh | Phân hệ hoặc nghiệp vụ | Tác động điển hình lên giá trị lệnh | Bằng chứng kiểm tra |
|---|---|---|---|
| Xuất nguyên vật liệu, thường là **movement 261** | MM/Inventory Management | Giá trị vật tư xuất làm **tăng chi phí ghi Nợ** lệnh; giảm tồn kho | Material document, material, batch, lượng, valuation, account assignment |
| Đảo xuất nguyên vật liệu, thường **262** | MM | Giảm/đảo khoản phát sinh đã ghi | Tài liệu đảo có liên kết chứng từ gốc |
| Xác nhận công đoạn và phân bổ hoạt động | PP + CO | Chi phí nhân công/máy theo *activity type*, thời gian/lượng xác nhận, đơn giá áp dụng | Operation confirmation, work center, cost center, activity type, giá hoạt động |
| Công việc thuê ngoài/gia công | MM/PP, mua hàng dịch vụ | Giá trị dịch vụ hoặc hóa đơn được ghi vào đối tượng nhận chi phí theo cấu hình | PR/PO, xác nhận dịch vụ/GR, invoice, account assignment |
| Chi phí sản xuất chung (*overhead*) | CO | Khoản phân bổ trên cơ sở costing sheet hoặc quy tắc tính chi phí | Thông số định giá, cost component/element, log tính overhead |
| Nhập thành phẩm, thường **movement 101** | MM + FI | Trong ví dụ dùng **giá tiêu chuẩn**, tồn kho thành phẩm tăng và lệnh được ghi Có tương ứng; bút toán thực tế tùy phương pháp định giá | GR material document, lượng tốt, giá, tồn kho và bút toán |
| Đảo nhập thành phẩm, thường **102** | MM | Đảo nghiệp vụ GR và ảnh hưởng giá trị liên quan | Chứng từ đảo và chứng từ gốc |
| Điều chỉnh chi phí, phân bổ cuối kỳ | CO/FI | Có thể tăng/giảm số thực tế ở kỳ xử lý hoặc tái phân bổ | Chứng từ CO/FI, kỳ ghi sổ, nguồn tính toán |
| WIP, tính chênh lệch, settlement | CO/FI | Đánh giá sản phẩm dở dang/chênh lệch và kết chuyển theo quy tắc | Log tính WIP/variance, settlement rule, tài liệu kết chuyển |

Đối với S/4HANA, **Universal Journal (ACDOCA)** là nguồn tài chính tích hợp quan trọng để kiểm tra các bút toán có giá trị; nhiều giao dịch hiển thị và báo cáo chi phí tổng hợp dữ liệu theo đối tượng. Không phải mọi thay đổi trạng thái PP tạo ngay một bút toán FI mới, và không phải mọi chứng từ FI đều lấy production order làm đối tượng hiển thị chính.

### 3.2. Dòng giá trị điển hình

Giả sử nguyên liệu được xuất và ghi chi phí trực tiếp vào order, xác nhận giờ công phân bổ từ cost center, sản phẩm nhập kho được định giá bằng **standard price**:

```text
Xuất nguyên liệu (261)
  Nợ: Production order / chi phí nguyên liệu
  Có: Inventory / nguyên liệu

Xác nhận hoạt động (phân bổ CO)
  Nợ: Production order / chi phí hoạt động
  Có: Cost center cung cấp hoạt động (bút toán CO tương ứng)

Nhập thành phẩm (101, giả định standard price)
  Nợ: Inventory / thành phẩm theo giá tiêu chuẩn
  Có: Production order / giá trị thành phẩm đã nhập

Variance, settlement cuối kỳ
  Phân tích và kết chuyển theo cấu hình controlling, giá vật tư
  và chính sách hạch toán của doanh nghiệp.
```

Đây là **cách đọc kinh tế của giao dịch**, không phải mẫu account determination áp dụng nguyên xi mọi hệ thống: tài khoản G/L, định giá vật tư, Material Ledger, xử lý WIP và phân loại variance phụ thuộc cấu hình và loại bút toán. Phân bổ hoạt động nội bộ có thể phản ánh trong sổ CO/Universal Journal mà không tương đương một hóa đơn dịch vụ từ bên ngoài.

### 3.3. Những gì không được coi là “chi phí thực tế đã ghi nhận”

- **Planned cost** tính từ BOM, routing, số lượng và đơn giá kế hoạch cho biết kỳ vọng; nó **chưa phải chi phí thực tế**.
- **Commitment** của PR/PO còn mở cho biết nghĩa vụ dự kiến theo chính sách; **chưa chắc đã là actual cost** của order.
- **Confirmation** về sản lượng hoặc giờ công có thể tạo phân bổ giá trị, nhưng phải tra thông tin post cost và lỗi xác nhận; không suy giá trị từ con số giờ công đơn thuần.
- **Goods issue/goods receipt hiển thị ở màn hình nghiệp vụ** có thể bị hủy/đảo, treo lỗi hoặc thay đổi kỳ; phải xem net quantity và chuỗi chứng từ.
- **Trạng thái DLV/TECO** cho biết tiến độ vận hành và kiểm soát; không chứng minh đã thực hiện overhead, variance calculation hoặc settlement.

## 4. Đọc bảng chi phí: kế hoạch, mục tiêu, thực tế và số dư

### 4.1. Phân biệt ba cơ sở so sánh

| Chỉ tiêu | Câu hỏi trả lời | Ví dụ ứng dụng |
|---|---|---|
| **Planned cost** (kế hoạch) | Theo định mức/đơn giá và sản lượng hoạch định, dự định tốn bao nhiêu? | 100 EA × 120.000 VND/EA = 12.000.000 VND |
| **Target cost** (chi phí mục tiêu) | Với **sản lượng thực tế**, theo định mức thích hợp dự kiến nên tốn bao nhiêu? | Nếu mới hoàn thành 95 EA và định mức tuyến tính, 95 × 120.000 = 11.400.000 VND |
| **Actual cost** (chi phí thực tế) | Các khoản chi phí đã được ghi nhận hợp lệ cho đối tượng đến thời điểm chụp là bao nhiêu? | Tổng xuất vật tư, hoạt động, gia công, overhead và điều chỉnh |

**Target cost** trong SAP còn tùy logic tính chi phí mục tiêu, độ hoàn thành và phiên bản/định mức. Ví dụ nhân tuyến tính chỉ để minh họa. Không lấy chênh lệch **Actual − Planned** khi sản lượng thay đổi làm kết luận lãng phí nếu chưa chuẩn hóa theo sản lượng/đối tượng thực hiện.

### 4.2. Số dư lệnh, WIP và variance là ba khái niệm khác nhau

Với một lệnh được ghi nhận chi phí trực tiếp và GR credit tại standard price, phép tính nhanh **trước các bút toán điều chỉnh/kết chuyển**:

\[
\text{Số dư tạm tính}
=\text{Tổng Nợ lệnh}-\text{Tổng Có lệnh}.
\]

Số dư này **không tự động bằng WIP hoặc variance kế toán**. Lý do:

- Khi lệnh đang sản xuất, còn sản phẩm dở dang, hệ thống có thể tính **work in process (WIP)** theo quy tắc kết quả phân tích/định giá cuối kỳ. Giá trị WIP ghi nhận cần lấy từ tác vụ tính WIP/settlement thực sự và chính sách kế toán.
- Khi lệnh đã đạt điều kiện hoàn tất, quy trình **variance calculation** có thể đánh giá chênh lệch giữa chi phí thực tế và mục tiêu/giá trị được ghi Có, chia theo nhóm chênh lệch. Kết quả phụ thuộc cấu hình tính giá và trạng thái lệnh.
- **Settlement** kết chuyển phần giá trị cần thanh toán sang đối tượng nhận được cấu hình (như material hoặc tài khoản chênh lệch) và xử lý ảnh hưởng kế toán. Một lệnh có chi phí thực tế lớn hơn kế hoạch vẫn có thể có **số dư sau settlement bằng 0**.

Đặc biệt, *Product Cost by Order*, *Product Cost by Period*, Material Ledger/Actual Costing và phương pháp định giá vật tư có quy tắc WIP–variance–settlement khác nhau. Tư vấn Functional phải xác nhận **controlling scenario**, *settlement profile/rule*, kỳ kế toán và trạng thái trước khi diễn giải con số.

### 4.3. Các phép đối chiếu có ích

Trước khi tính chênh lệch, thống nhất **material, plant, production order, fiscal period, currency, valuation** và cơ sở lượng (*yield*, scrap, GR net).

\[
Q_{\text{GI net}}
=\sum Q_{\text{GI}}-\sum Q_{\text{reversal/return}}
\]

\[
Q_{\text{GR net}}
=\sum Q_{\text{GR}}-\sum Q_{\text{reversal}}
\]

\[
\Delta C_{\text{output}}
=C_{\text{actual}}
-C_{\text{target at actual output}}.
\]

Đối với **đối chiếu FI/CO**, cần truy đến chứng từ có cùng posting period/currency và nắm rõ ledger, valuation view khi dùng Material Ledger; không so các màn hình đang hiển thị tiền theo hai loại tiền khác nhau mà không xử lý quy đổi. Đồng thời phải so lượng nguyên liệu tiêu hao thực tế với định mức **đã điều chỉnh theo sản lượng tốt, scrap và rework** để truy nguyên chênh lệch số lượng.

## 5. Phương pháp theo dõi thực tế trên hệ thống

### 5.1. Cấp màn hình và bằng chứng

Trong hệ thống SAP S/4HANA on-premise/Private Edition có SAP GUI phù hợp, những công cụ thường gặp gồm:

- **CO03:** Xem lệnh sản xuất, trạng thái, operation, component, quantity, lịch sử.
- **COOIS:** Lọc và giám sát tập hợp production order theo plant, trạng thái, thời gian, vật tư.
- **CO11N/CO15:** Xem ngữ cảnh xác nhận công đoạn/lệnh (đúng app và quyền dùng tại hệ thống).
- **MIGO** hoặc ứng dụng quản lý chứng từ vật tư: kiểm tra xuất/nhập/đảo vật tư.
- **COGI** (khi kiến trúc có dùng): kiểm tra các goods movement tự động bị lỗi sau xác nhận/backflush.
- **KKBC_ORD** hoặc báo cáo chi phí lệnh tương đương: so planned/actual và phân tích cost element.
- **KKS2**, **KO88** hay các chương trình tương đương: ví dụ xử lý variance và settlement cho **mô hình/phiên bản có hỗ trợ**.

Với **S/4HANA Cloud Public Edition**, phải dùng Fiori app, API hoặc báo cáo được phát hành theo phạm vi được cấp; không khẳng định các transaction GUI trên tồn tại. Tên transaction chỉ là điểm định hướng nghiên cứu, không thay thế xác minh cấu hình, quyền và đường đi thực tế.

### 5.2. Trình tự kiểm tra một lệnh

**Bước 1 — Định danh chính xác.** Chốt *order number*, material, plant, order type, controlling object, quantity, base UoM, basic dates, fiscal period, costing variant và trạng thái. Nếu lệnh liên quan sales order/customer project, kiểm tra account assignment và receiver đúng.

**Bước 2 — Chụp trạng thái và tiến độ.** Lưu CRTD/REL/PCNF/CNF/PDLV/DLV/TECO/CLSD và user status, cùng thời điểm chụp. Tách planned quantity, confirmed yield, confirmed scrap, rework và net GR; xác định công đoạn nào còn mở.

**Bước 3 — Đối chiếu vật tư.** Theo từng component, kiểm tra reservation/BOM requirement, GI 261, reversal 262, backflush, tồn thực tế và vật tư thay thế. Với thành phẩm, đối chiếu GR 101/102, batch, serial, stock type, quality lot và chênh lệch kỳ ghi sổ.

**Bước 4 — Đối chiếu chi phí.** Trích planned, target (nếu có), actual debit theo cost component/cost element, credit GR, accrual/adjustment, WIP, variance và settled amount. Dò từng khoản từ báo cáo CO về chứng từ MM, PP, FI hoặc tập tin giao tiếp tương ứng.

**Bước 5 — Kiểm tra nghĩa vụ còn mở.** Xem operation confirmation chưa hoàn tất, lỗi backflush, PR/PO/GR/IR thuê ngoài, hóa đơn chưa hạch toán, chứng từ đảo hoặc chi phí có khả năng phát sinh sau kỳ, các yêu cầu QA hoặc sửa chữa.

**Bước 6 — Ra quyết định theo người có thẩm quyền.** Xác định hành động tiếp tục sản xuất, TECO có kiểm soát, xử lý WIP/variance/settlement hoặc CLSD. Lưu log và ảnh chụp trước/sau.

### 5.3. Bộ khóa dùng trong một báo cáo đối chiếu

| Nhóm | Khóa/trường tối thiểu |
|---|---|
| Lệnh | System/client, production order, order type, material, plant, CO object, status timestamp |
| Khối lượng | Planned quantity, confirmed yield, scrap, rework, net GR, UoM |
| Vật tư | Material document + item, posting date, movement type, component, batch, quantity |
| Xác nhận | Operation/activity number, confirmation ID, timestamp, work center, actual labor/machine |
| Chi phí | Ledger/valuation, fiscal year/period, currency, cost element/account, amount, source document |
| Cuối kỳ | WIP/variance run ID, settlement rule & receiver, settlement document, balance snapshot |

Khi đối chiếu một khoản chi phí, không chỉ so tổng VND. Tập hợp theo **cost element, nguồn chứng từ, kỳ và loại tiền** để phát hiện những khoản bị hạch toán sai chỗ nhưng tổng tình cờ bằng nhau.

## 6. TECO: kiểm soát hoàn tất kỹ thuật

### 6.1. TECO nhằm giải quyết vấn đề gì?

**TECO (Technically Completed)** thể hiện quyết định lệnh không còn là đối tượng sản xuất/điều độ thông thường. Trong phạm vi chức năng SAP được cấu hình, TECO tác động đến các yêu cầu năng lực (*capacity requirements*), đặt chỗ nguyên vật liệu (*reservations*), khả năng được MRP xem xét và những giao dịch tiếp theo. TECO thường là một mốc để hoàn tất kỹ thuật và hỗ trợ xử lý chi phí cuối kỳ.

Tuy nhiên, **TECO không tự xác nhận rằng toàn bộ 100% planned quantity đã nhập kho**, không tự hoàn tất chứng từ còn treo và **không tự thực hiện variance calculation hay settlement**. Một số nghiệp vụ điều chỉnh/reversal sau TECO có thể vẫn được cho phép; quyền và trạng thái thực tế phụ thuộc hệ thống, loại lệnh và cấu hình. Vì thế, một lệnh “đã TECO” vẫn cần kiểm tra tài chính.

### 6.2. Checklist trước khi chuyển TECO

| Vùng kiểm soát | Câu hỏi cần trả lời | Điều kiện khuyến nghị / bằng chứng |
|---|---|---|
| **Sản lượng** | Planned, yield, scrap, rework và net GR có hợp lý không? | Sản lượng thực tế được giải thích; hàng thiếu/thừa có phê duyệt hoặc kế hoạch xử lý |
| **Xác nhận công đoạn** | Operation nào còn PCNF/chưa xác nhận? Thời gian công/máy đã hợp lý? | Xác nhận cuối cùng hoặc danh sách sai lệch được duyệt; loại bỏ xác nhận trùng |
| **Xuất nguyên liệu** | Component đã xuất đủ theo lượng thực tế? Có movement lỗi? | GI/262 chính xác; kiểm tra backflush error, nguyên liệu trả kho |
| **Nhập kho** | Thành phẩm đã nhập đúng kho, batch, serial và trạng thái chất lượng chưa? | GR/102 net, QC status, hold stock, yêu cầu xử lý hàng lỗi |
| **Nguồn lực và kế hoạch** | Còn nhu cầu năng lực, reservation hoặc yêu cầu sản xuất lại không? | Quyết định kết thúc phần còn lại và xử lý yêu cầu mở |
| **Thuê ngoài / mua sắm** | Có operation thuê ngoài, PO, xác nhận dịch vụ, GR/IR còn mở? | Kiểm tra vận hành và thông báo CO về chi phí sẽ đến muộn |
| **Sai lệch** | Có thiếu hụt/scrap/rework vượt ngưỡng cần phê duyệt? | Biên bản chênh lệch, quyết định người phụ trách sản xuất |
| **Chất lượng / truy xuất** | Chưa đóng quality inspection hoặc sự cố batch/serial? | Kết quả xử lý theo quy trình QM và trách nhiệm kiểm soát |
| **Quyền và chính sách** | User status, authorization, workflow có cho phép TECO? | Người duyệt, dấu thời gian, lý do thay đổi trạng thái |

Những dòng trên là **kiểm soát nghiệp vụ khuyến nghị**, không phải khẳng định SAP chuẩn buộc mọi dòng đều đạt “Yes” mới cho đổi status. Ví dụ, doanh nghiệp có thể **TECO lệnh ngừng trước hạn** với 95/100 EA sau khi ghi nhận 5 EA không sản xuất; lúc đó biên bản dừng lệnh và xử lý nhu cầu còn thiếu là bằng chứng quan trọng.

### 6.3. Các bước chuyển TECO có kiểm soát

1. **Chụp trạng thái trước chuyển:** order, plant, planned quantity, confirmed yield/scrap, net GR, GI, user status và các ngoại lệ hiện hữu.
2. **Giải quyết hoặc chấp nhận có văn bản:** mọi sai khác về quantity, material, công đoạn, external processing; lưu người duyệt và nguyên nhân.
3. **Thực hiện TECO trên chức năng được cấp quyền** cho order hoặc xử lý hàng loạt theo chính sách nhà máy; ghi lại người thực hiện, thời gian, kết quả và log lỗi.
4. **Kiểm tra sau chuyển:** status thực sự đã có TECO; các nhu cầu/reservation/capacity thay đổi theo kỳ vọng cấu hình; không có giao dịch bị bỏ dở hoặc ảnh hưởng bất thường.
5. **Giao cho CO/FI:** thông báo những chi phí có khả năng đến muộn, trạng thái hóa đơn, chênh lệch cần xét trước close.

Nếu phải **hủy TECO** để tiếp tục xử lý nghiệp vụ, chỉ thực hiện theo phân quyền và quy trình *reopen/revoke technical completion* được phê duyệt; rà lại chi phí và chứng từ phát sinh sau đó. Không tự xem TECO là một trạng thái không thể đảo trong mọi triển khai.

## 7. CLSD: điều kiện đóng lệnh sau kiểm soát tài chính

### 7.1. TECO và CLSD khác nhau ở đâu?

| Tiêu chí | **TECO** | **CLSD** |
|---|---|---|
| Trọng tâm | Chấm dứt thực hiện/kế hoạch kỹ thuật thông thường | Hoàn tất vòng đời hành chính và tài chính |
| Người chịu trách nhiệm chính | PP/sản xuất, với xác nhận MM/QM | CO/FI, kết hợp PP/MM/procurement |
| Đối chiếu bắt buộc theo quản trị | Yield/scrap/GR, component, công đoạn, lỗi backflush | Actual cost, WIP/variance, settlement, commitments, chứng từ muộn |
| Tác dụng mong đợi | Không tiếp tục điều độ/thực hiện như lệnh đang mở; xử lý tiếp theo bị chi phối bởi cấu hình | Hạn chế mạnh các giao dịch tiếp theo theo quy định hệ thống |
| Điều cần tránh | TECO chỉ vì thời gian đã đến dù không rõ lượng thiếu | CLSD khi còn hóa đơn/chi phí sẽ đến hoặc chưa kết chuyển |

**TECO là cột mốc kỹ thuật, CLSD là quyết định đóng vòng đời.** Cả hai phải được kiểm tra với bằng chứng tương ứng. Việc hệ thống cho phép đặt CLSD có thể dùng các kiểm tra riêng; chính sách nội bộ có thể bổ sung nhiều cổng kiểm soát hơn.

### 7.2. Trình tự xử lý chi phí cuối kỳ

Với mô hình **Product Cost by Order** sử dụng quy trình controlling truyền thống, cách làm tổng quát:

1. **Hoàn thiện actual posting:** rà GI/GR/reversal, xác nhận hoạt động, dịch vụ gia công, phân bổ, điều chỉnh và các chi phí chưa hạch toán trong kỳ. Kiểm tra *posting period* đã mở đúng.
2. **Tính overhead nếu cần:** chạy nghiệp vụ phân bổ chi phí chung theo costing sheet hoặc logic hoạt động; kiểm tra cost element và căn cứ tính.
3. **Xác định lệnh đang dở dang hay hoàn tất:** lệnh chưa hoàn tất có thể cần **WIP/results analysis**; lệnh đạt tiêu chí hoàn tất có thể cần **variance calculation**, tùy loại cost object và phương án costing.
4. **Kiểm tra target/variance:** so actual với target/credit liên quan, bóc tách price, quantity, input, output, overhead variance theo cấu hình hỗ trợ; không mặc định mọi số dư trước settlement chính là total variance chính thức.
5. **Thực hiện settlement:** kiểm tra settlement rule, allocation structure, receiver, kỳ và log. Chỉ kết luận thành công khi có settlement document và kết quả kiểm tra số dư phù hợp.
6. **Đối chiếu sau settlement:** kiểm tra số dư đối tượng, giá trị kết chuyển và chứng từ FI/CO; xử lý posting còn mở hoặc chênh lệch không giải thích được.
7. **Phê duyệt CLSD:** sau khi các điều kiện kỹ thuật, chứng từ, tài chính và nghĩa vụ đã được xác minh.

Tùy phiên bản, trong SAP GUI của triển khai phù hợp có thể gặp **KKAX/KKAO** (WIP/results analysis), **KKS2** (variance), **KO88/CO88** (settlement). Chúng chỉ là **ví dụ định hướng**; ứng dụng Fiori, quy trình đóng kỳ tự động và Product Cost by Period có thể dùng đối tượng hoặc bước khác.

### 7.3. Checklist trước CLSD

| Nhóm điều kiện | Bằng chứng “đã xử lý” | Rủi ro nếu bỏ qua |
|---|---|---|
| **Kỹ thuật** | Đã TECO hoặc đạt trạng thái tương đương được quy trình cho phép; các phát sinh nghiệp vụ đã được xác nhận | Lệnh vẫn cần xuất/nhập vật tư hoặc xác nhận sau đóng |
| **Chi phí thực tế** | Đủ GI, hoạt động, overhead, external cost và điều chỉnh có căn cứ | Chi phí bị bỏ sót hoặc ghi vào lệnh khác |
| **Mua hàng/dịch vụ** | Không còn PR/PO/commitment hoặc GR/IR/invoice cần xử lý cho lệnh; ngoại lệ được phê duyệt | Hóa đơn đến sau CLSD gây lỗi post hoặc sai chi phí |
| **WIP** | WIP còn tồn đã được giải quyết hoặc xác nhận hợp lệ theo chính sách và trạng thái | Treo giá trị dở dang khi công việc đã kết thúc |
| **Variance** | Đã tính/đánh giá variance phù hợp đối tượng và kỳ | Sai báo cáo hiệu quả sản xuất hoặc thiếu giá trị cần kết chuyển |
| **Settlement rule** | Có receiver và thông số kết chuyển đúng, không có lỗi/nhận sai đối tượng | Số dư lệnh không giảm hoặc kết chuyển sai tài khoản/vật tư |
| **Settlement và số dư** | Có chứng từ settlement; **số dư phải xử lý** về mức chấp nhận (thông thường bằng 0 khi cần đóng) | Đóng khi còn khoản chưa giải quyết |
| **Kỳ kế toán và quyền** | Posting period, fiscal period, ledger/valuation phù hợp; người phê duyệt có thẩm quyền | Kết chuyển sai kỳ hoặc sai quyền |
| **Chất lượng và truy xuất** | Các điều kiện QM/batch/rework liên quan đã có quyết định rõ ràng | Thất lạc trách nhiệm về hàng lỗi hoặc tồn kho |

**Phân biệt hai loại điều kiện:** Có những điều kiện **SAP kiểm tra bằng trạng thái/chứng từ khi đóng**; cũng có điều kiện là **cổng kiểm soát do doanh nghiệp yêu cầu** nhưng SAP không tự chặn. Không mô tả checklist này như một tập hard-stop cố định cho mọi order type, controlling scenario hoặc deployment.

### 7.4. Tình huống chi phí đến muộn

Giả sử lệnh đã **DLV và TECO ngày 15/02**, còn hóa đơn gia công ngoài được nhà cung cấp gửi **25/02**. Nếu CLSD ngày 16/02 chỉ vì số dư tức thời bằng 0, khi hóa đơn đến có thể phát sinh lỗi ghi chi phí, thiếu giá vốn hoặc phải mở lại lệnh theo quy trình được phép. Kiểm tra **PO, GR/IR, invoice history, service entry** và thời điểm dự kiến nhận hóa đơn là một bước kiểm soát đáng giá trước CLSD.

Nếu hệ thống vẫn cho phép phát sinh khoản điều chỉnh hợp lệ sau TECO, CO phải xác nhận **khi nào thực sự khóa sổ chi phí**. Một settlement đã chạy trước đó không chứng minh không còn chi phí phát sinh mới; nếu có bút toán muộn, cần đánh giá việc tính lại variance và settlement kỳ tương ứng trước khi đóng.

## 8. Ví dụ xuyên suốt: từ REL đến TECO và CLSD

### 8.1. Dữ kiện tình huống

Nhà máy **VN01** tạo lệnh **PRD-470010** sản xuất thành phẩm **FG-410**, kế hoạch **100 EA**. Giả định:

- Sản xuất rời rạc, **Product Cost by Order**.
- Thành phẩm dùng **standard price 120.000 VND/EA**.
- Tổng chi phí kế hoạch cho 100 EA: **12.000.000 VND**; định mức được giả định tuyến tính để phục vụ tính minh họa.
- Các giá trị MM/CO phát sinh trong cùng kỳ, không có thuế, tỷ giá, tồn dở dang đầu kỳ, giá trị điều chỉnh/đảo chưa nêu hoặc số dư lệnh chuyển kỳ.
- Chi phí phát sinh được mô tả là **đã post hợp lệ**, và sau khi nhập đủ 100 EA không còn chi phí dự kiến đến muộn.

Trong thực tế, phải xác minh các giả định này từ material master, order master, controlling configuration, cost report và log chứng từ.

### 8.2. Ảnh chụp A: vừa nhập 95 EA

Lệnh đang **REL + PCNF + PDLV**; mới hoàn thành và nhập kho **95 EA**, chưa quyết định số 5 EA còn lại. Phát sinh:

| Khoản mục ở ảnh chụp A | Nợ lệnh | Có lệnh |
|---|---:|---:|
| Xuất nguyên liệu (261) | 7.800.000 VND | – |
| Phân bổ nhân công/máy | 2.900.000 VND | – |
| Overhead đã tính | 600.000 VND | – |
| Gia công ngoài đã hạch toán | 300.000 VND | – |
| Nhập 95 EA (101 × 120.000 VND/EA) | – | 11.400.000 VND |
| **Tổng** | **11.600.000 VND** | **11.400.000 VND** |

Số dư tạm tính:

\[
11.600.000-11.400.000=+200.000\ \text{VND (dư Nợ)}.
\]

**Chưa được gọi ngay 200.000 VND là variance cuối cùng**: còn 5 EA chưa sản xuất/nhập kho, trạng thái mới PDLV, có thể tồn WIP theo logic cuối kỳ. Đồng thời không kết luận “tiết kiệm 400.000 VND so với planned cost 12 triệu”, vì planned 100 EA khác actual 95 EA.

Nếu dùng giả định target cost tuyến tính: **95 × 120.000 = 11.400.000 VND**, còn actual đã ghi 11.600.000 VND. Chênh lệch nhanh **+200.000 VND** là tín hiệu cần điều tra; giá trị WIP/variance ghi nhận kế toán vẫn phải theo run tính toán của hệ thống.

### 8.3. Ảnh chụp B: hoàn thành thêm 5 EA

Nhà máy tiếp tục sản xuất **5 EA** còn lại. Những khoản **phát sinh thêm**:

| Khoản bổ sung | Nợ lệnh | Có lệnh |
|---|---:|---:|
| Xuất thêm vật tư | 350.000 VND | – |
| Xác nhận thêm hoạt động | 150.000 VND | – |
| Overhead bổ sung | 50.000 VND | – |
| Nhập thêm 5 EA × 120.000 VND/EA | – | 600.000 VND |
| **Phát sinh thêm** | **550.000 VND** | **600.000 VND** |

Sau khi sản lượng tốt và GR net đạt **100 EA** và công đoạn hoàn tất:

- **Tổng Nợ thực tế:** 11.600.000 + 550.000 = **12.150.000 VND**.
- **Tổng Có từ GR:** 11.400.000 + 600.000 = **12.000.000 VND**.
- **Số dư tạm tính trước các bút toán cuối kỳ:** 12.150.000 − 12.000.000 = **150.000 VND dư Nợ**.
- **Giá thành thực tế đơn giản trên mỗi EA tốt:** 12.150.000 / 100 = **121.500 VND/EA**.
- **Vượt giá tiêu chuẩn trong ví dụ:** 121.500 − 120.000 = **1.500 VND/EA**, tương ứng **150.000 VND** cho 100 EA.

Giả sử đạt **CNF, DLV**, đã xử lý xong goods movement, mua hàng, chất lượng và nhận phê duyệt ngừng sản xuất. Tư vấn PP có cơ sở đề nghị **TECO**. Đây là thời điểm rà dữ liệu để xác định lệnh đủ điều kiện cho quy trình xử lý chi phí cuối kỳ.

### 8.4. Tính variance, settlement và quyết định CLSD

Với các giả định giản lược rằng toàn bộ 100 EA đã nhập theo standard price, không còn WIP cần ghi nhận và không có phân bổ khác, **150.000 VND** là phần dư Nợ trước settlement cần được đánh giá trong quy trình variance/settlement. Trong SAP thực tế, chương trình variance phân loại theo chi phí và giá mục tiêu, có thể tạo con số hoặc phân nhóm khác khi cấu hình khác ví dụ.

Giả định tác vụ tính cuối kỳ xác định **variance cần kết chuyển 150.000 VND**, settlement rule đã đúng, kỳ kế toán mở và không có lỗi:

| Thời điểm | Nợ lệnh | Có lệnh từ GR | Giá trị được settlement xử lý | Số dư còn cần giải quyết |
|---|---:|---:|---:|---:|
| Trước settlement | 12.150.000 | 12.000.000 | 0 | 150.000 VND |
| Sau settlement thành công | 12.150.000 | 12.000.000 | 150.000 VND | **0 VND** |

Đối tượng nhận settlement, tài khoản chênh lệch hoặc xử lý với **Material Ledger/Actual Costing** tùy chính sách giá vật tư và cấu hình CO/FI; không mặc định variance đều được chuyển vào một tài khoản chi phí cố định. Phải đọc **settlement document và kết quả ghi sổ**.

Nếu không còn external invoice, confirmation, goods movement hoặc yêu cầu QA cần xử lý, không còn WIP chưa quyết toán và số dư theo quy tắc đóng được giải quyết, người có quyền mới xem xét **CLSD**. Nghiệm thu bằng status CLSD, số dư sau settlement và bằng chứng chứng từ, không chỉ bằng thao tác bấm “Close”.

### 8.5. Hai biến thể cần quyết định khác nhau

**Biến thể 1 — Dừng tại 95/100 EA:** Người quản đốc quyết định không sản xuất 5 EA còn lại và cho TECO với lý do thiếu nguồn vật tư. Khi đó **không được coi 5 EA đã hoàn thành**, cũng không mặc nhiên phải tạo GR giả 5 EA để đủ định mức. Ghi thiếu sản lượng, xử lý nhu cầu còn mở và đánh giá WIP/variance theo loại lệnh, đối tượng costing và quy tắc cuối kỳ.

**Biến thể 2 — Đã nhập đủ nhưng thiếu hóa đơn:** Vẫn có 100 EA, CNF và DLV, nhưng khoản 300.000 VND gia công ngoài chưa thực sự hạch toán, trong khi PO còn mở. Chi phí đang hiển thị sẽ thấp hơn thực tế dự kiến; **không chốt CLSD** chỉ vì order balance đang gần 0. Kiểm tra GR/IR/invoice/commitment, hoàn tất chứng từ và chạy lại các bước CO liên quan trước close.

## 9. Ma trận điều tra sai lệch và xử lý sự cố

| Dấu hiệu | Không kết luận vội | Kiểm tra để tìm nguyên nhân | Hướng xử lý được kiểm soát |
|---|---|---|---|
| Actual cost thấp hơn nhiều so planned | “Sản xuất tiết kiệm” | Chênh lệch sản lượng, 261 chưa post, xác nhận công đoạn thiếu, hóa đơn gia công đến muộn | Hoàn thiện postings; so target theo actual output |
| Actual cost cao bất thường | “Định mức sai” | Scrap/rework, xuất trùng, UoM, giá vật tư, activity rate, overhead, batch | Đối chiếu từng chứng từ và cost component; sửa nguồn phát sinh |
| CNF nhưng GR ít | “Lệnh đủ sản lượng” | Yield/scrap trong xác nhận, lỗi backflush, GR chưa ghi, stock type, hàng QC | Xác minh sản lượng tốt, hạch toán/đảo đúng, xử lý QA |
| DLV nhưng còn PO/chi phí mở | “Có thể CLSD ngay” | External processing, invoice chưa đến, GR/IR, commitment chưa giải quyết | Chốt nghĩa vụ và chi phí hoặc phê duyệt xử lý khoản còn mở |
| TECO nhưng still có giao dịch vật tư | “Hệ thống sai trạng thái” | Cấu hình cho phép hậu kiểm/đảo, ngày hạch toán, lệnh từng được reopen? | Kiểm tra log và quyền; áp quy trình xử lý sau TECO |
| Order balance còn dư Nợ sau settlement | “Đã đóng tài chính” | Settlement rule, receiver, kỳ kế toán, chi phí mới, kết quả variance | Chạy/điều chỉnh settlement đúng kỳ và kiểm tra lại |
| Số dư lệnh bằng 0 nhưng còn PO | “Đã hết trách nhiệm” | PO history, GR/IR, invoice, commitment, chi phí chưa phát sinh | Chưa CLSD cho tới khi nghĩa vụ được xử lý/duyệt |
| WIP còn trên lệnh đã hoàn tất | “Chi phí dở dang hợp lệ” | Phân loại status, results analysis, settlement kỳ trước, chi phí phát sinh muộn | Đánh giá/tính lại WIP và xử lý kế toán theo chính sách |
| FI và CO báo khác nhau | “Bút toán bị mất” | Kỳ, ledger, currency, valuation view, settlement document, quyền lọc | Quy về cùng cơ sở; truy chứng từ Universal Journal |
| Không tạo được CLSD | “SAP lỗi” | Status, open commitment, order balance, settlement, quyền và log | Giải quyết điều kiện bị chặn, lưu mã lỗi/ảnh chứng cứ |

Khi có bất thường, nên truy ngược từ **số dư hoặc trạng thái cần xác minh → chứng từ nguồn → thời điểm post → mapping/account assignment → người thực hiện**, thay vì sửa trực tiếp số dư để hợp với báo cáo.

## 10. Quy trình đối chiếu liên phân hệ và lưu vết kiểm soát

### 10.1. Từ sự kiện sản xuất đến bút toán

```mermaid
flowchart LR
    A["PP: Production order & operations"] --> B["PP: Confirm yield, scrap, activities"]
    A --> C["MM: GI 261 / returns 262"]
    A --> D["MM: GR 101 / reversal 102"]
    A --> E["MM: External service / procurement"]
    B --> F["CO: Actual activity allocation"]
    C --> G["CO/FI: Actual debit"]
    E --> G
    F --> H["Cost object: production order"]
    G --> H
    D --> I["CO/FI: Credit from receipt"]
    I --> H
    H --> J["WIP / Variance / Settlement"]
    J --> K["FI/CO: Receiver and closing evidence"]
```

Đối chiếu phải nối được **vật tư sản xuất** ở PP với **document xuất/nhập** của MM; **khoản activity** của CO với **confirmation**; **khoản thuê ngoài** với PR/PO, GR/IR, invoice; **chứng từ settlement** với receiver và tài khoản trong FI. Đặc biệt, khi tham chiếu order đã TECO, cần kiểm tra **posting date** thay vì chỉ document date để biết chi phí thuộc kỳ nào.

### 10.2. Mẫu biên bản quyết định đóng lệnh

| Trường | Giá trị minh họa |
|---|---|
| Plant / Order / Material | VN01 / PRD-470010 / FG-410 |
| Quantity planned / confirmed / GR | 100 / 100 / 100 EA |
| System status trước khi chốt | REL, CNF, DLV, TECO |
| Costing scenario / currency / kỳ | Product Cost by Order / VND / kỳ kế toán được chỉ định |
| Actual debit / GR credit | 12.150.000 / 12.000.000 VND |
| Chênh lệch trước settlement | +150.000 VND dư Nợ |
| Kết quả cuối kỳ | Variance được kiểm tra; settlement thành công 150.000 VND |
| Order balance sau settlement | 0 VND theo báo cáo đã đối chiếu |
| Open confirmations / GI / GR errors | Không có theo log đã kiểm tra |
| Open PO / GR/IR / invoice / commitment | Không có khoản cần xử lý theo đối chiếu mua hàng |
| Chất lượng, batch/serial, ngoại lệ | Đã có xác nhận nghiệp vụ tương ứng |
| Evidence IDs | Order number, material document, confirmation ID, FI/CO/settlement document |
| Owner / approval / timestamp | Người kiểm tra PP, MM, CO/FI, người cho phép CLSD và thời điểm |
| Kết luận | Đủ điều kiện đề nghị CLSD sau khi phê duyệt |

Đặt **các ảnh chụp và chứng từ cùng kỳ, cùng currency, cùng order** cạnh nhau trong hồ sơ đối chiếu. Nếu còn bất kỳ ngoại lệ nào được chấp thuận, ghi rõ **người chịu trách nhiệm, nguyên nhân, mức tác động, cách xử lý và hạn hoàn tất**; không ẩn ngoại lệ vì tổng chi phí nhìn có vẻ khớp.

## 11. Tự luyện tập

### Đề bài

**Tình huống A — Chi phí cuối kỳ:** Lệnh **PRD-81001** sản xuất và nhập đủ **80 EA**, standard price **200.000 VND/EA**, đã CNF, DLV và TECO. Các chi phí actual đã post: nguyên liệu **9.600.000 VND**, hoạt động **4.800.000 VND**, overhead **1.300.000 VND**, dịch vụ ngoài **500.000 VND**. Không có WIP, khoản mua hàng, chi phí hay chứng từ chờ xử lý; settlement rule hợp lệ, kỳ kế toán mở. Tính tổng Nợ, Có từ GR, số dư trước settlement; sau đó nêu các bước cần có trước CLSD.

**Tình huống B — DLV nhưng thiếu sản lượng:** Lệnh planned **50 EA**, confirmation yield **45 EA**, net GR **45 EA**, nhưng màn hình đã có **CNF và DLV**. Người dùng khẳng định “đã hoàn thành đủ 50 EA vì có DLV”. Hãy đánh giá và nêu chứng cứ cần xem.

**Tình huống C — Khoản mua hàng đến muộn:** Một lệnh đã **TECO**, số dư chi phí tạm tính **0 VND**, song có PO thuê ngoài đang mở và invoice dự kiến đến tháng sau. Có nên CLSD ngay? Giải thích cách kiểm tra.

**Tình huống D — Xuất nguyên liệu ròng:** Báo cáo có hai chứng từ GI 261 cùng vật tư, lần lượt **100 KG** và **40 KG**, kèm chứng từ đảo/trả 262 **25 KG**. Tính lượng xuất ròng; có được kết luận giá trị chi phí bằng cách lấy lượng ròng nhân một đơn giá bất kỳ không?

### Đáp án tự đối chiếu

**A.** Tổng Nợ actual = 9.600.000 + 4.800.000 + 1.300.000 + 500.000 = **16.200.000 VND**. GR 80 × 200.000 = **16.000.000 VND Có**. Dư Nợ trước settlement = **200.000 VND**. Vì giả định lệnh hoàn tất, không có WIP/chi phí muộn, cần kiểm tra kết quả **variance calculation**, settlement rule/receiver, thực hiện settlement hợp lệ và đối chiếu **balance = 0 VND** sau settlement, kiểm tra trạng thái, quyền và hồ sơ trước khi CLSD. Con số 200.000 VND chỉ là chênh lệch sơ bộ cho tới khi run chính thức xác định.

**B.** **Không đúng**. Có **5 EA** thiếu so với planned quantity mặc dù CNF/DLV có thể đã được đặt theo logic hoàn tất/dung sai. Kiểm tra các xác nhận, scrap/rework, net GR, dung sai, final delivery/completion indicator và quyết định xử lý sản lượng thiếu. Không tạo GR 5 EA nếu không có hàng thực tế.

**C.** **Chưa đủ cơ sở CLSD**. Số dư 0 hôm nay không chứng minh hóa đơn sẽ không làm phát sinh chi phí sau đó. Tra PO history, GR/IR, invoice, commitment và hợp đồng dịch vụ; xử lý khoản còn mở hoặc lập phương án kế toán/duyệt ngoại lệ, sau đó tính/settle lại nếu cần.

**D.** Lượng GI ròng = 100 + 40 − 25 = **115 KG**. Chỉ tính được giá trị chính xác nếu có **valuation price và giá trị của từng material document/bút toán**, kể cả hoàn nhập, kỳ, currency; không dùng một giá giả định để kết luận actual cost.

## 12. Tài liệu tham khảo và thuật ngữ

Các chủ đề để đối chiếu trong **SAP Help Portal** theo đúng phiên bản S/4HANA đang triển khai:

- **Production Orders / Process Orders:** order lifecycle, system status, confirmations, goods movements và technical completion.
- **Product Cost Controlling (CO-PC):** Product Cost by Order, Product Cost by Period, order cost analysis, overhead, work in process và variance calculation.
- **Settlement of Production Orders:** settlement rule, receiver, settlement processing, restrictions when closing orders.
- **Inventory Management:** movement type 261/262, 101/102, reversals, valuation và ảnh hưởng trên financial postings.
- **SAP S/4HANA Finance / Universal Journal:** truy vết actual postings, ledger, currency và kết chuyển giữa CO/FI.

**Thuật ngữ:** **GI** = Goods Issue (xuất vật tư), **GR** = Goods Receipt (nhập kho), **WIP** = Work in Process (sản phẩm dở dang), **TECO** = Technically Completed (hoàn tất kỹ thuật), **CLSD** = Closed (đóng lệnh), **variance** = chênh lệch chi phí xác định theo quy tắc controlling, **settlement** = kết chuyển các giá trị cần xử lý từ cost object sang receiver.

**Điểm kiểm soát cuối cùng:** Một production order chỉ nên được xem là “đóng đầy đủ” khi **tiến độ và số lượng thực tế có bằng chứng**, **trạng thái kỹ thuật được xử lý theo quy tắc**, **mọi chi phí và nghĩa vụ liên quan đã được đối chiếu**, và **WIP/variance/settlement cùng trạng thái CLSD có dấu vết phê duyệt**. Không dùng riêng một trạng thái hoặc một tổng số tiền để thay thế việc kiểm chứng xuyên PP–MM–CO–FI.
