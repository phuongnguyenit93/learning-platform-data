# Chuẩn bị dữ liệu chủ đúng tổ chức, hiệu lực và trạng thái cần thiết

## 1. Vì sao kiểm thử nghiệp vụ phải bắt đầu từ dữ liệu chủ?

Trong SAP, một quy trình có thể được cấu hình đúng nhưng kiểm thử vẫn thất bại vì người kiểm thử chọn **material chỉ được mở cho plant khác**, **business partner chưa có vai trò cho purchasing organization**, **giá bán đã hết hiệu lực** hoặc **BOM chưa có giá trị sử dụng tại ngày sản xuất**. Nếu không phát hiện các điều kiện này, nhóm dự án dễ gán nhầm lỗi dữ liệu thành lỗi cấu hình hoặc lỗi chương trình.

Bài thuộc chương **Kiểm thử nghiệp vụ** của **SAP_FUNCTIONAL**, dịch vụ tập trung cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Mục tiêu là chuẩn bị **test data có thể dùng, lặp lại và truy vết**, phục vụ SIT (System Integration Testing), UAT (User Acceptance Testing), regression testing và kiểm chứng luồng liên phân hệ.

Sau bài học, người học có thể:

1. Xác định **khóa tổ chức** bắt buộc cho từng đối tượng dữ liệu chủ và từng kịch bản SAP.
2. Kiểm tra **ngày hiệu lực, kỳ kế toán, ngày nghiệp vụ và phiên bản** mà hệ thống thực sự dùng để chọn dữ liệu.
3. Phân biệt **trạng thái hoặc cờ chặn của dữ liệu chủ** với trạng thái giao dịch và quyền thao tác người dùng.
4. Xây bộ dữ liệu kiểm thử có **quan hệ khóa ngoại, đơn vị tính, giá, định mức và nguồn cung** nhất quán.
5. Thiết kế test dương và test âm để chứng minh lỗi phát sinh từ **master data, customizing, transaction data hay integration**.
6. Ghi nhận bằng chứng từ dữ liệu chủ đến tài liệu mua hàng, sản xuất, bán hàng, nhập/xuất kho và FI/CO.

**Phạm vi phiên bản:** Ví dụ sử dụng cách gọi nghiệp vụ quen thuộc trong SAP ERP/SAP S/4HANA. Giao dịch SAP GUI, app Fiori, khả năng sửa dữ liệu và logic xác định nguồn có thể khác theo release và deployment. Các mã và số tiền ở phần thực hành là **giả định học tập**, không xác nhận một cấu hình sản xuất thực tế.

## 2. Ba chiều kiểm soát: tổ chức, hiệu lực, trạng thái

Một đối tượng dữ liệu chủ chỉ được xem là **ready cho test case cụ thể** khi cả ba chiều đều phù hợp:

| Chiều | Câu hỏi phải trả lời | Ví dụ lỗi |
|---|---|---|
| **Tổ chức (organizational scope)** | Dữ liệu có tồn tại ở đúng company code, plant, purchasing organization, sales area hoặc valuation area của giao dịch không? | Material đã tạo ở plant 1000 nhưng đơn mua thuộc plant 2000; customer chưa được mở rộng sang sales area dùng cho đơn bán |
| **Hiệu lực (validity/effectivity)** | Master data, điều kiện giá, BOM, routing hoặc production version có hiệu lực ở **ngày hệ thống dùng để xác định** không? | Pricing condition hết hạn ngày 31/12; đơn bán ngày 02/01 không tìm thấy giá hợp lệ |
| **Trạng thái/khả dụng (status/availability)** | Có cờ khóa, deletion flag, release status, lifecycle state, hạn chế sử dụng hoặc điều kiện phê duyệt nào chặn giao dịch? | Material có plant-specific status cấm mua; supplier bị purchasing block; production version không được dùng |

Biểu diễn như một cổng kiểm:

~~~text
Ready(test case, date, org)
  = OrgMatches
  AND EffectiveForRelevantDate
  AND AllowedByStatusesAndControls
  AND RequiredDependenciesPresent
  AND ScenarioAssumptionsSatisfied
~~~

Biểu thức này là **quy tắc kiểm soát thiết kế test**, không phải hàm tiêu chuẩn của SAP. Một master record có thể READY cho kiểm thử **xem tồn kho** nhưng không READY cho kiểm thử **tạo purchase order**; trạng thái cần đánh giá theo **nghiệp vụ dự kiến**.

### 2.1. Không nhầm ba kiểu dữ liệu

| Kiểu | Ví dụ | Cách xử lý trong kiểm thử |
|---|---|---|
| **Customizing/organizational configuration** | Gán plant cho company code, gán sales organization/distribution channel với plant, account determination | Xác nhận môi trường đã cấu hình và vận chuyển thay đổi đúng; không tạo một material mới để che lỗi tổ chức |
| **Master/condition data** | Material, business partner, BOM, routing, purchasing info record, nguồn cung, giá SD, production version | Chuẩn bị record phù hợp; xác minh khóa tổ chức, hiệu lực, status và lịch sử thay đổi |
| **Transactional/operational data** | Stock, sales order, PO, inspection lot, planned order, production order, invoice, accounting document | Tạo theo kịch bản và kiểm chứng kết quả; tồn kho hoặc chứng từ đã post không được gọi nhầm là master data |

**Tồn kho 100 chiếc** không phải trạng thái của material master; nó là **dữ liệu vận hành**. **Production order REL/TECO** là trạng thái chứng từ sản xuất; nó khác **material status**. **Quyền người dùng** cũng là một điều kiện kiểm thử riêng; thiếu quyền không chứng minh material bị khóa.

## 3. Bản đồ tổ chức trước khi tạo dữ liệu

Một test end-to-end thường dùng đồng thời các cấu trúc:

| Phân hệ | Khóa tổ chức cần khóa cho bài test | Lưu ý liên kết |
|---|---|---|
| **FI/CO** | Company code, controlling area, fiscal period, ledger/currency, valuation area | Kỳ phải mở; account determination và đối tượng CO phải phù hợp với plant và nghiệp vụ |
| **MM Purchasing** | Purchasing organization, purchasing group, company code/plant theo cấu hình, storage location | Supplier phải có purchasing data ở đúng purchasing organization; nguồn mua được xác định theo điều kiện thực tế |
| **MM Inventory** | Plant, storage location, stock type, batch/special stock nếu có | Số lượng phải ở đúng vị trí và loại tồn phù hợp với mục đích sử dụng |
| **SD** | Sales organization + distribution channel + division (sales area), shipping point, delivering plant | Customer có sales-area data; material có sales views liên quan; quy tắc chọn plant/shipping phải khớp |
| **PP** | Plant, MRP area khi áp dụng, work center, production version và production scheduling context | BOM/routing và version phải hợp lệ cho plant, ngày và số lượng |
| **QM** | Plant, inspection type, inspection plan, sampling/usage decision configuration nếu dùng | Kích hoạt QM có thể khiến thành phẩm đi vào quality inspection stock và chưa sẵn sàng giao |
| **Warehouse/EWM** | Warehouse number, storage type/bin, HU/stock type mapping nếu có | Tồn kho và warehouse task phải ở đúng trạng thái trước khi soạn và xuất hàng |

### 3.1. Khóa của một test case phải rõ

Ví dụ một test case có thể được định danh bằng:

~~~text
Case ID      = E2E-001
Company code = VN01
Plant        = 1000
Purch. org   = P100
Sales area   = S100 / 10 / 00
RM storage   = RM01
FG storage   = FG01
Posting date = 2027-01-15
~~~

Mã tổ chức là **giả định trong dữ liệu học tập**, không phải mã chuẩn của mọi SAP. Các quan hệ **plant ↔ company code**, **purchasing organization ↔ plant**, **sales area ↔ delivering plant**, **shipping point determination** phải đã được cấu hình đúng cho môi trường thử nghiệm. Một số quan hệ là cấu hình hệ thống, không thể khắc phục bằng cách thay dữ liệu chủ.

### 3.2. Phạm vi phải nhất quán tới cấp dữ liệu điều kiện

Không chỉ ghi “material FG-310 thuộc VN01”. Cần biết:

- **Plant view:** FG-310 có view MRP, work scheduling, purchasing hoặc QM ở plant 1000 chưa?
- **Sales view:** FG-310 có dữ liệu cần thiết cho sales organization S100 và distribution channel 10 chưa?
- **Valuation view:** giá và valuation class có đúng valuation area 1000 không?
- **BP/customer:** sold-to, ship-to, bill-to, payer có sales area phù hợp và các partner functions được xác định hợp lệ không?
- **BP/supplier:** purchasing data có ở P100, company-code data có ở VN01 khi cần không?
- **Condition records:** giá mua, giá bán, thuế và điều kiện vận chuyển có khớp khóa của giao dịch, đúng thời điểm không?

**Material code giống nhau không chứng minh các view đã có ở mọi plant/sales organization**. Tương tự, một business partner có general data không đồng nghĩa đã sẵn sàng đóng vai **supplier** hoặc **customer** cho một tổ chức cụ thể.

## 4. Bảng phụ thuộc dữ liệu chủ theo chuỗi nghiệp vụ

| Quy trình muốn kiểm thử | Dữ liệu chủ/điều kiện cần có | Phụ thuộc dễ bị bỏ sót |
|---|---|---|
| **P2P – mua hàng và hạch toán hóa đơn** | Supplier BP với vai trò mua hàng/kế toán; material purchasing/valuation views; PO price/source khi cần; tax và payment data | Supplier mở tại purchasing org nhưng thiếu company-code data; source list bị yêu cầu mà không có nguồn hợp lệ |
| **Stock management – nhận và cấp vật tư** | Material IM/valuation view, UoM, batch/serial profile nếu áp dụng, plant/sloc | Sai loại tồn: QI hoặc blocked stock không khả dụng cho xuất thông thường |
| **PP – MRP và lệnh sản xuất** | FG và linh kiện có MRP/work scheduling views; BOM; routing/work center; production version khi cần; procurement type/lead time | BOM còn hiệu lực nhưng production version sai khoảng lot size; linh kiện bị plant material status chặn |
| **QM – kiểm định thành phẩm** | Inspection type và inspection plan/characteristics phù hợp, batch/lot và UD codes theo quy trình | GR vào quality stock, chưa có usage decision/stock posting nên không thể PGI như test không QM |
| **O2C – tạo order, giao và xuất hóa đơn** | Customer BP sales/company-code views; material sales views; pricing; plant, shipping, item/schedule-line/tax determination | Customer có general role nhưng thiếu sales area; giá condition hết hạn; material bị sales block |
| **FI/CO – truy bút toán** | Valuation class, account determination, standard cost/MAP, cost center/work center activity rates nếu dùng, currency | Giá xuất/nhập đúng số lượng nhưng sai tiền vì price unit, valuation area hoặc kỳ giá |

~~~mermaid
flowchart TD
    A["Chọn kịch bản và khóa tổ chức"] --> B["Kiểm tra cấu hình tổ chức"]
    B --> C["Chuẩn bị master data + conditions"]
    C --> D["Kiểm tra validity / trạng thái / UoM"]
    D --> E{"Có đủ phụ thuộc?"}
    E -->|Không| F["Ghi thiếu dữ liệu, giao owner bổ sung"]
    F --> C
    E -->|Có| G["Tạo tồn/chứng từ nguồn test"]
    G --> H["Chạy P2P / PP / O2C"]
    H --> I["Đối chiếu MM–SD–PP–FI/CO"]
    I --> J["Lưu evidence, reset/reuse có kiểm soát"]
~~~

## 5. Kiểm soát ngày hiệu lực: ngày nào mới là ngày cần so?

Không phải mọi record đều có một cặp **Valid from–Valid to** giống nhau. Tùy loại dữ liệu, hệ thống dùng ngày của BOM, routing, production version, pricing condition, purchasing source, material status hoặc giá đã cập nhật. Cần xác định đúng **ngày được chức năng chọn dữ liệu sử dụng**, không mặc định tất cả dựa vào posting date.

| Dữ liệu | Cơ chế thời gian thường gặp | Test boundary cần có |
|---|---|---|
| **SD pricing condition** | Valid-from/valid-to của condition record; ngày pricing có thể do document/pricing date configuration quyết định | Ngày trước hiệu lực, ngày bắt đầu, ngày cuối, ngày kế tiếp sau hết hạn |
| **Purchasing conditions / source list** | Khoảng hiệu lực của điều kiện giá hoặc nguồn được phép; cách xác định nguồn theo cấu hình | Source/price hợp lệ tại ngày PO/source determination; ngày ngoài khoảng |
| **BOM và routing** | Effectivity/valid-from, change number khi dùng engineering change management, plant/usage/alternative | Ngày sản xuất nằm trước/sau thay đổi định mức; chọn đúng alternative |
| **Production version** | Khoảng thời gian và **lot-size range**, liên kết phương án BOM/routing | Ngày hợp lệ nhưng số lượng nằm ngoài lot range; hoặc ngược lại |
| **Material status** | Cross-plant/plant-specific status và, khi được dùng, ngày status bắt đầu hiệu lực | Trước ngày chặn còn xử lý; sau ngày chặn giao dịch thuộc loại bị hạn chế |
| **Accounting/costing** | Kỳ có thể post; standard price/cost estimate release; exchange rate date khi có ngoại tệ | Ngày hạch toán thuộc kỳ mở; giá/tỷ giá chọn theo ngày và kỳ đúng |
| **BP và các trạng thái chặn** | Vai trò/khóa tổ chức, block flags, hiệu lực chỉ ở các đối tượng hỗ trợ | Không giả định mọi BP role/block đều có valid-from/to ở cùng một màn hình |

### 5.1. Lỗi kiểm thử thường xuất phát từ ngày nguồn

Giả sử pricing condition **PR-T01** của FG-310 có hiệu lực từ **01/01/2027 đến 31/03/2027**, giá **250.000 VND/EA**. Trong thiết kế test đã xác nhận **pricing date = 15/01/2027** cho sales order:

~~~text
Pricing date = 15/01/2027 → nằm trong khoảng → kỳ vọng tìm PR-T01
Pricing date = 31/03/2027 → vẫn trong khoảng → kỳ vọng hợp lệ
Pricing date = 01/04/2027 → ngoài khoảng → không được chọn PR-T01
~~~

**Không kết luận chắc chắn sales order bị lỗi tại 01/04**: hệ thống có thể tìm **condition record khác** hoặc cho phép quy trình giá khác. Expected result phải nêu chính xác: *PR-T01 không còn hiệu lực; nếu không có nguồn giá thay thế và configuration yêu cầu điều kiện bắt buộc, phải có exception phù hợp*.

### 5.2. Kiểm tra hai loại ràng buộc của production version

Production version **PV01** dùng BOM/routing hợp lệ trong khoảng **01/01/2027–31/12/2027** và lot-size range **1–50 EA** (giả định). Kịch bản sản xuất **20 EA** ngày 15/01/2027 là hợp lệ theo dữ liệu đã cung cấp. Kịch bản **80 EA** cùng ngày **không đủ điều kiện chọn PV01 theo lot range**; cần phương án hợp lệ khác hoặc expected rejection, không kéo dài ngày hiệu lực để giải quyết sai số lượng.

### 5.3. Quản lý nhiều phiên bản cấu trúc

Với BOM, routing hoặc vật tư có thay đổi kỹ thuật, ghi:

- BOM usage, alternative, item và số lượng từng thành phần.
- Valid-from/change number của cấu trúc nếu hệ thống sử dụng.
- Routing group/counter, work center, operation và ngày hợp lệ.
- Production version được phép chọn trong kỳ và khoảng lô.

Một test cần chạy **cấu trúc cũ** và **cấu trúc mới** khi kiểm chứng thay đổi engineering. Nếu dùng dữ liệu sau thay đổi để chạy lại chứng từ lịch sử, kết quả có thể khác dù chương trình đúng; test evidence phải lưu cấu trúc/phiên bản thực tế tại thời điểm chạy.

## 6. Kiểm soát trạng thái: dữ liệu “có tồn tại” vẫn có thể không sử dụng được

| Đối tượng | Trạng thái/cờ cần kiểm tra | Tác động có thể thấy |
|---|---|---|
| **Material** | Cross-plant hoặc plant-specific material status, deletion flag, purchasing/sales-related status, batch status nếu dùng | Chặn mua, bán, sản xuất, MRP hoặc cảnh báo tùy cấu hình trạng thái |
| **Supplier BP** | Purchasing block, posting block, deletion/block flags, purchasing role, company-code role | Không tạo PO hoặc không hạch toán invoice theo phạm vi bị khóa |
| **Customer BP** | Order/delivery/billing block, posting block, sales-area extension, partner determination | Không thể tạo/giao/billing theo hoạt động bị chặn |
| **BOM/routing/production version** | Validity, usage, status/release indicators và consistency; lot-size range | Không chọn được phương án sản xuất hoặc chọn khác mong đợi |
| **Purchasing source / source list** | Validity, source blocked/fixed, source determination và source-list requirement nếu thiết lập | Không tìm ra nguồn mua hợp lệ hoặc chọn nguồn sai |
| **Pricing/condition record** | Còn hiệu lực, key combination đúng, release/approval nếu có | Missing price, giá từ nguồn khác hoặc giá sai |
| **Quality master / batch** | Inspection type, inspection plan release/validity, batch status | GR vào QI, chặn xuất hàng; cần UD/release theo quy trình |

**Không gán một ý nghĩa tuyệt đối cho tên material status**. Cùng một mã trạng thái có thể được customizing để cảnh báo ở một loại giao dịch và chặn ở loại khác. Test phải ghi rõ **mã, plant, hành động cụ thể và expected message/behavior**.

### 6.1. Trạng thái dữ liệu chủ khác trạng thái chứng từ

- **Master data status:** material bị chặn mua ở plant; supplier bị chặn; production version không được phép dùng.
- **Document status:** PO chưa được phê duyệt; production order chưa release hoặc đã TECO; delivery chưa PGI; invoice đang blocked.
- **Stock status:** hàng ở unrestricted, quality inspection hoặc blocked stock.
- **Authorization:** người kiểm thử chưa được phân quyền cho transaction/app hoặc organization.

Nếu PO không thể post GR, cần kiểm tra cả **PO approval/release status**, **material**, **plant**, **quantity tolerance**, **kỳ hạch toán** và **quyền user**. Không kết luận là do supplier master chỉ vì thông báo xuất hiện trong quy trình mua hàng.

## 7. Bộ dữ liệu mẫu xuyên suốt: mua hàng → sản xuất → bán hàng

Tạo một test case **E2E-001** với dữ kiện **giả định**, để người học nhìn thấy nhu cầu về tổ chức, ngày và trạng thái cùng các hệ quả liên phân hệ. Ngày nghiệp vụ chính: **15/01/2027**. Các hoạt động phát sinh theo thứ tự, tất cả chứng từ được post thành công trong cùng kỳ và cùng tiền tệ **VND**. Giả định không tính thuế, vận chuyển, chiết khấu, hao hụt, chênh giá, ngoại tệ, serial/batch, hàng ký gửi hoặc quy trình QM; các điều kiện đó phải được bổ sung bằng dữ liệu riêng nếu kiểm thử thật.

### 7.1. Tổ chức và đối tác

| Dữ liệu | Giá trị giả định | Điều kiện sẵn sàng |
|---|---|---|
| Company code | **VN01** | Đã thiết lập currency VND, kỳ FI/MM mở, chart/account determination phù hợp |
| Plant | **1000** | Gán VN01, cho phép MM và PP, thuộc luồng giao hàng SD |
| Storage location nguyên vật liệu | **RM01** | Được phép nhận hàng và xuất vật tư cho sản xuất |
| Storage location thành phẩm | **FG01** | Được phép nhập thành phẩm và pick/deliver |
| Purchasing organization | **P100** | Có quan hệ tổ chức hợp lệ với plant 1000 và supplier |
| Sales area | **S100 / 10 / 00** | Sales org, distribution channel, division và delivering plant/shipping point đã cấu hình |
| Supplier | **SUP-01** | BP có company-code data cho VN01 và purchasing data cho P100, không bị chặn |
| Customer | **CUS-01** | BP có sales-area data cho S100/10/00 và vai trò liên quan sold-to/ship-to/bill-to/payer hợp lệ, không bị chặn |

Vai trò **Business Partner** trong S/4HANA có thể gồm **FLVN00/FLVN01** cho supplier company code/purchasing và **FLCU00/FLCU01** cho customer company code/sales area. Việc tồn tại role không đủ: cần kiểm tra dữ liệu tổ chức liên quan và mapping trong hệ thống đang dùng. Các role cụ thể tùy sản phẩm/release và cách tích hợp.

### 7.2. Material, số lượng và định mức

| Thuộc tính | RM-210: nguyên vật liệu | FG-310: thành phẩm |
|---|---|---|
| Plant | 1000 | 1000 |
| Base UoM | EA | EA |
| Procurement type | Mua ngoài | Sản xuất trong nhà máy |
| Material status | Cho phép mua và xuất dùng | Cho phép lập kế hoạch, sản xuất, bán và giao |
| Views quan trọng | Purchasing, MRP, accounting/valuation, storage | MRP, work scheduling, costing, accounting/valuation, sales |
| Giá/định giá giả định | **50.000 VND/EA** cho giao dịch mua, không có chênh giá | **Standard price S = 150.000 VND/EA**, đã có giá hợp lệ |
| Stock đầu tình huống | **0 EA** | **0 EA** |

Giả sử BOM của **FG-310** tại plant 1000, hiệu lực ngày 15/01/2027:

| Thành phẩm | Linh kiện | Định mức | Tính cho 20 FG |
|---|---|---|---:|
| FG-310 | RM-210 | **2 EA RM / 1 EA FG** | **40 EA RM** |

Routing/work center và **production version PV01** hợp lệ cho ngày 15/01/2027 và **lot size 20 EA**. Giả định chi phí hoạt động và chi phí chung đã ghi nhận cho production order là **1.000.000 VND**; tổng chi phí sản xuất dự kiến: **40 × 50.000 + 1.000.000 = 3.000.000 VND**, đúng bằng **20 × standard price 150.000**. Đây chỉ là giả định để đối chiếu số, không tự bảo đảm variance bằng 0 trong hệ thống có quy tắc phân bổ thực tế khác.

Điều kiện bán hàng **PR-T01** áp cho CUS-01, FG-310, sales area S100/10/00: **250.000 VND/EA**, hiệu lực **01/01/2027–31/03/2027**, với ngày pricing của test là **15/01/2027**.

### 7.3. Luồng nghiệp vụ và kết quả kỳ vọng

~~~mermaid
flowchart TD
    A["Supplier BP SUP-01 + material RM-210 + source/price"] --> B["PO 60 RM"]
    B --> C["GR 101: RM +60 EA, +3 triệu VND"]
    C --> D["Supplier invoice: đối chiếu WRX, AP"]
    E["FG-310 + BOM + routing + PV01"] --> F["Production order 20 FG"]
    C --> F
    F --> G["GI 261: RM -40 EA, -2 triệu VND"]
    G --> H["Hoạt động/chi phí: +1 triệu VND vào order"]
    H --> I["GR 101 từ order: FG +20 EA, +3 triệu VND"]
    I --> J["Customer BP + sales area + pricing PR-T01"]
    J --> K["Sales order + delivery 15 FG"]
    K --> L["PGI 601: FG -15 EA, -2,25 triệu VND"]
    L --> M["Billing: doanh thu 3,75 triệu VND chưa xét thuế"]
    M --> N["Đối chiếu MM, SD, PP, AP/AR, FI/CO"]
~~~

| Bước | Chứng từ/nghiệp vụ được kiểm thử | Số lượng cuối liên quan | Giá trị minh họa |
|---|---|---|---:|
| 1 | **PO 60 EA RM-210**, giá 50.000/EA | Chưa có stock từ PO | PO net **3.000.000 VND** |
| 2 | **GR 101 từ PO 60 EA** vào RM01 | RM = **60 EA** | Tồn RM +3.000.000; đối ứng GR/IR theo cấu hình |
| 3 | **Supplier invoice** cho đủ 60 EA, giá đúng PO | RM vẫn **60 EA** | AP 3.000.000; WRX được đối ứng theo giả định, chưa tính thuế |
| 4 | **Production order 20 EA FG** | Chưa GR FG | BOM yêu cầu **40 EA RM** |
| 5 | **GI 261: 40 EA RM** | RM còn **20 EA** | Tồn RM −2.000.000; chi phí lệnh tăng 2.000.000 |
| 6 | **Ghi chi phí hoạt động/chi phí chung** | Không đổi quantity | Chi phí lệnh tăng thêm 1.000.000 |
| 7 | **GR 101 từ production order 20 EA FG** vào FG01 | FG = **20 EA** | Tồn FG +3.000.000; credit lệnh theo giá GR |
| 8 | **Sales order 15 EA và delivery** | FG vẫn 20 trước PGI | Order net 15 × 250.000 = **3.750.000 VND** |
| 9 | **PGI 601: 15 EA FG** | FG còn **5 EA** | Tồn FG −2.250.000; COGS +2.250.000 theo giả định |
| 10 | **Billing** cho 15 EA | FG vẫn 5 | Doanh thu chưa xét thuế 3.750.000, AR theo dữ kiện test |

Kiểm tra tổng hợp sau tất cả các bước:

~~~text
RM quantity cuối    = 0 + 60 - 40 = 20 EA
RM value cuối       = 20 x 50.000 = 1.000.000 VND

FG quantity cuối    = 0 + 20 - 15 = 5 EA
FG value cuối       = 5 x 150.000 = 750.000 VND

Tổng stock cuối     = 1.000.000 + 750.000 = 1.750.000 VND
PO net              = 60 x 50.000 = 3.000.000 VND
Sales order net     = 15 x 250.000 = 3.750.000 VND
COGS của PGI        = 15 x 150.000 = 2.250.000 VND
Lãi gộp minh họa    = 3.750.000 - 2.250.000 = 1.500.000 VND
~~~

Các số tính trên chưa bao gồm thuế, thanh toán, phân bổ cuối kỳ, biến động giá và chứng từ khác. Trong UAT thực tế, **thuế và tài khoản phải thu/phải trả** cần được cấu hình và kiểm thử theo chính sách đã duyệt; ví dụ này chỉ nhằm chứng minh **dữ liệu chủ hợp lệ dẫn đến luồng chứng từ và giá trị có thể dự báo**.

### 7.4. Chỉ một view sai có thể làm đứt cả chuỗi

- **SUP-01 thiếu purchasing role P100:** có thể không chọn được supplier hoặc tạo PO đúng yêu cầu; GR, sản xuất và bán hàng phía sau không chạy như dự định.
- **FG-310 thiếu work scheduling/production version:** có thể không tạo/chuyển lệnh sản xuất hoặc chọn BOM/routing theo logic mong muốn.
- **RM-210 có plant status chặn xuất:** GI 261 thất bại hoặc cảnh báo theo cấu hình dù RM còn 60 EA.
- **CUS-01 chưa mở sales area S100/10/00:** Sales order không dùng được dữ liệu customer cần thiết.
- **PR-T01 hết hạn:** sales order có thể không tìm được giá kỳ vọng, gây lệch doanh thu billing.
- **GR FG đi vào QI stock do inspection type:** PGI cho 15 EA từ unrestricted có thể chưa thực hiện; cần thêm **usage decision/stock posting** và kịch bản QM riêng.

Với mỗi triệu chứng, người kiểm thử phải ghi **lý do quan sát được trong hệ thống** thay vì tự đặt một thông báo lỗi hoặc t-code sẽ luôn xảy ra.

## 8. Chuẩn bị và gắn nhãn bộ dữ liệu test

### 8.1. Mẫu test data manifest

Lưu một bản kiểm kê dữ liệu **trước khi chạy** cho mỗi case hoặc nhóm case:

| Field | Ví dụ | Ý nghĩa |
|---|---|---|
| **Test case / scenario ID** | E2E-001 | Nối dữ liệu với requirement và test evidence |
| **Environment/client** | QA-100 (giả định) | Tránh dùng sai dữ liệu ở DEV/QA/UAT |
| **Owner và data steward** | MM Lead, SD Lead, FI Lead | Có người chịu trách nhiệm master liên phân hệ |
| **Company code / plant / sales area / purch. org** | VN01 / 1000 / S100-10-00 / P100 | Khóa tổ chức |
| **Master objects** | SUP-01, CUS-01, RM-210, FG-310, BOM, PV01, PR-T01 | Danh sách record và các liên kết |
| **Reference date/cutoff** | 15/01/2027 | Ngày test; ghi thêm pricing, BOM, posting dates khi khác |
| **Effective ranges / status** | PR-T01 01/01–31/03; PV01 trong khoảng, lot 1–50 | Bằng chứng hiệu lực và khả dụng |
| **UoM / currency / price** | EA / VND / RM 50k, FG 150k, bán 250k | Nguồn kỳ vọng tính toán |
| **Dependencies / source document IDs** | PO, production order, delivery, billing sẽ tạo | Truy vết chuỗi chứng từ |
| **Readiness / approval** | Proposed → Checked → Ready → Used → Retired | **Trạng thái quản trị dữ liệu test**, không phải status tiêu chuẩn của SAP |

Các ID như **QA-100** là nhãn minh họa. Bộ dữ liệu phải dùng mã có thể kiểm chứng trong môi trường thật, tránh trùng material/BP khác và tránh sửa dữ liệu dùng chung làm phá test của nhóm khác.

### 8.2. Dữ liệu dùng chung và dữ liệu riêng

**Dữ liệu dùng chung** như company code, plant, account determination, chart of accounts, tax procedure và master material cốt lõi thường phải qua chủ sở hữu chức năng. **Dữ liệu theo case** như PO, sales order, batch, lot, production order và initial stock có thể được thiết kế riêng để bảo đảm chạy lại được. Tùy mô hình vận hành, có thể dùng **bộ mã riêng theo test run**, sandbox client hoặc quy trình làm sạch có kiểm soát.

Không tự xóa chứng từ đã post chỉ vì muốn “reset test”: SAP thường yêu cầu **reversal/cancellation có tham chiếu** và các điều kiện kỳ, quyền phù hợp. Nếu đã có tài liệu FI/MM, khi chạy lại cần dùng **dữ liệu hoặc mã chứng từ mới** hoặc quy trình đảo được duyệt, không ghi chồng lên kết quả trước.

### 8.3. Checklist readiness trước khi bấm chạy

| Câu kiểm | Bằng chứng cần có | Pass khi |
|---|---|---|
| Org scope đúng? | Org assignment, master views, BP roles | Giao dịch nhận đúng plant, sales/purchasing organization và company code |
| Validity đúng? | Condition validity, BOM/routing/PV effectivity | Record được chọn đúng tại ngày được chức năng dùng |
| Status cho phép? | Material/BP status, release/blocks | Không có hạn chế ngoài phạm vi dự kiến của test dương |
| Dữ liệu liên kết đầy đủ? | Source, BOM/routing/PV, pricing, partner functions | Không có key/reference bị trống hoặc sai |
| Đơn vị/giá đúng? | UoM, conversion, valuation, price control | Tính toán quantity/value nhất quán |
| Transaction prerequisites có đủ? | Opening stock, kỳ mở, document statuses, user access | Có thể chạy bước đầu mà không phải thêm dữ liệu ngẫu nhiên giữa test |
| Expected results rõ? | Test script và baseline số | Biết kiểm chứng chứng từ, stock và FI/CO sau từng bước |

## 9. Thiết kế positive, negative và boundary test

| Case | Thay đổi có kiểm soát | Kỳ vọng cần xác minh |
|---|---|---|
| **P01 – hợp lệ** | E2E-001 đầy đủ org/validity/status | Chạy chuỗi chứng từ; stock RM 20, FG 5; đối chiếu giá trị theo giả định |
| **N01 – sai plant** | Dùng FG-310 chưa được extend đến plant 2000, trong một case riêng | Giao dịch tại plant 2000 không được xử lý như material đã sẵn sàng; lỗi/vị trí kiểm soát theo hệ thống |
| **N02 – thiếu BP sales area** | Customer thử nghiệm chưa có sales data ở S100/10/00 | Tạo order bị chặn hoặc thiếu dữ liệu theo quy tắc; xác định tại BP master |
| **N03 – pricing hết hạn** | Đặt pricing date 01/04/2027, không tạo price source thay thế | PR-T01 không còn được chọn; exception nếu hệ thống yêu cầu điều kiện này |
| **N04 – PV ngoài lot-size range** | Sản xuất 80 EA trong khi PV01 chỉ 1–50 | PV01 không đủ điều kiện; kiểm tra quyết định chọn PV khác hoặc lỗi theo thiết lập |
| **N05 – material blocked** | Dùng một RM thử nghiệm có status chặn purchase/issue theo config | Nghiệp vụ chịu chặn phải có message/behavior đúng, không ảnh hưởng dữ liệu gốc của P01 |
| **N06 – wrong UoM** | Mua bằng BOX nhưng conversion khác EA dự kiến | Tính quantity và FI value phải theo conversion đã duyệt; phát hiện sai data UoM |
| **N07 – stock QI** | Kích hoạt inspection type trên FG test riêng, GR vào QI | Sau GR chưa mặc định sẵn cho PGI; thực hiện QM UD và stock posting theo quy trình nếu cần |
| **B01 – ngày đầu hiệu lực** | Pricing date 01/01/2027 | Record PR-T01 được xét hợp lệ nếu khóa khác cũng phù hợp |
| **B02 – ngày hết hiệu lực** | Pricing date 31/03/2027 | Record còn trong khoảng (giả định ngày cuối được bao gồm) |
| **B03 – ngày sau hiệu lực** | Pricing date 01/04/2027 | PR-T01 hết hiệu lực; không tự fallback sang chính record |

**Test âm không nên làm hỏng test dương**: dùng bản ghi test riêng hoặc môi trường/cấu hình cô lập, ghi rõ thay đổi và phương án phục hồi. Khi chuẩn bị test suite, chạy P01 và từng N-case với đầu vào và ảnh chụp riêng; không cộng số liệu của các case độc lập thành một công thức tồn cuối.

### 9.1. Phân biệt “fail expected” với “test fail”

Ở **negative test**, hệ thống **từ chối đúng** một giao dịch có dữ liệu chủ không hợp lệ là **PASS về kiểm soát**, miễn expected result và điều kiện test đã ghi rõ. Nếu hệ thống cho qua dù chính sách/cấu hình yêu cầu chặn, mới ghi defect. Không dùng tỷ lệ số bước giao dịch thành công làm một KPI duy nhất của bộ negative tests.

## 10. Quy trình xác minh trên SAP và bằng chứng cần lưu

### Bước 1. Đọc dữ liệu tổ chức và material

Trong hệ thống dùng SAP GUI, có thể xem:

- **MM03:** material master tại plant và các view mua/bán/MRP/valuation/status.
- **BP:** business partner roles và dữ liệu theo company code, sales area, purchasing organization.
- **CS03:** BOM có hiệu lực, item quantity/usage/alternative.
- **CA03:** routing và work center/operations.
- **C223** hoặc ứng dụng phù hợp: production version theo plant, ngày và lot size nếu hệ thống sử dụng.

Đây là **điểm tra cứu tham khảo**, không bảo đảm tên transaction hoặc trường hiển thị giống nhau ở SAP S/4HANA Cloud Public Edition. Với từng màn hình, ghi **organization level** đang chọn; một ảnh chụp MM03 ở plant 1000 không đủ làm bằng chứng cho plant 2000.

### Bước 2. Kiểm tra condition và sourcing

Đối với SD, kiểm tra **condition records**, key combination, pricing date, access sequence/condition technique theo cấu hình; các giao dịch tham khảo có thể bao gồm **VK13** khi dùng condition maintenance cổ điển. Đối với MM Purchasing, kiểm tra purchasing info record, source list và validity/blocked source khi liên quan; **ME13/ME03** là ví dụ giao dịch hiển thị trong các hệ thống phù hợp.

Không tự kết luận **source list là bắt buộc cho mọi vật tư**: chỉ kiểm tra yêu cầu nguồn theo **source-list requirement, procurement logic và quy trình doanh nghiệp**. Tương tự, không đảm bảo một purchase info record tự tạo giá cho mọi PO nếu không có điều kiện giá hoặc cơ chế chọn phù hợp.

### Bước 3. Chụp trạng thái và ngày điều kiện

Ghi **status thực tế** trước chạy: cross-plant/plant material status, vendor/customer block, production version validity, inspection plan status, price condition validity và giá. Lưu cả **ngày hệ thống sẽ xét**: pricing date, BOM explosion/production date, purchasing date và posting date.

Những cờ như **deletion flag** có thể chỉ cảnh báo hoặc cản nghiệp vụ theo cấu hình. Kết luận về khả năng dùng master phải dựa trên **hành động test và behavior thực tế**, không chỉ nhìn một ký hiệu.

### Bước 4. Thực hiện chứng từ theo thứ tự phụ thuộc

Với E2E-001, có thể quan sát các giao dịch/ứng dụng:

1. **ME21N hoặc Create Purchase Order**: PO 60 RM.
2. **MIGO hoặc Post Goods Movement**: GR 101 từ PO.
3. **MIRO hoặc Create Supplier Invoice**: invoice 60 RM.
4. **CO01/CO02** hoặc ứng dụng production order phù hợp: lệnh 20 FG; kiểm tra BOM/components.
5. **GI 261 / confirmation / GR 101 từ production order** theo quy trình PP được triển khai.
6. **VA01** hoặc ứng dụng sales order, **delivery/picking/PGI**, **billing**: bán 15 FG.

Không cần dùng đúng transaction list nếu hệ thống khác phiên bản; **mục tiêu là đường chứng từ hợp lệ và trạng thái từng bước**. Khi có EWM, PP/DS, ATP, QM hoặc workflow phê duyệt, thêm bước tương ứng và điều chỉnh expected results theo scenario đã duyệt.

### Bước 5. Đối chiếu số lượng và bút toán FI/CO

| Nguồn kiểm tra | Cần đối chiếu | Bằng chứng |
|---|---|---|
| **MM stock/material docs** | RM 60 sau GR, RM 20 sau GI; FG 20 sau GR, FG 5 sau PGI | Material document, movement type 101/261/601, MMBE/stock overview |
| **MM invoice/PO** | PO quantity 60, invoice 60, WRX/GRIR theo cấu hình | PO history, invoice document và FI journal |
| **PP/CO** | Production order 20 FG, BOM 40 RM, chi phí order và giá trị GR | Order details, GI, confirmations, order cost line items |
| **SD** | Sales order/delivery/billing 15 FG ở sales area đã chọn, pricing condition hợp lệ | Sales documents, pricing analysis và document flow |
| **FI** | Inventory/GRIR/AP/AR/COGS/revenue đúng theo chứng từ đã post, VND | Accounting document theo company code và posting date |

Trong ví dụ, khi cost estimate/activities được ghi như giả định, sau GR giá trị order có thể được đối chiếu bằng **2 triệu nguyên vật liệu + 1 triệu hoạt động/chi phí chung − 3 triệu FG receipt = 0 triệu** trước các khoản khác. **Đây là phép kiểm minh họa**, không đảm bảo mọi production order thực có số dư zero hoặc không phát sinh WIP/variance/settlement.

### Bước 6. Lưu expected vs actual

Mỗi bước nên có: **Test ID, requirement, test data ID, transaction/app, người chạy, thời điểm, ngày hạch toán, actual document ID, expected result, actual result, status, ảnh/log và defect ID nếu lệch**. Lưu phiên bản master data hoặc evidence về tổ chức/trạng thái khi chạy, vì điều kiện có thể bị người khác thay đổi sau đó.

## 11. Tìm nguyên nhân lỗi đúng tầng

| Triệu chứng | Phần cần kiểm tra trước | Tránh cách xử lý |
|---|---|---|
| PO không tạo được dù supplier có BP number | Purchasing role, company-code data, purchasing block, P100/plant mapping | Đổi supplier ngẫu nhiên chỉ để PO đi qua |
| Sales order không lấy đúng giá 250.000 | Sales area, customer/material pricing keys, pricing date, validity, condition exclusion | Nhập giá thủ công mà không ghi nhận defect nguyên nhân |
| MRP không ra proposed supply hoặc chọn sai source | Material MRP view, procurement type, source/lot size, stock, ngày, status | Tự tạo lệnh bằng tay rồi kết luận MRP đúng |
| Production order chọn BOM cũ | BOM/routing effectivity, PV alternative, change number và ngày explosion | Sửa định mức hiện tại để ép chứng từ lịch sử |
| GI 261 bị chặn dù còn tồn | Stock type, batch/restriction, plant material status, reservation/order status, authorization | Tăng số lượng tồn bằng adjustment không có nguồn |
| GR thành phẩm đã post nhưng SD chưa PGI | GR vào QI/blocked, inspection lot/UD, batch status, storage location, shipping determination | Post thêm 101 làm tăng tồn trùng |
| Bút toán FI không đúng giá trị mong đợi | Price control, valuation class, price unit, account determination, currency, effective price | Đổi standard price trực tiếp giữa test để khớp số |
| Một test pass hôm qua, fail hôm nay | Condition expired, block được bật, master views đổi, stock đã dùng, kỳ bị đóng | Kết luận chương trình hồi quy lỗi khi chưa so baseline |
| Giao dịch fail chỉ với một user | Authorization, organizational restrictions, workflow role | Gắn luôn lỗi cho material master |
| Test âm đáng lẽ bị chặn lại đi qua | Status customizing, phạm vi/plant của block, transaction variant, effective date | Chỉ nhìn tên status mà coi đã kiểm tra thành công |

**Phương pháp phân loại defect:** tách **(a) master-data defect**, **(b) customizing gap**, **(c) transaction/precondition defect**, **(d) integration failure**, **(e) authorization/test-script issue**, **(f) genuine product/program defect**. Mỗi kết luận phải có bằng chứng màn hình, dữ liệu ngày hiệu lực và reference, thay vì chỉ một câu “SAP không chạy”.

## 12. Trường hợp đặc biệt khi test nhiều module hoặc nhiều đội

### 12.1. Dữ liệu thay đổi giữa các lượt SIT/UAT

Material price, BP block hoặc sales condition có thể được sửa bởi nhóm khác. Vì thế:

- Lưu **baseline** về record, key organization, validity/status và giá trước mỗi run.
- Ghi **run ID + data owner + timestamp**; khi có sai lệch, so baseline với giá trị hiện hành.
- Cô lập negative tests dùng bản ghi riêng; nếu phải đổi data chung, có quy trình phê duyệt và phục hồi.
- Nếu cần reproducibility cao, chuẩn bị **data provisioning procedure** để tạo lại các đối tượng cần thiết qua phương thức được dự án hỗ trợ, không sửa trực tiếp bảng SAP.

### 12.2. Thiếu dữ liệu từ phân hệ khác

SD có thể đã tạo customer nhưng không có dữ liệu FI company code cần thiết; MM tạo material nhưng PP thiếu routing; PP đã GR FG nhưng QM giữ hàng tại QI; FI account mapping làm bút toán chưa đạt expected. Vì vậy **test data readiness là hoạt động liên chức năng**, cần owner của BP, material, pricing, sourcing, PP, QM, FI tham gia.

### 12.3. Dữ liệu sản xuất và quyền riêng tư

Khi cần dữ liệu gần thực tế để UAT, ưu tiên **synthetic hoặc dữ liệu đã được ẩn danh theo chính sách**, tránh sao chép thông tin cá nhân, tài khoản ngân hàng, mã thuế và thông tin thương mại nhạy cảm từ production vào QA khi chưa được phép. Đồng thời phải giữ được cấu trúc mối quan hệ, lượng và logic nghiệp vụ cần kiểm chứng.

### 12.4. Dữ liệu đã post không thể “làm mới” bằng cách xóa

Khi GR, GI, billing hoặc FI đã post, sử dụng **reversal/cancellation hợp lệ** nếu cần theo quy trình và điều kiện kỳ. Nếu không thể đảo hoặc không nên ảnh hưởng môi trường chung, tạo case mới với mã chứng từ khác và ghi trạng thái test trước. Tránh tự sửa trực tiếp database SAP hoặc xóa material document để làm sạch lịch sử.

## 13. Bài thực hành: phân biệt lỗi tổ chức, hiệu lực và trạng thái

### Đề bài

Một dự án SAP dùng **company code VN02**, **plant 2000**, **purchasing organization P200**, **sales area S200/20/00**. Kỳ FI/MM đang mở. Nhóm UAT có:

- **Material RM-500:** base UoM EA, procurement type external, giá mua thử nghiệm **80.000 VND/EA**, được mở ở plant **2000** và không bị chặn.
- **Material FG-600:** base UoM EA, standard price **300.000 VND/EA**, BOM hiệu lực trong năm **2027** gồm **3 EA RM-500 / 1 EA FG-600**, routing hợp lệ. Production version **PV01** hiệu lực **01/01–31/12/2027**, lot size **1–40 EA**.
- **Supplier V-01:** có company-code data ở VN02, nhưng **chưa được mở purchasing role cho P200**.
- **Customer C-01:** có general data và sales-area data ở **S200/20/00**, không có sales block.
- **Giá bán FG-600:** **450.000 VND/EA** từ condition **PR-60**, hiệu lực **01/02–28/02/2027**, đúng key combination của C-01 và FG-600.
- Ngày chính của test là **15/01/2027**. Nhóm muốn mua **75 EA RM-500**, sản xuất **25 EA FG-600**, rồi bán và giao **20 EA FG-600**.
- Giả định không có tồn đầu, các khoản thuế/chi phí khác nằm ngoài bài; nếu mua hàng và sản xuất thành công thì dữ liệu stock sẽ được post đúng như lượng đã nêu.

**Yêu cầu:**

1. Chỉ rõ **hai rào cản trước khi chạy** mà bộ dữ liệu đang có, nêu rào cản thuộc tổ chức, hiệu lực hay trạng thái.
2. Xác định production version PV01 có phù hợp cho lệnh **25 EA** ngày **15/01/2027** không; nếu thay lệnh bằng **50 EA** tại cùng ngày thì sao?
3. Sau khi owner sửa dữ liệu supplier và nhóm chọn **pricing date 15/02/2027** cho phần bán, tính lượng RM tiêu thụ, RM còn lại, FG còn lại, giá trị FG cuối theo standard price, doanh thu bán 20 EA và giá vốn theo giả định.
4. Vì sao không được chỉ nhập giá bán thủ công trong đơn để bỏ qua hiệu lực pricing condition?
5. Nêu ít nhất **sáu bằng chứng** phải lưu khi kết luận test E2E thành công.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

**1. Hai rào cản:** (a) supplier **V-01 thiếu purchasing role/data ở P200**: lỗi sẵn sàng theo **tổ chức** (dù company-code data VN02 đã có); (b) price condition **PR-60 chưa có hiệu lực ngày 15/01/2027**: lỗi **hiệu lực** cho bước pricing. Không có dữ kiện cho thấy RM-500 hay FG-600 bị material status chặn; không nên tự suy ra lỗi trạng thái.

**2.** PV01 phù hợp cho **25 EA**: ngày 15/01/2027 nằm trong khoảng hiệu lực và lot size 25 nằm trong **1–40 EA**. Với **50 EA**, ngày vẫn hợp lệ nhưng **PV01 không đáp ứng lot-size range**. Hệ thống có thể cần version khác hoặc báo không chọn được theo cấu hình, không khẳng định chỉ có một hành vi giao diện.

**3.** BOM cần **25 × 3 = 75 EA RM-500**. Mua/GR 75 EA, GI 75 EA: **RM còn 0 EA**. GR thành phẩm 25 EA, PGI 20 EA: **FG còn 5 EA**, giá trị FG cuối **5 × 300.000 = 1.500.000 VND**. Với pricing date **15/02/2027** hợp lệ, doanh thu chưa thuế **20 × 450.000 = 9.000.000 VND**; COGS giả định **20 × 300.000 = 6.000.000 VND**. Giá trị RM tiêu thụ theo giả định = **75 × 80.000 = 6.000.000 VND**; không dùng số này để tự kết luận tổng chi phí sản xuất thực tế bằng standard GR 7.500.000 nếu chưa có chi phí sản xuất khác.

**4.** Gõ giá thủ công có thể cho một sales order vượt qua bước kiểm nhưng không kiểm chứng **condition technique, effective dates, pricing keys, pricing ownership và expected automation**. Nếu bài test yêu cầu tự động xác định giá, cần chuẩn bị condition hợp lệ và kiểm tra pricing analysis.

**5.** Ví dụ: (i) test case và environment/run ID; (ii) company code/plant/purch. org/sales area; (iii) ảnh hoặc export BP V-01 đã có P200 và customer C-01 đã có sales-area data; (iv) MM03 views/status cho RM/FG; (v) BOM/routing/PV01 validity/lot range; (vi) condition PR-60 validity và pricing date; (vii) PO/GR, GI/production order/GR FG, delivery/PGI/billing document IDs; (viii) stock RM/FG và FI/CO accounting line items đối chiếu với expected.

</details>

## 14. Checklist bàn giao bộ dữ liệu chủ trước kiểm thử

- [ ] Test case ghi rõ **quy trình, mục tiêu, kỳ, test date, company code, plant, purchasing organization và sales area**.
- [ ] **Organizational assignments** đã được cấu hình/kiểm chứng; không nhầm lỗi cấu hình với lỗi dữ liệu chủ.
- [ ] Material master có đủ **views ở đúng plant/sales organization/valuation area** và base/alternative UoM phù hợp.
- [ ] Business partners có **roles, company-code data, sales-area data/purchasing-org data và partner functions** theo nghiệp vụ.
- [ ] BOM, routing, production version, purchasing sources và pricing conditions đúng **validity, selection keys, lot sizes**.
- [ ] Material/BP/source/quality statuses và block flags đã được kiểm soát; negative tests dùng dữ liệu riêng.
- [ ] Dữ liệu kế toán/định giá, currency, account determination và kỳ hạch toán đã sẵn sàng cho FI/CO.
- [ ] Stock, batch, QM stock type, storage location hoặc EWM stock đã được chuẩn bị theo **transaction prerequisites**.
- [ ] Có **test data manifest, baseline, owner, run ID, expected quantities/amounts và bằng chứng trước chạy**.
- [ ] Đã kiểm tra các **boundary dates**, trường hợp sai tổ chức và status bị chặn theo expected.
- [ ] Thực hiện tài liệu nguồn → chứng từ nghiệp vụ → material/accounting documents → đối chiếu theo từng bước.
- [ ] Có kế hoạch **reversal/reuse/versioning** khi chạy lại, tránh sửa dữ liệu chung hoặc xóa chứng từ đã post không hợp lệ.
- [ ] Defects được phân loại theo đúng **master/config/transaction/integration/authorization/code** và có owner sửa.

**Kết luận nghiệp vụ:** Chuẩn bị dữ liệu chủ để kiểm thử SAP không dừng ở việc “đã có mã vật tư và mã đối tác”. Một bộ dữ liệu đạt yêu cầu phải có **đúng view và khóa tổ chức**, **đúng ngày hiệu lực/phiên bản**, **trạng thái cho phép hành động**, **quan hệ phụ thuộc hợp lệ**, cùng **transaction prerequisites** để chạy được chuỗi nghiệp vụ. Chỉ khi đã thiết lập và lưu baseline này, người làm SAP Functional mới phân biệt được lỗi dữ liệu với lỗi cấu hình hoặc chương trình, đồng thời giải thích được kết quả **MM–PP–SD–FI/CO** bằng chứng từ và phép tính nhất quán.
