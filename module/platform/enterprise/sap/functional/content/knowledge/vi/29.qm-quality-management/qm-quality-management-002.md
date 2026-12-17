# Thiết lập loại kiểm tra cho vật tư và điều kiện phát sinh lô kiểm tra

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **quản lý chất lượng SAP QM**, cùng một vật tư có thể cần kiểm tra khi **nhập mua từ nhà cung cấp**, **nhập kho thành phẩm sau sản xuất**, **chuyển kho**, **khách trả hàng** hoặc **đến kỳ tái kiểm**. Nếu chỉ cấu hình một loại kiểm tra rồi mong mọi giao dịch đều sinh lô, doanh nghiệp có thể bỏ lọt nguyên liệu không đạt chuẩn hoặc giữ hàng trong tồn kho kiểm tra mà không có người xử lý.

Bài học thuộc **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm ở đây là **điều kiện sinh inspection lot** và mối liên hệ giữa **material master/QM inspection setup, loại chứng từ nghiệp vụ, cấu hình QM, goods movement, kiểm tra kết quả, usage decision và biến động tồn kho**.

Sau bài này, người học có thể:

1. Phân biệt **inspection lot**, **inspection lot origin**, **inspection type** và **inspection plan**; hiểu mỗi khái niệm điều khiển bước nào.
2. Chọn và kích hoạt đúng loại kiểm tra **theo material và plant** cho luồng mua hàng, sản xuất và luồng khác.
3. Xác định **sự kiện kích hoạt**, điều kiện trước khi sinh lô và vì sao một goods receipt không nhất thiết luôn sinh inspection lot.
4. Kiểm chứng lô được tạo đúng vật tư, plant, số lượng, nguồn chứng từ và trạng thái kho, kể cả các trường hợp không có inspection plan hoặc có cơ chế skip.
5. Điều tra lỗi **không sinh lô**, **sinh lô sai loại**, **lô có nhưng không kiểm tra được**, **lô đã có usage decision nhưng hàng vẫn chưa được giải phóng**.

> Trong QM, **có inspection lot** không đồng nghĩa **đã kiểm tra đạt**; **có inspection plan** không đồng nghĩa **đã tự động tạo inspection lot**; và **có usage decision chấp nhận** cũng không đồng nghĩa tất cả số lượng đã chuyển sang unrestricted-use stock. Phải đối chiếu cả dữ liệu lô, kết quả và bút toán hàng tồn kho.

## 2. Phân biệt bốn đối tượng cốt lõi

| Khái niệm | Nội dung | Ví dụ | Lỗi nhận thức dễ gặp |
| --- | --- | --- | --- |
| **Inspection lot (lô kiểm tra)** | Đối tượng QM ghi nhận một phạm vi hàng/vật tư cần kiểm, số lượng, trạng thái và liên kết chứng từ nguồn | Lô sinh khi nhập 120 kg nguyên liệu theo PO | Nhầm lô kiểm tra với batch vật tư |
| **Inspection lot origin (nguồn gốc lô)** | Nhóm quy trình phát sinh lô, ví dụ nhập mua, nhập từ sản xuất hoặc kiểm tra định kỳ | Nguồn gốc **01** cho luồng nhập mua thường gặp | Nghĩ rằng origin là số người dùng nhập tùy ý trên material master |
| **Inspection type (loại kiểm tra)** | Thiết lập quy trình kiểm tra áp dụng cho material tại plant, gắn với origin và các thuộc tính kiểm tra | Inspection type chuẩn **01** hoặc **04** được kích hoạt trong QM view | Cho rằng chỉ cần có type 01 thì mọi movement 101 đều phải sinh lô |
| **Inspection plan / task list** | Mô tả *kiểm gì, đo như thế nào, lấy mẫu ra sao* thông qua operation, characteristics, sampling | Kế hoạch đo độ ẩm và độ tinh khiết cho nguyên liệu | Nghĩ rằng thiếu plan luôn ngăn việc tạo lot |

**Batch** là đối tượng phân biệt các lô vật tư thực tế có cùng đặc tính được quản lý theo batch management; **inspection lot** là đối tượng quản trị công việc kiểm tra chất lượng. Một batch có thể liên quan nhiều inspection lots theo các giao dịch và kỳ kiểm tra; không lấy batch number thay thế inspection lot number khi truy vết.

Trong chuẩn SAP, inspection type thường được cấu hình với một **inspection lot origin**. Số chuẩn của inspection type/origin đôi khi giống nhau nên dễ nhầm; quyết định cuối cùng phải dựa vào **mapping cấu hình thực tế**, vì doanh nghiệp có thể dùng loại kiểm tra tùy chỉnh cho cùng một origin.

## 3. Những loại kiểm tra thường gặp và thời điểm kích hoạt

| Inspection type chuẩn thường gặp | Phạm vi nghiệp vụ điển hình | Sự kiện cần tìm | Lưu ý |
| --- | --- | --- | --- |
| **01 – Goods receipt for purchase order** | Kiểm tra nguyên vật liệu/hàng nhập mua | Goods receipt theo **purchase order**, thường có movement **101** | Chỉ type 01 active tại plant **chưa đủ**: còn phải xét movement, nguồn chứng từ và điều khiển QM |
| **03 – In-process inspection** | Kiểm tra trong quá trình sản xuất | Mốc của production/process order, thường liên quan **order release** và thiết lập kiểm tra trên routing/recipe | **Không cần chờ GR 101** để có lô in-process; thời điểm phụ thuộc thiết lập quá trình |
| **04 – Goods receipt from production** | Kiểm thành phẩm/bán thành phẩm nhập từ sản xuất | Goods receipt từ production/process order, thường movement **101** nhưng **nguồn là lệnh sản xuất** | Không nhầm với 01 chỉ vì cùng mã movement 101 |
| **05 – Other goods receipt** | Một số dạng nhập kho khác không thuộc luồng PO/sản xuất chính | Goods movement phù hợp theo cấu hình | Chỉ áp dụng nếu origin/type và movement được hỗ trợ và thiết lập đúng |
| **06 – Customer returns** | Kiểm tra hàng khách trả | Quy trình return/receipt tương ứng | Phải xác định luồng SD returns và movement thực tế; không mặc định mọi trả hàng đều giống nhau |
| **08 – Stock transfer** | Kiểm tra trong những luồng chuyển kho/chuyển plant | Movement/stock transfer được cấu hình kích hoạt QM | Chuyển storage location nội bộ không mặc nhiên phải phát sinh lot |
| **09 – Recurring inspection** | Tái kiểm vật tư/batch sau một khoảng thời gian | Cơ chế theo dõi ngày tái kiểm, chạy xử lý theo lịch | Không phải mọi lần nhập kho đều tạo lot 09 |
| **10 – Delivery to customer** | Kiểm tra ở khâu xuất/giao | Sự kiện outbound delivery theo điều khiển QM liên quan | Khác với kiểm tra đầu vào khi nhập PO |

Các mã trên là **ví dụ của SAP QM tiêu chuẩn trong những triển khai phổ biến**. Ở ECC và S/4HANA, phạm vi ứng dụng, inspection setup, lot origin, movement control và logic phát sinh có thể thay đổi theo release, cấu hình và nghiệp vụ. Khi phân tích lỗi, đọc **inspection type và origin thật trên inspection lot** trước khi kết luận.

Đặc biệt, **movement type 101 không đủ để quyết định 01 hay 04**. Phải xét **tham chiếu và loại nghiệp vụ**: nhập theo PO khác nhập theo production order; đồng thời có thể tồn tại các biến thể như subcontracting, stock transfer order hoặc tiến trình có đặc thù quản lý chất lượng.

## 4. Mô hình điều kiện phát sinh inspection lot

Với một **lô tự động**, kiểm tra các tầng điều kiện theo trình tự:

```mermaid
flowchart TD
    A["Giao dịch nghiệp vụ<br/>PO GR / production GR / order release / transfer / return"] --> B{"Sự kiện và chứng từ thuộc<br/>inspection lot origin nào?"}
    B -->|Không có cơ chế QM tương ứng| X["Không phát sinh lô tự động theo luồng này"]
    B -->|Có| C{"Material + plant đã duy trì<br/>inspection type phù hợp và active?"}
    C -->|Không| X
    C -->|Có| D{"Điều khiển QM / movement / order /<br/>nguồn chứng từ cho phép tạo lot?"}
    D -->|Không| X
    D -->|Có| E["Hệ thống xác định số lượng,<br/>tham chiếu và quy tắc gom/tách lô"]
    E --> F["Inspection lot được tạo<br/>theo quy tắc cấu hình"]
    F --> G{"Đủ master data để<br/>xác định thông số kiểm?"}
    G -->|Có| H["Inspection plan/operations/MIC<br/>kết quả và lấy mẫu"]
    G -->|Chưa| I["Lot vẫn có thể tồn tại<br/>nhưng chưa sẵn sàng kiểm tra"]
    H --> J["Result recording / usage decision<br/>và stock posting nếu áp dụng"]
    I --> N["Bổ sung dữ liệu còn thiếu<br/>hoặc xử lý ngoại lệ được phê duyệt"]
    N --> H
```

Đọc sơ đồ như **checklist điều tra**, không coi mọi mũi tên là bước giao dịch bắt buộc trong mọi loại inspection. Tùy loại kiểm tra, **lot creation** có thể xảy ra khi ghi sổ vật tư, khi release lệnh, theo delivery hoặc theo công việc nền định kỳ.

### 4.1. Điều kiện cần kiểm trước khi kỳ vọng có lô

- **Material được duy trì trong đúng plant:** vật tư A tại plant 1000 có thể kích hoạt type 01, còn plant 2000 thì không. Kiểm tra đúng số material, plant và phạm vi tổ chức; không suy từ một plant khác.
- **Inspection type liên quan đã active:** trong **QM view → Inspection setup** của material master phải có loại kiểm tra phù hợp, được kích hoạt và có thiết lập đi kèm. Chỉ tồn tại một dòng loại kiểm tra **chưa active** thường chưa đáp ứng điều kiện.
- **Event thuộc đúng luồng:** phân biệt GR theo PO, GR từ sản xuất, chuyển kho, customer return, order release và tái kiểm. Các luồng có thể dùng cùng movement type nhưng khác inspection origin.
- **Điều khiển nghiệp vụ/QM cho phép:** tùy loại, cần kiểm settings của inspection lot creation, movement/event, production order/routing, QM procurement control và các tham số bổ sung. Không giả định một trường checkbox duy nhất quyết định tất cả.
- **Giao dịch thực sự hoàn thành tại mốc kích hoạt:** một PO đã tạo, một delivery chưa post hoặc một production order chưa đến mốc release/GR có thể **chưa có sự kiện QM**.
- **Không có logic đặc biệt thay đổi kết quả:** control inspection lot, batch/serial, source inspection, dynamic modification, skip processing, tổng hợp một số receipt vào lot hiện có hoặc kiểm tra chỉ định riêng có thể tạo khác kỳ vọng “mỗi lần ghi sổ một lot”.

### 4.2. Phân biệt điều kiện tạo lô và điều kiện thực hiện kiểm tra

Đây là hai nhóm vấn đề khác nhau:

| Nhóm | Điều khiển chính | Nếu thiếu/sai, người dùng thường thấy |
| --- | --- | --- |
| **Sinh inspection lot** | Inspection type active, origin, giao dịch kích hoạt, control QM, lot creation rule | Không thấy lot trong QA32/QA03 hay trên material document |
| **Xác định thông số kiểm tra** | Inspection plan/routing, task list usage/status, ngày hiệu lực, material/plant, MIC, sampling, assignment | Có lot nhưng thiếu operations/characteristics, chưa có sample hoặc báo lỗi chọn plan |
| **Ghi nhận/ra quyết định** | Quy trình record result, kết quả/defects, quyền UD, required characteristics | Có lot và plan nhưng chưa thể/không được usage decision |
| **Chuyển tồn kho** | Post to inspection stock, stock-relevant lot, status và phân bổ tại UD | Có UD nhưng còn lượng ở quality inspection stock, hoặc lot không quản lý chuyển kho như dự kiến |

**Không sửa inspection plan để khắc phục việc inspection type chưa active.** Ngược lại, không kích hoạt thêm nhiều inspection types chỉ vì lot đã tạo nhưng không tìm thấy đặc tính kiểm tra.

## 5. Các bước thiết lập inspection type cho một vật tư

### Bước 1 — Xác định yêu cầu nghiệp vụ trước khi cấu hình

Thu thập một tình huống có thể kiểm tra được: material, plant, kho, luồng tạo chứng từ, thời điểm kiểm, chỉ tiêu cần kiểm, có hay không có kiểm tra trước khi đưa vào sản xuất/bán, ai ghi kết quả, ai quyết định và khi nào hàng được chuyển kho.

Ví dụ quy tắc: “Mọi lần nhập mua nguyên liệu **RM-100** tại **plant 1000** theo PO phải có kiểm tra độ ẩm, và hàng chờ quyết định không được cấp phát sản xuất.” Quy tắc này hướng đến **01**, thiết lập stock phù hợp, inspection plan và nghiệp vụ giải phóng; không thể đạt chỉ bằng việc tạo một plan.

### Bước 2 — Kiểm tra dữ liệu chủ và điều kiện cho QM

Sử dụng **MM03** để xem hoặc **MM02** để thay đổi theo quyền của dự án. Chọn material và plant, truy cập **Quality Management view** và **Inspection setup**. Xác nhận:

1. Material có dữ liệu QM ở đúng plant và tham số áp dụng cho quy trình đang xét.
2. Loại kiểm tra cần dùng có được duy trì trong danh sách setup không; **Active** có bật không.
3. Các tham số của inspection type: điều khiển stock, lấy mẫu, phương thức chỉ định kế hoạch/đặc tính, kiểm tra theo task list/material specification (nếu dùng), quy tắc tạo/gom lô và các tùy chọn xuất hiện trên hệ thống.
4. Có điều kiện bổ sung ở QM procurement/vendor, movement, order hoặc quy trình giao hàng không.

Trong hệ thống chuẩn, các trường như **Post to Insp. Stock**, **Inspection with Task List**, **Automatic Assignment**, và các tùy chọn lấy mẫu/điều khiển khác có thể xuất hiện tùy inspection type và cấu hình. **Không mặc định mọi trường đều khả dụng hoặc có tác động giống nhau** với mọi origin. Nếu dùng stock QI, cần làm rõ quy trình nào đưa hàng vào stock type QI và ai được phép post stock từ kết quả kiểm tra.

### Bước 3 — Duy trì nội dung cần kiểm

Đối với kiểm tra theo task list/plan:

- Định nghĩa **Master Inspection Characteristics (MIC)** phù hợp, ví dụ độ ẩm (%), khối lượng, kích thước và quy tắc ghi kết quả định tính/định lượng.
- Duy trì **inspection plan** trong **QP01/QP02** (xem bằng **QP03**), với material/plant, task list usage, status, validity, operations, inspection characteristics và phương pháp lấy mẫu phù hợp.
- Xác minh hệ thống có thể chọn **đúng plan theo thời điểm và các điều kiện áp dụng**, kể cả khi có nhiều plan/group counter.
- Nếu sử dụng sampling procedure/scheme hoặc dynamic modification, kiểm tra quy tắc chọn mẫu và trạng thái trước khi chạy thật.

Với **in-process inspection 03**, thông số kiểm có thể được gắn vào **routing/recipe và operations** của lệnh sản xuất. Không giả định inspection plan QP01 là nguồn đặc tính duy nhất của tất cả các loại kiểm tra.

**Giới hạn cần nhớ:** có thể có trường hợp lot **được tạo nhưng chưa chọn được plan**; khi đó lot tồn tại với trạng thái chưa sẵn sàng cho một số thao tác kiểm tra. Cách hệ thống xử lý phụ thuộc control của loại kiểm tra và cấu hình. Vì vậy cần kiểm số lot trước rồi mới tra lỗi plan.

### Bước 4 — Rà soát cấu hình liên quan và quyền thao tác

Đối chiếu với người phụ trách customizing các nội dung trong **SPRO → Quality Management → Quality Inspection** và các phần liên quan: inspection types, inspection lot origins, creation/control, lot processing, inspection plan selection, stock-relevant inspection, usage decision và các thiết lập tích hợp MM/PP/SD thích hợp. Đường dẫn IMG chính xác và tên node có thể khác theo phiên bản.

Kiểm tra thêm: điều kiện bật QM trong procurement nếu quy trình mua hàng yêu cầu, order type/routing của sản xuất, các movement type liên quan, rule dành cho stock transfer hoặc returns, và các thiết lập background job nếu dùng recurring inspection.

Không thay customizing trong production chỉ để thử giả thuyết. Dùng **môi trường kiểm thử và kịch bản có chứng từ rõ ràng**, lưu bằng chứng trước/sau để có thể giải thích kết quả.

### Bước 5 — Tạo sự kiện thật và đọc inspection lot

Sau khi kiểm setup, tạo/nhận một giao dịch trong môi trường được phép:

- Với **type 01**: post goods receipt theo purchase order (thường 101), kiểm material document, stock type và inspection lot liên quan.
- Với **type 04**: thực hiện GR theo production/process order, xem lot có origin/type phù hợp và tham chiếu order hay không.
- Với **type 03**: theo dõi mốc release/tiến trình order và kiểm inspection lot in-process, operations/characteristics liên quan.

Dùng **QA03** để hiển thị lô; **QA32** cho danh sách công việc kiểm; đối chiếu material, plant, inspection type, lot origin, quantity, creation date, document reference, inspection operations và status. Trong luồng có record result và UD, các giao dịch như **QE51N**, **QA11/QA12** có thể được dùng tùy phân quyền; ứng dụng Fiori tương ứng có thể thay thế ở S/4HANA.

Không kết luận rằng “không có lô” chỉ vì một bộ lọc QA32 không hiển thị: kiểm thời gian, plant, inspection lot origin/status và chứng từ nguồn, hoặc mở số inspection lot nếu có reference.

## 6. Từ chứng từ nguồn đến lô: kiểm chứng theo từng quy trình

### 6.1. Nhập mua nguyên liệu — inspection type 01

Một quy trình phổ biến:

```mermaid
flowchart LR
    A["Purchase order<br/>material + plant"] --> B["Goods receipt<br/>material document"]
    B --> C["Inspection lot<br/>origin/type 01"]
    B --> D["Chứng từ và tồn kho<br/>theo stock control"]
    C --> E["Inspection plan / đặc tính<br/>record results"]
    E --> F["Usage decision"]
    F --> G["Stock posting nếu stock-relevant<br/>unrestricted / blocked / scrap ..."]
```

**Các checkpoint:**

- PO item đúng material, plant và điều kiện QM; chứng từ GR đã **post thành công**, không chỉ ở trạng thái dự thảo.
- Trong material master tại plant đó, type 01 **active**. Nếu có cấu hình đặc biệt về QM procurement/vendor, kiểm tra tác động đến luồng PO.
- Inspection lot phản ánh lượng nhận theo cách hệ thống tạo/gom lô. **Không mặc định 1 PO = 1 inspection lot**; partial GR có thể tạo nhiều lot hoặc được điều khiển khác nhau.
- Nếu post hàng vào **quality inspection stock**, lượng này thông thường chưa sẵn sàng cho mục đích unrestricted-use. Cần đối chiếu stock overview/material document và quantity còn chờ, rồi kiểm việc post stock sau UD.

Nếu GR 101 không có lot, phải kiểm **PO reference** và **QM setup**, không chỉ movement 101. Chứng từ nhận hàng có thể thuộc loại luồng không thỏa điều kiện 01.

### 6.2. Nhập kho sản phẩm sản xuất — inspection type 04

Type 04 phục vụ **goods receipt from production**. Khi production/process order tạo ra thành phẩm và phát sinh GR, hệ thống có thể sinh inspection lot với nguồn gốc 04 nếu active và các điều kiện liên quan được đáp ứng. Dòng chứng từ cần đối chiếu:

**Production/process order → goods receipt material document → inspection lot 04 → inspection result/UD → stock posting.**

Ví dụ cùng một material có thể mua từ nhà cung cấp và cũng được sản xuất nội bộ. Khi đó **01 và 04 có thể cùng active** trên material/plant nếu nghiệp vụ yêu cầu hai kiểu kiểm tra. **01 không thay thế 04**: lựa chọn lot origin theo giao dịch thực tế là yếu tố quyết định.

Nếu thấy type 01 active nhưng GR từ production order không sinh lot 04, trước tiên kiểm tra **type 04 trong inspection setup** và các control của production GR; không sửa PO.

### 6.3. Kiểm tra trong công đoạn — inspection type 03

In-process inspection kiểm tra chất lượng **trong quá trình thực hiện sản xuất**, ví dụ sau công đoạn gia nhiệt hoặc gia công. Tín hiệu tạo lot liên quan đến **production/process order**, mốc release và control của order/routing/recipe; không lấy việc nhập kho thành phẩm làm điều kiện bắt buộc.

Lô 03 có thể gắn với inspection characteristics của operation và quy tắc inspection points tùy triển khai. Nếu production order đã release nhưng không có inspection lot, cần kiểm active type 03, setup của order/routing và thời điểm lot creation. Nếu có lot nhưng thiếu characteristics, kiểm operations và MIC/routing thay vì đổ lỗi cho goods receipt.

### 6.4. Stock transfer, returns và recurring inspection

- **Type 08:** xác định chính xác stock transfer scenario (giữa plant, từ STO, chuyển stock type/storage location) và movement triggering QM. Không phải mọi chuyển vị trí lưu trữ đều tự tạo inspection lot.
- **Type 06:** xác minh quy trình customer returns có tạo goods receipt/stock-relevant event và được mapping đúng loại inspection. Return order tồn tại **chưa có nghĩa** hàng đã nhận.
- **Type 09:** kiểm thời điểm tái kiểm và chương trình giám sát thời hạn, ví dụ **QA07** hoặc cơ chế background tương đương theo cấu hình. Một material có inspection interval nhưng không có lịch xử lý/điều kiện phù hợp sẽ không tự sinh lot ngay khi người dùng chỉ mở MM03.

**Kết luận kiểm chứng:** luôn xác định **event + origin + type + material/plant + control**. Nếu thay đổi một thành phần, kết quả có thể khác dù cùng mã material.

## 7. Quan hệ giữa inspection lot, usage decision và tồn kho

Trong các quy trình **stock-relevant inspection**, trạng thái hàng được ghi nhận ở IM/EWM và trạng thái lô QM phải nhất quán. Có thể xuất hiện các giai đoạn sau:

| Mốc | Điều quan sát được | Điều chưa được suy luận |
| --- | --- | --- |
| GR đã post | Material document và stock quantity; có thể sinh lot nếu điều kiện QM thỏa | Hàng đạt kiểm tra |
| Lot tạo thành công | Inspection lot với quantity, origin, material/plant và reference | Đã có kết quả đo, kế hoạch kiểm đúng |
| Results ghi nhận | Các inspection characteristics có kết quả theo sample/operation | Đã có usage decision hoặc đã chuyển kho |
| Usage decision (UD) | Quyết định chấp nhận/từ chối, mã UD và thời điểm/người xử lý | Tất cả quantity đã post sang unrestricted |
| Stock posting sau/đồng thời UD | Lượng được chuyển sang unrestricted, blocked, scrap hoặc xử lý khác theo quy trình | Luôn có thể bán/giao ngay nếu còn ATP/batch/warehouse restrictions |

**Stock posting và UD liên quan nhưng không đồng nhất.** Nếu lot không stock-relevant, có thể không có bước chuyển kho bằng UD. Với lot stock-relevant, cần đọc **quantity to be posted / posted** và chứng từ vật tư thực tế; một số lượng có thể được chia giữa unrestricted, blocked và scrap theo kết quả xử lý.

Những movement type như **321** (chuyển chất lượng sang unrestricted trong các luồng thường gặp) chỉ nên dùng làm **dấu vết kiểm tra**, không dùng làm giả định mọi UD luôn phát sinh đúng movement type đó. Tùy stock segment, kiểm soát warehouse, tích hợp EWM và cấu hình, stock posting có thể có biến thể.

Phân biệt thêm:

- **Quality inspection stock** là một **stock type** trong quản lý tồn kho.
- **Inspection lot** là đối tượng QM của một công việc kiểm tra.
- **Blocked stock** là một stock type khác và không đồng nghĩa có inspection lot.
- **Batch status** (nếu dùng batch management) có thể là một lớp ràng buộc riêng.

Vì vậy có hàng ở QI stock mà không thấy lot theo bộ lọc hiện tại, hoặc có lot nhưng không tăng QI stock, chưa đủ để kết luận hệ thống sai. Cần truy vết *transaction và cấu hình thực tế*.

## 8. Ví dụ thực hành xuyên suốt: nguyên liệu nhập mua được kiểm tra

### 8.1. Dữ kiện giả định

Một doanh nghiệp mua nguyên liệu **RM-Q100** tại plant **1000**, đơn vị tính cơ sở **kg**. Chính sách yêu cầu kiểm tra đầu vào trước khi đưa vào sản xuất. Dữ liệu dùng để luyện tập:

| Đối tượng | Giá trị |
| --- | --- |
| Material / plant | RM-Q100 / 1000 |
| Inspection setup | Type **01**, **Active**, quy trình nhập mua đưa hàng vào **quality inspection stock** |
| PO | **4500098100**, item **10**, số đặt **200 kg** |
| Goods receipt lần 1 | Movement **101** theo PO, nhập **120 kg**; ngày ghi nhận trong kỳ mở |
| Kiểm tra | Inspection plan có đặc tính độ ẩm và tạp chất, lấy mẫu theo quy trình được phê duyệt |
| Kết quả kiểm | **110 kg** đạt, **10 kg** không đạt; giả định có thể phân loại và stock-post riêng, không phát sinh sample consumption |
| Hàng chưa nhập | **80 kg** còn lại của PO, chưa có GR |
| Quy tắc tạo lô của ví dụ | GR 120 kg tạo một inspection lot riêng, không gom với receipt khác |

Các con số được thiết kế để kiểm tra mối liên hệ **PO → GR → inspection lot → results/UD → stock**; đây không phải dữ liệu hệ thống thật.

### 8.2. Kỳ vọng theo từng bước

**Bước 1 — Post GR:** khi ghi sổ GR 101 cho **120 kg**, có material document của receipt; hệ thống dự kiến tạo **1 inspection lot origin/type 01** gắn với số lượng **120 kg** trong giả định. Vì quy trình post vào QI stock, tồn QI tăng **120 kg** (trước khi UD/stock posting), nếu không có các movement khác.

**Bước 2 — Kiểm inspection lot:** ở QA03/QA32, phải thấy đúng material RM-Q100, plant 1000, inspection type 01, quantity 120 kg, tham chiếu PO/GR phù hợp và các đặc tính theo inspection plan. Nếu không có characteristics, kiểm plan selection, validity, MIC và sampling; không tự kết luận “không có lot”.

**Bước 3 — Results và UD:** nhóm QA xác nhận **110 kg đạt** và **10 kg không đạt**. Nếu quy trình cho phép post phân loại theo kết quả, UD và stock posting phân phối **110 kg sang unrestricted** và **10 kg sang blocked** (trong ví dụ; doanh nghiệp khác có thể chọn scrap, return to vendor hoặc xử lý riêng).

**Bước 4 — Đối chiếu lượng:** với giả định ban đầu QI/unrestricted/blocked của lô đều là 0, không có movement khác và không có lượng bị tiêu hao:

```text
PO quantity                           200 kg
GR đã post lần 1                     -120 kg
PO còn chưa nhập                       80 kg

Inspection lot receipt                120 kg
Chuyển sang unrestricted             -110 kg
Chuyển sang blocked                   -10 kg
QI stock của receipt còn lại            0 kg
```

Sau xử lý, riêng lượng từ GR này tạo **110 kg unrestricted + 10 kg blocked = 120 kg**. **80 kg chưa nhập không thuộc inspection lot 120 kg**. Khi nhập 80 kg còn lại, hệ thống có thể tạo lot tiếp theo hoặc xử lý theo control inspection lot hiện hành; không mặc định được gộp chung số 200 kg.

### 8.3. Biến thể để phát hiện lỗi

**Biến thể A — Tắt Active của type 01 trước khi GR** (trong môi trường test và không có cơ chế lot khác): dự kiến **không tạo lot tự động loại 01** cho receipt này. Tuy nhiên cần kiểm stock type nhận hàng theo cấu hình vì không được suy rằng tự động vào unrestricted chỉ từ trạng thái type 01.

**Biến thể B — Type 01 active, chưa có inspection plan hợp lệ:** lot **có thể vẫn được tạo** tại GR, nhưng chưa thể lấy đầy đủ operations/characteristics hoặc chưa thể thực hiện một số bước tiếp theo. Đây là lỗi **inspection plan determination**, không phải lúc nào cũng là lỗi **lot creation**.

**Biến thể C — Type 04 active, type 01 không active:** GR theo **PO** trong ví dụ không được kỳ vọng sinh lot **04**; type 04 phục vụ **GR từ sản xuất** trong quy trình phù hợp.

**Biến thể D — Khách đổi vật tư sang plant 2000:** cần kiểm lại toàn bộ QM setup của RM-Q100 tại **plant 2000**. Inspection type active ở plant 1000 không mặc nhiên áp dụng cho plant 2000.

**Biến thể E — Có UD “Accepted” nhưng 120 kg vẫn nằm ở QI:** kiểm xem lot có stock-relevant, số lượng đã stock-post, lỗi/chờ xử lý và material document. Không sửa trực tiếp số dư kho để hợp thức hóa kết quả nếu chưa rõ nguyên nhân.

## 9. Quy trình chẩn đoán khi lô không đúng kỳ vọng

### 9.1. Tình huống không tìm thấy inspection lot

Thực hiện theo trật tự ít suy đoán nhất:

1. **Đọc chứng từ nguồn:** có PO/production order/delivery/return, material document và trạng thái post chưa? Ghi số, movement type, reference, material, plant, quantity, posting date.
2. **Xác định origin nghiệp vụ:** event nào phải kích hoạt inspection? Từ PO GR, production GR, in-process order hay chuyển kho? Không suy origin từ movement 101 đơn độc.
3. **Xem material QM inspection setup tại plant:** type đúng có tồn tại và Active không; liệu setup có hiệu lực ở plant đang post?
4. **Kiểm control QM và điều kiện nguồn:** lot creation control, QM procurement, movement/stock transfer, order type/routing, các ngoại lệ theo vendor/quality level nếu áp dụng.
5. **Tìm inspection lot trên phạm vi rộng nhưng đúng dữ kiện:** QA32/QA03, nguồn tham chiếu, ngày và status; xem lot có bị gộp, skip hoặc tạo theo luồng khác.
6. **Kiểm lỗi xử lý sự kiện:** message, log/queue tích hợp, posting errors, background/deadline job nếu cơ chế đang dùng là bất đồng bộ.
7. **Ghi kết luận theo bằng chứng:** event không xảy ra, type không active, origin sai, control không thỏa hoặc lot có tồn tại nhưng lọc sai.

### 9.2. Tình huống lot đã tạo nhưng chưa kiểm tra/đóng được

| Hiện tượng | Điểm kiểm tra đầu tiên | Khả năng cần xác minh |
| --- | --- | --- |
| GR có vật tư nhưng không có lot 01 | Material/plant, QM setup, PO reference, movement, QM control | Type 01 chưa Active; GR thuộc origin khác; setup/QM procurement không phù hợp |
| Nhập từ production order không có lot 04 | Type 04 và material document/order | Chỉ bật type 01, sai plant hoặc production GR chưa post đúng mốc |
| Order release nhưng không có lot 03 | Type 03, release status, routing/inspection characteristics, control order | Chưa bật inspection 03 hoặc chưa đến trigger phù hợp |
| Lot có nhưng không gán plan | QP03, material/plant, validity, status/usage/group counter | Không có plan hợp lệ hay logic chọn task list chưa phù hợp |
| Lot có nhưng không ghi được results | Operations, MIC, sampling, quyền và status | Chưa phát sinh đặc tính, chưa lấy mẫu, kết quả bị khóa hoặc người dùng thiếu quyền |
| Lot được skip nhưng vẫn thấy trên QA32 | Dynamic modification/skip status và policy xử lý | Skip có thể thay đổi cách xử lý lot, **không đồng nghĩa chắc chắn không tạo lot** |
| Lot có UD nhưng stock QI chưa giảm | Stock-relevant indicator, stock posting status/quantity, material document | Chưa post, post một phần hoặc nghiệp vụ dùng bước chuyển kho riêng |
| Lot tạo nhiều lần cho một PO | Partial GR, control lot creation, item/batch/split | Nhiều receipt hoặc quy tắc tạo/tách lot hợp lệ; cần đối chiếu từng GR |
| Hàng chuyển kho nhưng không tạo lot 08 | Transfer scenario, movement, material setup, control QM | Movement không kích hoạt origin 08 hoặc setup plant thiếu |
| Không có recurring lot 09 | Inspection interval, due date, job QA07/monitoring, batch/material settings | Chưa đến hạn hoặc job chưa chạy/không thỏa điều kiện |

**Lưu ý về skip và dynamic modification:** các cơ chế giảm/miễn mức kiểm có thể vẫn **tạo inspection lot với xử lý skip**, status/UD tự động hoặc stock posting theo quy tắc được phê duyệt. Không quy giản “không lấy mẫu” thành “không có inspection lot”; phải xem lô và rule thực tế.

### 9.3. Mẫu hồ sơ kiểm chứng nghiệp vụ

Để bàn giao cho nhóm PP/MM/SD/QM và quản trị hệ thống, ghi ít nhất:

| Trường | Dữ liệu cần lưu |
| --- | --- |
| Nguồn | Process, PO/production order/delivery, item, material document, movement type, posting date |
| Tổ chức | SAP system/client, plant, storage location/MRP area nếu liên quan |
| Material | Mã vật tư, batch nếu có, UoM, số lượng, trạng thái QM setup |
| QM expectation | Inspection lot origin, inspection type, Active, quy tắc tạo lot và stock setting |
| QM actual | Inspection lot number, quantity, status, plan/operations, results, UD |
| Logistics actual | Stock before/after, material documents/stock postings, số lượng còn ở QI/blocked/unrestricted |
| Sai lệch và owner | Thiếu lot, sai type, thiếu plan hay stock không chuyển; nhóm chịu trách nhiệm, hành động và kết quả test lại |

Trong những môi trường có quyền truy vấn kỹ thuật, dữ liệu lô có thể được tra qua **QALS** cùng các đối tượng liên quan; usage decision thường liên hệ **QAVE**. Đây chỉ là định hướng đối chiếu và phụ thuộc release; ưu tiên **giao dịch SAP, ứng dụng Fiori, CDS/API và công cụ được phê duyệt**, không dùng một truy vấn bảng riêng lẻ thay cho kết quả nghiệp vụ.

## 10. Tình huống tự kiểm tra

**Đề bài 1 — Chọn inspection type:** Một plant nhận cùng một loại hàng từ hai nguồn: (a) mua bằng PO và post GR; (b) sản xuất nội bộ bằng production order rồi post GR. Doanh nghiệp muốn kiểm riêng từng nguồn. Loại kiểm tra nào nên cân nhắc? Nếu chỉ active 01, có thể kết luận mọi GR 101 đều sinh inspection lot 01 không?

**Đề bài 2 — Phát hiện lỗi:** Material **RM-Q200** tại plant 1000 có type 01 Active. Người dùng đã post GR theo PO và thấy inspection lot, nhưng QA32 cho biết chưa có characteristics để ghi kết quả. Bạn sẽ kiểm ba nhóm dữ liệu nào trước? Có nên tắt/bật lại type 01 như biện pháp đầu tiên không?

**Đề bài 3 — Đối chiếu kho:** Một lot nhận **150 kg** vào QI stock. Kết quả và xử lý theo UD đưa **135 kg** sang unrestricted, **5 kg** sang blocked, không có scrap hoặc movement khác. Hỏi còn bao nhiêu kg của receipt đang nằm trong QI stock và tại sao việc có UD không tự chứng minh đã xử lý hết?

### Đáp án tự đối chiếu

1. Cân nhắc **01 cho GR theo PO** và **04 cho GR từ production order**; cùng movement **101** có thể thuộc hai nguồn khác nhau. Phải kiểm origin, type active theo plant và điều khiển QM.
2. Kiểm **inspection plan/task list hợp lệ và được chọn** (usage/status/ngày hiệu lực), **MIC/inspection characteristics và sampling**, cùng **lot status/operations/permission**. Vì lot đã tồn tại, chưa có bằng chứng cần sửa activation của type 01.
3. Còn **150 − 135 − 5 = 10 kg** trong QI stock, theo giả định không có movement khác. Phải xem quantity *to be posted*, tài liệu stock posting và nguyên nhân chưa chuyển 10 kg; UD không tự chứng minh toàn bộ lượng đã ra khỏi QI.

## 11. Checklist trước khi xác nhận cấu hình QM đạt yêu cầu

- **Đúng nghiệp vụ:** biết rõ sự kiện phát sinh (PO GR, production GR, release order, transfer, return hay recurring), lot origin mong đợi và điều kiện loại trừ.
- **Đúng phạm vi:** material, plant, batch/stock segment khi liên quan, inspection type được duy trì và **Active** theo quy trình.
- **Đúng điều khiển:** các tham số inspection setup, lot creation, stock, QM procurement, routing/recipe và movement phù hợp; không suy từ một checkbox duy nhất.
- **Đúng nội dung kiểm:** inspection plan hoặc routing/operations, MIC, sampling, validity, trạng thái và assignment có hiệu lực.
- **Đúng chứng từ:** số inspection lot, origin/type, material document, source reference, quantity và status khớp sự kiện thực tế.
- **Đúng tồn kho:** quantity vào QI hoặc stock type tương ứng, results/UD và stock postings được đối chiếu; không lẫn blocked stock, QI stock và inspection lot.
- **Đúng kịch bản âm tính:** thử ít nhất trường hợp chưa active, sai origin hoặc thiếu plan, xác minh hệ thống phản ứng theo thiết kế.
- **Đúng chứng cứ:** lưu trước/sau tại môi trường test, người chịu trách nhiệm xử lý sai lệch và kết quả kiểm lại.

**Tiêu chí hoàn thành bài học:** người học có thể lấy một **material + plant + chứng từ nghiệp vụ**, giải thích vì sao **có hoặc không có inspection lot**, xác định được bước nào thuộc **lot creation**, bước nào thuộc **inspection execution** và bước nào thuộc **stock disposition**, rồi chứng minh kết luận bằng dữ liệu SAP QM kết nối với MM, PP hoặc SD.

