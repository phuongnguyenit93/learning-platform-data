# Quản lý batch status, hàng bị chặn và xử lý chất lượng không đạt

> **Phạm vi học phần:** **SAP_FUNCTIONAL** — cấu hình và kiểm chứng quy trình nghiệp vụ SAP, đối chiếu dữ liệu chủ, chứng từ, tồn kho, chi phí và bút toán giữa các phân hệ. Bài thuộc chương **Quản lý chất lượng SAP QM**; tập trung vào **trạng thái batch**, **quality inspection stock**, **blocked stock** và cách xử lý hàng không đạt chất lượng từ phát hiện, cách ly, quyết định sử dụng đến trả nhà cung cấp, tái xử lý hoặc hủy. Tên ứng dụng, transaction và quy tắc bút toán có thể khác nhau giữa SAP ECC, SAP S/4HANA, triển khai QM trong kho thường và EWM.

## 1. Mục tiêu và tình huống nghiệp vụ

Một doanh nghiệp có thể nhận một lô nguyên liệu, tạo **inspection lot** khi nhập hàng, phát hiện một số lượng lỗi rồi phải ngăn sử dụng trước khi hoàn tất đánh giá. Nếu nhân viên chỉ ghi nhận kết quả kiểm nghiệm nhưng không kiểm soát **batch status**, **stock type** và các chứng từ kho tiếp theo, hàng không đạt vẫn có nguy cơ được cấp cho sản xuất hoặc giao cho khách hàng.

Sau bài học, người học có thể:

1. Phân biệt **batch status** với **trạng thái tồn kho** và **trạng thái inspection lot/usage decision (UD)**.
2. Xác định khi nào cần **giữ cả batch**, khi nào cần **giữ một lượng hàng cụ thể** ở quality inspection stock hoặc blocked stock.
3. Thiết lập các kiểm soát chức năng đối với **batch management**, **QM inspection type**, **stock posting**, **quyền release** và truy xuất nguồn gốc.
4. Xử lý hàng không đạt theo các hướng **cách ly, kiểm tra lại, tái gia công, trả nhà cung cấp, nhượng bộ có phê duyệt hoặc scrap**.
5. Đối chiếu số lượng đầu–cuối, chứng từ MM–QM–PP–SD và hệ quả FI/CO; nhận diện chênh lệch do ghi thiếu, ghi trùng hoặc định giá sai.
6. Thiết kế các trường hợp UAT chứng minh hàng không đạt thực sự bị ngăn tiêu thụ, hàng đạt được phép sử dụng sau khi được duyệt, và lịch sử xử lý được lưu đầy đủ.

## 2. Phân biệt ba lớp trạng thái dễ nhầm nhất

### 2.1. Batch status: hiệu lực ở cấp batch

**Batch** là định danh lô vật tư cần truy vết theo số lô, ngày sản xuất/hết hạn, nguồn cung hoặc các thuộc tính kiểm soát khác. Khi doanh nghiệp kích hoạt **batch status management**, một batch có thể mang trạng thái **unrestricted** hoặc **restricted** theo cơ chế được hỗ trợ và cấu hình.

- **Unrestricted batch status**: batch không bị cấm sử dụng do chính trạng thái batch; tuy nhiên tồn kho của nó vẫn có thể nằm trong **quality inspection stock**, **blocked stock**, một loại special stock hoặc bị các điều kiện khác hạn chế.
- **Restricted batch status**: batch bị hạn chế sử dụng theo cơ chế batch status; khi hệ thống có quản lý stock category tương ứng, hàng có thể xuất hiện dưới dạng **restricted-use stock**. Việc có được chọn batch trong ATP, sản xuất, giao hàng hay chuyển động kho hay không còn phụ thuộc chức năng và cấu hình từng luồng.
- **Batch status không thay thế chứng từ kiểm định:** đổi trạng thái thành restricted không tự tạo kết quả kiểm nghiệm, usage decision hoặc quality notification.
- **Phạm vi ảnh hưởng của trạng thái batch** phụ thuộc **batch level** (theo plant, material hoặc client trong thiết kế áp dụng). Phải xác nhận scope trước khi khóa batch: một hành động có thể tác động lượng hàng tại nhiều storage location hoặc plant thuộc cùng đối tượng batch.

Không dùng từ “batch bị blocked” một cách mơ hồ. Trong biên bản nên ghi rõ: **batch status restricted** hay **stock type blocked**, kèm vật tư, plant, storage location, batch và số lượng.

### 2.2. Stock type: hiệu lực ở cấp số lượng tồn

| Loại tồn kho | Ý nghĩa | Khả năng sử dụng điển hình | Điểm kiểm soát |
| --- | --- | --- | --- |
| **Unrestricted-use stock** | Hàng nằm trong loại tồn kho có thể sử dụng thông thường | Có thể dùng cho quy trình tiếp theo nếu không có hạn chế khác | Không đồng nghĩa được xuất nếu batch restricted, thiếu hạn sử dụng hoặc có chặn khác |
| **Quality inspection stock** | Số lượng cần/đang kiểm tra chất lượng | Thường chưa được cấp phát như hàng đạt; chịu kiểm soát QM | Có thể có inspection lot điều khiển stock posting; không tự chuyển khi chỉ nhập kết quả |
| **Blocked stock** | Số lượng tồn kho bị chặn không dùng trong vận hành thông thường | Cần quyết định và chuyển kho hợp lệ để xử lý | Có thể là chặn vì chất lượng, chứng từ, giao nhận hoặc nguyên nhân khác; không mặc định có QM lot |
| **Restricted-use stock** | Số lượng được phân loại sử dụng hạn chế theo batch status management | Chịu giới hạn của cơ chế batch status và cấu hình | Không đồng nghĩa blocked stock; cần kiểm tra tình trạng thực tế của batch |
| **Special stock / stock theo đối tượng** | Tồn kho cho khách hàng, dự án, gia công hoặc nhóm đặc thù | Phụ thuộc ownership/account assignment | Các bước chuyển kho phải giữ đúng special stock, sales order/WBS và quyền sở hữu |

**Hàng trong quality inspection stock** thường là số lượng đang chờ quyết định chất lượng. **Hàng trong blocked stock** là số lượng đã bị tách sang loại tồn kho bị chặn. Còn **restricted batch** có phạm vi rộng hơn số lượng trong một inspection lot hoặc một storage location, tùy batch level. Ba khái niệm có thể cùng xuất hiện; không được cộng chúng như ba lượng hàng độc lập.

### 2.3. Inspection lot và usage decision: hiệu lực ở cấp nghiệp vụ kiểm tra

- **Inspection lot**: hồ sơ kiểm tra được hệ thống tạo cho tình huống tương ứng, gắn với vật tư, plant, nguồn chứng từ, lượng kiểm tra, characteristics, sampling và trạng thái.
- **Results recording**: nhân viên ghi các giá trị đo, đánh giá đặc tính và sự phù hợp mẫu. Việc nhập kết quả **không mặc nhiên** làm hàng được phát hành.
- **Usage decision (UD)**: quyết định sử dụng/chấp nhận hoặc từ chối lô kiểm tra bởi người có thẩm quyền. Tùy cấu hình, UD và **stock posting** có thể là các bước riêng hoặc được thực hiện trong cùng quy trình; cần kiểm tra cả hai trạng thái.
- **Quality notification**: hồ sơ mô tả sự không phù hợp, nguyên nhân, trách nhiệm, nhiệm vụ, biện pháp khắc phục và bằng chứng. Nó có thể liên kết inspection lot và batch; **không tự động chuyển stock hay đổi batch status** trừ khi có workflow/action được thiết kế.

**Điểm cốt lõi:** một inspection lot có UD “reject” không tự bảo đảm mọi quantity đã vào blocked stock; một batch có trạng thái unrestricted cũng không chứng minh mọi quantity trong batch đã được QM phát hành.

## 3. Bản đồ đối tượng và luồng xử lý

```mermaid
flowchart TD
    A["Nhận hàng / hoàn thành sản xuất / trả hàng"] --> B["Xác định material, plant, batch, loại tồn kho"]
    B --> C{"Có kiểm tra QM theo nguồn và cấu hình?"}
    C -- "Có" --> D["Inspection lot + quality inspection stock nếu kích hoạt"]
    C -- "Không / skip theo cấu hình" --> E["Áp dụng quy tắc kiểm soát stock/batch khác"]
    D --> F["Lấy mẫu, ghi kết quả, phát hiện không phù hợp"]
    E --> G{"Có dấu hiệu chất lượng không đạt?"}
    F --> G
    G -- "Không" --> H["UD đạt + stock posting theo chính sách"]
    G -- "Có" --> I["Cách ly vật lý + chặn xử lý số lượng/batch thích hợp"]
    I --> J["Quality notification + đánh giá rủi ro / phạm vi ảnh hưởng"]
    J --> K{"Quyết định của QA và bộ phận liên quan"}
    K --> L["Kiểm tra lại / rework rồi tái đánh giá"]
    K --> M["Đưa vào blocked stock / tiếp tục hold"]
    K --> N["Trả nhà cung cấp"]
    K --> O["Scrap / hủy theo phê duyệt"]
    K --> P["Chấp nhận có điều kiện theo kiểm soát"]
    L --> K
    H --> Q["Đối chiếu lượng, stock, batch status, chứng từ và bút toán"]
    M --> Q
    N --> Q
    O --> Q
    P --> Q
```

Phân biệt **ngăn dùng trên hệ thống** với **cách ly vật lý**: một nhãn “HOLD” trong kho không đảm bảo batch đã bị hệ thống chặn. Ngược lại, stock bị chặn trên SAP nhưng kiện hàng không được tách khu vực hay khóa tác vụ kho vẫn gây rủi ro thao tác vật lý, đặc biệt khi có WMS/EWM.

## 4. Dữ liệu chủ và cấu hình phải kiểm tra

| Nhóm | Dữ liệu/thiết lập | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Material master | Batch management indicator, batch determination/handling, yêu cầu SLED | Vật tư có bắt buộc batch? Các plant đã thống nhất logic không? |
| Batch level / batch status management | Scope của batch ID và trạng thái restricted/unrestricted, quyền sửa | Thao tác một plant có ảnh hưởng nơi khác không? |
| Batch classification | Class, đặc tính như ngày sản xuất, SLED, chất lượng, nhà cung cấp | Có lưu bằng chứng nguồn, đặc tính và đánh giá để chọn batch không? |
| QM trong material master | QM view, inspection setup, loại inspection kích hoạt | Nguồn hàng đang xét có tạo inspection lot không? |
| Inspection type | Ví dụ **01** cho hàng mua theo PO, **04** cho nhập kho từ sản xuất, tùy cấu hình | Có **post to inspection stock** và quy tắc lot creation không? |
| Inspection plan / sampling | Đặc tính kiểm tra, phương pháp, mẫu, giới hạn kỹ thuật | Có thể đưa ra UD có căn cứ không? |
| Catalogs, selected sets, UD codes | Mã quyết định đạt/không đạt và follow-up actions | Có cơ chế chặn, thông báo, chuyển hướng xử lý phù hợp không? |
| Quality notification | Notification type, defect codes, cause, task, activity, trách nhiệm | Có lưu sai lỗi, người phê duyệt và CAPA/8D nếu dùng không? |
| MM stock postings | Stock type, movement types, storage location, batch, special stock | Có thể chuyển đúng lượng, đúng plant, đúng batch không? |
| PP, MM, SD, EWM | Production order, inbound/GR, delivery, warehouse task, batch determination | Chặn đã lan tới các luồng cấp nguyên liệu và giao hàng đang mở chưa? |
| Authorization & workflow | Người ghi kết quả, người UD, người đổi batch status, người cho phép scrap/return | Có tách người kiểm định và người phê duyệt ở các quyết định rủi ro không? |
| FI/CO | Valuation area, valuation class, standard/moving price, tài khoản scrap/price differences | Giao dịch phát sinh có bút toán và đối tượng chi phí đúng không? |

Không có quy tắc “mọi goods receipt đều tạo inspection lot”. Việc sinh lot phụ thuộc nguồn nhận, inspection type, thiết lập QM và cả tình huống skip/dynamic modification; phải đọc **chứng từ nhập thực tế** và kiểm tra lot đã sinh ra hay chưa.

### 4.1. Những câu hỏi cần chốt trong workshop

1. Batch restricted ảnh hưởng đến các plant/storage location nào? Có cần **chặn toàn batch** khi một mẫu lỗi, hay chỉ chặn **quantity xác định**?
2. Tồn kho không đạt được xử lý ở **inspection stock**, **blocked stock** hay **restricted-use stock** trong từng giai đoạn? Điều kiện mở chặn là gì?
3. Người nào được ghi nhận kết quả, người nào được đưa UD, ai có quyền đổi batch status, ai phê duyệt scrap?
4. Sau “reject”, hàng cần trả nhà cung cấp, rework, downgrade dùng mục đích khác, kiểm tra lại hay hủy? Có giới hạn thời gian xử lý không?
5. Có kích hoạt **auto stock posting**, workflow, EWM quality integration hoặc batch determination trên đơn hàng/giao hàng không?
6. Phải giữ những bằng chứng nào để chứng minh **nhận hàng → kiểm nghiệm → quyết định → chuyển kho → tiêu hủy/trả hàng → hạch toán**?

## 5. Khi nào nên restrict batch, khi nào chuyển sang blocked stock?

| Tình huống | Cách kiểm soát đề xuất | Vì sao |
| --- | --- | --- |
| Chưa biết lô nào bị ảnh hưởng nhưng có nghi vấn liên quan **toàn batch** | Đánh giá khóa **batch status = restricted**, đồng thời giữ các quantity hiện hữu trong loại tồn kho thích hợp | Ngăn sử dụng theo phạm vi batch trong lúc truy vết |
| Có **200 EA lỗi xác định** trong batch 1.000 EA, có chứng cứ nhận diện và tách vật lý | Chuyển **200 EA** sang blocked stock; xử lý 800 EA còn lại theo UD và chính sách | Kiểm soát ở cấp quantity, tránh giữ quá rộng khi QA chứng minh phần còn lại đạt |
| Hàng mới nhận đang đợi kiểm tra bắt buộc | Nhập vào **quality inspection stock** nếu inspection setup hỗ trợ và lot được tạo | Cho phép QM quản lý trước quyết định |
| Batch có mọi kết quả đạt và đã xử lý đầy đủ tồn kho kiểm tra | UD đạt, stock posting và **đánh giá bỏ restricted** nếu từng khóa batch | Cần kiểm tra cả số lượng tồn kho lẫn trạng thái batch |
| Lỗi hệ thống/thiếu chứng từ vận chuyển, chưa có kết luận chất lượng | Có thể dùng blocked stock theo quy trình logistics riêng | Không quy đổi mọi lý do chặn thành reject QM |
| Hàng đã xuất/giao trước khi phát hiện lỗi | Kích hoạt truy xuất, dừng các giao dịch còn mở và quy trình chất lượng/thu hồi theo phạm vi | Đổi batch status không tự thu hồi hàng đã giao |

**Giới hạn của kiểm soát theo quantity:** nếu vật liệu là một khối đồng nhất (ví dụ hóa chất lỏng chưa phân tách), không được tự giả định rằng có thể xác định 200 kg lỗi và 800 kg đạt. Chỉ cho phép “giải phóng một phần” khi mẫu đại diện, phương pháp phân tách, nhận diện vật lý, kết quả thử nghiệm và phê duyệt QA đủ căn cứ. Nếu không, khóa toàn bộ batch rồi tổ chức kiểm nghiệm bổ sung.

## 6. Quy trình nhận hàng, kiểm tra và chuyển kho trong SAP

### 6.1. Nhánh nhập hàng từ nhà cung cấp

1. **Kiểm tra PO**: mã vật tư, plant, storage location, quantity, UoM, supplier, batch quản lý và inspection requirement. So PO với giao hàng thực tế.
2. **Ghi goods receipt (GR)** theo quy trình; với môi trường có inspection type **01** phù hợp, GR có thể tạo **inspection lot** và đưa hàng vào quality inspection stock. Ghi material document, batch number và số lot.
3. **Xem inspection lot**: kiểm tra nguồn PO/item, số lượng kiểm tra, ngày, batch, trạng thái và kế hoạch kiểm nghiệm. Mẫu transaction quen thuộc trong hệ thống cho phép: **QA32/QA33** để làm việc/xem inspection lots, các ứng dụng Fiori tương ứng theo phiên bản.
4. **Lấy mẫu, ghi nhận kết quả**: kết quả định lượng/định tính, người đo, ngày giờ, đặc tính nào ngoài giới hạn. Nếu không đạt, tạo/liên kết quality notification theo chính sách.
5. **Đánh giá phạm vi ngăn sử dụng:** nếu nguy cơ tác động toàn batch, quyết định restricted batch; nếu chỉ một quantity xác định, kiểm soát stock posting/cách ly lượng hàng đó. Đồng bộ thông tin với kho và các quy trình xuất.
6. **Thực hiện UD** bằng vai trò QA được ủy quyền; tham khảo **QA11** cho usage decision trong hệ thống hỗ trợ, hoặc ứng dụng tương ứng. UD phải phản ánh kết quả và phương án xử lý đã phê duyệt.
7. **Stock posting** theo quyết định: phần đạt sang unrestricted-use nếu đủ điều kiện; phần không đạt sang blocked, scrap, return hoặc xử lý đặc biệt theo nguồn lot và chức năng đang dùng. Kiểm tra trạng thái **stock posting completed** riêng với trạng thái UD.
8. **Đối chiếu tồn kho và chứng từ**: inspection lot, material documents, stock overview, batch master, PO history và FI documents (nếu có), sau đó đóng/hoàn thành quality notification khi CAPA đủ bằng chứng.

Khi inspection lot đang kiểm soát **stock-relevant quantity**, không cố dùng MM posting thủ công để lách quyết định QM. Một số giao dịch chuyển kho bị chặn hoặc cần stock posting đúng qua QM; xử lý theo cơ chế đã cấu hình và lưu dấu vết.

### 6.2. Nhánh hàng sản xuất nội bộ

Với inspection type như **04** được kích hoạt theo quy trình, **goods receipt từ production/process order** có thể tạo inspection lot và đưa thành phẩm vào quality inspection stock. Khi lỗi phát hiện ở sản xuất, cần liên kết **production order, batch thành phẩm, lệnh/chặng công đoạn, component batch, confirmation, goods movements** và thông báo chất lượng.

- Nếu cần **rework**, phải làm rõ có tạo rework order, thêm operation, xử lý qua quality notification hay quy trình khác. Không dùng một thao tác “unblock” để thay thế việc sửa lỗi.
- Nếu cần **scrap**, kiểm tra số lượng phế phẩm đã được ghi trong confirmation và số lượng thực tế trong kho. **Không scrap hai lần** cho một lượng đã bị hạch toán/phân loại là phế phẩm trong quy trình nguồn.
- Nếu cần **trace-back**, từ thành phẩm tìm các batch nguyên liệu đã cấp phát; từ nguyên liệu lỗi tìm các production orders, thành phẩm và deliveries có liên quan.

### 6.3. Nhánh hàng bán trả lại hoặc khiếu nại khách hàng

Hàng bị khách trả có thể đi qua **returns order / returns delivery / stock posting** và các đối tượng QM tương ứng tùy thiết kế SD–QM–MM. Cần xác định **batch trên chứng từ giao ban đầu**, batch của hàng trả, số lượng thực nhận, sở hữu hàng, refund/credit memo và quyết định tái nhập hay scrap. Không gộp hàng trả thành hàng đạt chỉ vì đã nhận về nhà máy.

## 7. Stock posting và movement type: đọc đúng bản chất

Bảng sau dùng các **movement type chuẩn thường gặp trong IM** để định hướng kiểm thử. **Không phải mọi bước đều có sẵn trong mọi màn hình hoặc mọi bản triển khai**; movement qua UD, special stock, EWM và thiết lập khách hàng có thể khác. Luôn xác minh chứng từ và reversal từ cấu hình thực tế.

| Ý định nghiệp vụ | Movement type tham chiếu phổ biến | Kiểm tra |
| --- | --- | --- |
| Nhận hàng PO | **101** | Goods receipt, batch, stock type thực tế, inspection lot nếu sinh |
| Từ quality inspection sang unrestricted-use | **321** | Có thẩm quyền/UD, đúng số lượng, batch và lot |
| Từ unrestricted-use sang quality inspection | **322** | Có được phép và có lot/nguồn kiểm tra thích hợp không |
| Từ blocked sang unrestricted-use | **343** | Bằng chứng cho phép release và các hạn chế batch vẫn còn hay không |
| Từ unrestricted-use sang blocked | **344** | Đúng quantity, plant/SLoc, lý do cách ly |
| Từ blocked sang quality inspection | **349** | Tình huống tái kiểm tra và liên kết QM hợp lệ |
| Từ quality inspection sang blocked | **350** | Quyết định rejection/hold và trạng thái lot sau posting |
| Scrap từ unrestricted-use | **551** | Tài khoản và thẩm quyền phế phẩm |
| Scrap từ quality inspection | **553** | Có nằm trong stock posting được phép và quantity thực tế |
| Scrap từ blocked stock | **555** | Không hủy lặp một lượng đã trả hàng hay scrap |
| Đổi batch status trong hệ thống quản lý batch status | Có thể liên quan phân loại unrestricted/restricted và movement tương ứng theo cấu hình | Phải đọc stock category và lịch sử thực tế, không suy từ mô tả trạng thái |

Các mã ở bảng là **tham chiếu phổ biến**, không phải chỉ dẫn bấm lệnh độc lập. Nếu inspection lot chưa đủ trạng thái để stock posting, cần xử lý QM trước. Nếu có EWM, việc thay đổi stock type trong ERP còn có thể yêu cầu cập nhật **warehouse stock, handling unit, warehouse task** theo quy trình tích hợp.

### 7.1. Chặn trong ERP và chặn trong kho vật lý

Một số triển khai EWM có **Q-stock category**, inspection document, stock attribute hoặc thao tác warehouse task riêng. Người triển khai phải kiểm chứng rằng:

- Số lượng **quarantine** trên sàn kho khớp với stock được chặn trong SAP; HU/bin/serial nếu có được nhận diện đúng.
- Các **warehouse tasks, picking waves, delivery items** đã tạo trước khi QA chặn hàng được rà soát, dừng hoặc hủy theo quy trình.
- Người vận hành không thể “đổi bin” hoặc chọn batch thay thế để làm mất dấu kiểm soát hàng lỗi.
- Sự kiện release được truyền đúng qua ERP–EWM; lỗi giao tiếp không bị hiểu là hàng đã được mở chặn trên cả hai hệ thống.

## 8. Các hướng xử lý hàng không đạt

| Hướng xử lý | Điều kiện chọn | Bằng chứng bắt buộc | Kết quả hệ thống cần đối chiếu |
| --- | --- | --- | --- |
| **Tiếp tục hold** | Chưa có đủ dữ kiện xác định phạm vi lỗi hoặc nguyên nhân | Số lot, batch, defect, đánh giá rủi ro, người chịu trách nhiệm | Restricted batch hoặc blocked/inspection stock theo quyết định; cảnh báo tồn đọng |
| **Kiểm tra lại** | Kết quả đáng nghi, mẫu/lab cần xác minh | Mẫu, tiêu chuẩn thử, kết quả trước/sau, người phê duyệt | Trạng thái stock tiếp tục bị kiểm soát tới khi có quyết định mới |
| **Rework / sửa chữa** | Có quy trình sửa lỗi được thẩm định, khả thi và kinh tế | Hướng dẫn công nghệ, lệnh/tác vụ, vật tư tiêu hao, kết quả tái kiểm | Chứng từ PP/MM/CO và bằng chứng sau sửa trước release |
| **Accept with concession / deviation** | Sai lệch được quyền chấp nhận có điều kiện, tuân thủ yêu cầu pháp lý/khách hàng | Mã concession, phê duyệt, giới hạn sử dụng, ngày hiệu lực | UD và stock posting phù hợp, ghi điều kiện batch/delivery khi cần |
| **Return to supplier** | Lỗi thuộc phạm vi nhận mua, NCC chấp nhận và chính sách cho phép | PO/GR/batch, khiếu nại, return authorization, số lượng thực trả | Return/return delivery, material document, PO history, credit memo nếu có |
| **Scrap / hủy** | Không có cách xử lý đạt yêu cầu hoặc không kinh tế, đã phê duyệt | Lý do, số lượng, cân/đếm, chứng nhận hủy, người duyệt | Goods issue scrap, cập nhật tồn, giá trị FI/CO khi vật tư được định giá |
| **Tách batch / phân loại lại** | Có cơ sở nhận diện, truy vết và phương pháp phân tách được QA chấp thuận | Batch nguồn/đích, quantity, lý do, kiểm tra sau tách | Lịch sử lot/batch và chuyển kho nhất quán; không xóa nguồn gốc |

Không mặc định **“reject” đồng nghĩa “scrap”**: hàng bị từ chối có thể cần trả NCC, bảo quản để điều tra, sửa chữa hay tái kiểm. Quy trình xử lý phải bảo vệ bằng chứng và có khả năng truy về người ra quyết định.

### 8.1. Quy trình ra quyết định có kiểm soát

```text
Khi phát hiện nonconformance:
  xác minh material + plant + storage location + batch + quantity
  liên kết inspection lot / production order / PO / delivery liên quan
  ghi defect và bằng chứng kiểm tra
  đánh giá phạm vi ảnh hưởng: toàn batch hay quantity có thể tách
  yêu cầu QA phê duyệt biện pháp cách ly
  cập nhật batch status / stock type và cách ly vật lý phù hợp
  mở quality notification với owner và hạn xử lý
  phê duyệt một phương án: retest, rework, return, concession, scrap
  thực hiện stock posting và chứng từ tác nghiệp tương ứng
  đối chiếu quantity, batch, lot, logistics documents và FI/CO
  xác nhận ngăn chặn tái diễn, đóng nhiệm vụ và lưu audit trail
```

Đây là **logic kiểm soát nghiệp vụ**, không phải đoạn mã chạy trực tiếp hay cam kết rằng SAP có một workflow duy nhất cho toàn bộ chuỗi.

## 9. Tình huống thực hành định lượng: kiểm định nguyên liệu đầu vào

### 9.1. Đề bài

Nhà máy giả định **1000** nhận **1.000 KG** nguyên liệu **RM-QM-01** theo **PO 4500200100, item 10**. Vật tư được quản lý batch. Batch nhận là **B-QM-001**; inspection type nhận hàng mua đã được kích hoạt và cấu hình đưa lượng nhập vào **quality inspection stock**. Giả định không có tồn đầu kỳ hoặc biến động ngoài các số lượng trong bài.

- GR được ghi cho **1.000 KG**; hệ thống tạo **inspection lot 1000004701**. Mã chứng từ và mã lot đều là **dữ liệu minh họa**.
- Sau lấy mẫu và điều tra, QA xác nhận có đủ bằng chứng tách vật lý phần đạt và phần không đạt: **700 KG đạt**, **200 KG phải giữ để phân tích/đề nghị nhà cung cấp xử lý**, **100 KG không thể sử dụng và được phê duyệt hủy**.
- Đơn giá trị giá minh họa: **45.000 VND/KG**, giả định vật tư được đánh giá theo giá này và không có chênh lệch trong ca. **Chưa có return to vendor** trong diễn biến đang xét.
- Hàng bị tách bằng mã vị trí/nhãn và biên bản cân; QA không còn nghi ngờ tác động toàn batch đối với 700 KG đạt. Nếu không chứng minh được phân tách, phải áp dụng biện pháp hold nghiêm ngặt hơn như mô tả ở mục 5.

**Nhiệm vụ:** xác định stock posting phù hợp, số lượng cuối cùng từng stock type, giá trị tồn còn lại, khả năng phát sinh bút toán và những chứng từ cần đối chiếu.

### 9.2. Phương án nghiệp vụ và đối chiếu

| Bước | Quality inspection stock | Unrestricted-use stock | Blocked stock | Scrap lũy kế |
| --- | ---: | ---: | ---: | ---: |
| Sau GR 1.000 KG | 1.000 | 0 | 0 | 0 |
| Chuyển 700 KG đạt | 300 | 700 | 0 | 0 |
| Chuyển 200 KG cần giữ | 100 | 700 | 200 | 0 |
| Scrap 100 KG đã được duyệt | 0 | 700 | 200 | 100 |

**Phép kiểm tra conservation:**

```text
Lượng đã nhận = 1.000 KG
= 700 KG unrestricted
+ 200 KG blocked
+ 0 KG quality inspection
+ 100 KG scrap lũy kế

Giá trị hàng đã nhận = 1.000 × 45.000 = 45.000.000 VND
Giá trị tồn còn lại = (700 + 200) × 45.000 = 40.500.000 VND
Giá trị scrap lý thuyết = 100 × 45.000 = 4.500.000 VND
```

Các movement tham chiếu thông thường cho tình huống này có thể là **321** (QI → unrestricted, 700 KG), **350** (QI → blocked, 200 KG) và **553** (scrap từ QI, 100 KG), khi được chức năng **QM stock posting/UD** và cấu hình thực tế cho phép. Nếu hệ thống tạo các posting theo luồng khác hoặc tự động theo UD, phải kiểm tra **material document thực tế** để xác nhận, không nhập lặp bằng MM.

**Bút toán:** chuyển loại tồn kho **QI → unrestricted/blocked trong cùng valuation area** thông thường không làm thay đổi tổng giá trị hàng tồn kho, nên không mặc nhiên có bút toán chi phí mới; **scrap 100 KG** đối với vật tư có định giá thường làm giảm tồn kho và ghi chi phí/phế phẩm theo account determination. Số **4.500.000 VND** chỉ là giá trị kỳ vọng theo giả định, không phải một cặp tài khoản Nợ/Có bắt buộc cho mọi SAP.

### 9.3. Hành động cần thực hiện theo thứ tự

1. Kiểm tra GR, inspection lot, material, plant, storage location, batch và lot quantity **1.000 KG**.
2. Ghi kết quả thử nghiệm, defect và quality notification nếu policy yêu cầu.
3. Gắn bằng chứng 700/200/100 KG có thể nhận diện vật lý, có quyết định **UD** và phê duyệt scrap theo phân quyền.
4. Post các lượng sang đúng stock type/ra khỏi tồn theo chức năng QM; xử lý việc restricted batch nếu trước đó đã khóa toàn batch: **không mở restricted khi QA còn cho rằng 200 KG blocked có thể tác động đến toàn batch**.
5. Đọc **stock overview** và lịch sử material documents; xác minh unrestricted 700, blocked 200, QI 0 và GI scrap 100 KG.
6. Đọc account document của posting scrap (nếu có theo valuation), xác minh lượng, giá trị và đối tượng chi phí; không giả định hai chuyển kho nội bộ đã tạo thêm chi phí.
7. Bàn giao 200 KG cho quy trình xử lý NCC/điều tra. Nếu sau đó trả NCC, đối chiếu chứng từ return **phát sinh sau** với blocked stock giảm 200 KG; không cộng việc trả vào phép tính cuối ca này.

### 9.4. Biến thể bắt buộc phân biệt

**Biến thể A — không tách được hàng đạt:** nếu mẫu nghi ngờ toàn bộ 1.000 KG và không chứng minh được 700 KG đạt riêng biệt, **không được phát hành 700 KG** chỉ vì có bảng tính. QA cần hold cả batch, đánh giá lại phương pháp kiểm định và traceability. Nếu quyết định restrict batch, phải xác minh ảnh hưởng đến các lượng tồn khác cùng batch theo batch level.

**Biến thể B — đã có đơn giao hàng chọn batch:** trước khi thực hiện stock posting/release, kiểm tra deliveries, reservations, production staging hoặc warehouse tasks đang mở sử dụng B-QM-001. Xác minh những tác vụ chưa hoàn tất bị dừng hoặc được đổi batch theo thẩm quyền; hệ thống chỉ đổi batch status sau khi picking xong không tự thu hồi hàng đã rời kho.

**Biến thể C — trả NCC 200 KG:** khi được NCC và bộ phận mua xác nhận, xác minh 200 KG đúng PO/GR/batch, chọn return movement phù hợp với nguồn stock và luồng được cấu hình, liên kết PO history/return delivery và bút toán điều chỉnh khi phát sinh. Không vừa **scrap** vừa **return** cùng 200 KG.

## 10. Đối chiếu dữ liệu giữa QM, MM, PP, SD và FI/CO

| Phân hệ / đối tượng | Trường cần đối chiếu | Sai lệch thường gặp |
| --- | --- | --- |
| **QM inspection lot** | Lot number, origin, material, plant, batch, lot quantity, result, UD, stock posting status | UD đã ghi nhưng lượng QI vẫn còn; lot quantity khác stock-posting quantity |
| **QM notification** | Defect, batch, affected quantity, nguyên nhân, task, owner, decision | Notification đóng trong khi hàng vẫn chưa cách ly hoặc chưa hoàn tất xử lý |
| **MM material document** | Posting date, movement, material, plant, SLoc, batch, quantity, UoM, reversal | Chuyển nhầm lô/kho; 100 KG scrap hạch toán hai lần |
| **Batch master/classification** | Batch identifier, status, SLED, đặc tính, thay đổi có lịch sử | Batch bị mở restricted sớm; đổi trạng thái không đúng phạm vi batch level |
| **PP production order** | Order, component batch, issue/receipt quantity, rework/scrap, confirmation | Nguyên liệu thuộc batch bị hold vẫn xuất cấp; phantom/alternate BOM làm sai trace |
| **MM Purchasing / PO history** | Supplier, PO/item, GR, return, debit/credit, vendor claim | Return được ghi 200 KG nhưng hàng blocked chưa xuất; trừ tồn sai |
| **SD / delivery** | Sales order, batch determination, picked/delivered quantity, returns | Batch bị hold vẫn hiện trên delivery chưa giao hoặc đã xuất trước sự cố |
| **FI / CO** | Accounting document, valuation area, material price, scrap accounts, cost center/order | Giá trị scrap sai do giá định giá, valuation type hoặc tài khoản tự động |

**Công thức đối soát số lượng theo scope đã thống nhất:**

```text
Tồn cuối kỳ theo từng material/plant/SLoc/batch/stock type
= Tồn đầu kỳ + nhập hợp lệ - xuất hợp lệ
  + chuyển vào stock type - chuyển ra stock type

Tổng tồn vật lý cuối kỳ của batch
= Tổng các stock type/special stock phù hợp
  (chỉ cộng mỗi quantity một lần)

Lượng phát hiện không đạt
= Lượng đang hold + lượng đã tái xử lý/đã duyệt
  + lượng đã return + lượng đã scrap
  (phân tách rõ khoảng thời gian và trạng thái, không đếm trùng)
```

Không lấy “tổng quantity của tất cả inspection lots” làm tổng tồn kho: một batch có thể có nhiều lot theo nhiều nguồn/thời điểm, còn quantity của lot có thể đã chuyển trạng thái. Cần lấy **stock overview tại thời điểm chốt**, danh sách chứng từ và audit của inspection lot.

### 10.1. Các màn hình/giao dịch tham chiếu

| Nhu cầu | Ví dụ công cụ trên hệ thống cho phép | Lưu ý |
| --- | --- | --- |
| Xem hoặc xử lý inspection lot | **QA32**, **QA33**, ứng dụng Fiori QM tương ứng | Kiểm tra ngày, batch, nguồn chứng từ, UD, stock posting |
| Ghi usage decision | **QA11**, thay đổi/xem qua giao dịch QM thích hợp | Chỉ người được ủy quyền; không bỏ qua kết quả/tiêu chí |
| Xem/sửa batch master | **MSC3N** (xem), **MSC2N** (thay đổi) khi có | Xác định quyền và scope batch status/classification |
| Xem stock type theo material/batch | **MMBE** hoặc ứng dụng stock overview | Kiểm tra theo plant/SLoc/batch và các stock category |
| Xem material document/goods movement | **MB51**, **MIGO** hoặc ứng dụng Fiori tương ứng | Tra loại chuyển động, chứng từ gốc và reversal |
| Chất lượng không phù hợp | **QM01/QM02/QM03** nếu sử dụng quality notification | Notification là hồ sơ xử lý, chưa phải stock posting |

Mã transaction chỉ là định hướng trên các hệ thống còn hỗ trợ; tenant S/4HANA có thể dùng ứng dụng Fiori thay thế và hạn chế thao tác ở giao diện cổ điển.

## 11. Kiểm soát phân quyền và dấu vết kiểm toán

Do tác động trực tiếp đến sản xuất, giao hàng, hao hụt và báo cáo tài chính, quy trình cần phân quyền rõ:

| Vai trò | Trách nhiệm | Giới hạn cần kiểm soát |
| --- | --- | --- |
| QC inspector | Lấy mẫu, ghi nhận kết quả và bằng chứng | Không tự ý release hàng không đạt nếu không được ủy quyền |
| QA lead / QA approver | Phê duyệt kết luận, UD, quyết định hold/release | Phải có lý do và căn cứ cho concession, chấp nhận lại |
| Warehouse / MM | Cách ly và thực hiện stock posting đã được phê duyệt | Không tự sửa kết quả QM hoặc bỏ hạn chế batch |
| Purchasing | Làm việc với NCC về return, replacement và claim | Không tự quyết định release chất lượng |
| Production / PP | Ngăn sử dụng, xử lý rework, truy vết batch thành phần | Không dùng vật tư bị hold qua vật tư thay thế không được phê duyệt |
| Finance / CO | Đối chiếu giá trị tồn, scrap, credit/debit và chi phí | Không dùng thủ thuật hạch toán để thay thế quyết định chất lượng |
| SAP Functional / Basis / Security | Kiểm soát cấu hình, authorization, tích hợp và log | Không chỉnh trực tiếp dữ liệu trạng thái để che sai lệch nghiệp vụ |

Lịch sử tối thiểu cần giữ: **ai phát hiện — lúc nào — vật tư/batch/lot/quantity — bằng chứng — quyết định — người phê duyệt — chứng từ kho tạo ra — đối tượng kế toán liên quan — hành động phòng ngừa tái diễn**.

Khi sửa lỗi thực tế phải ưu tiên **reversal và nghiệp vụ điều chỉnh có truy vết**. Không xóa material document, gán lại batch để che nguồn gốc, đổi ngày chứng từ không có cơ sở hoặc sửa thẳng bảng dữ liệu.

## 12. Ma trận UAT bắt buộc

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TC01 | Nhận PO 1.000 KG material có batch/QM inspection type 01 | GR đúng PO/item/batch; inspection lot và QI quantity đúng nếu cấu hình yêu cầu |
| TC02 | Vật tư không kích hoạt inspection type tại plant | Không giả định có lot; ghi nhận luồng stock theo setup thực tế |
| TC03 | Ghi results recording nhưng chưa UD | QI/hold không tự hết; hàng chưa được xem là QA release |
| TC04 | UD đạt với stock posting được phép | Lot, quantity, stock type sau release khớp; không còn QI lượng đã post |
| TC05 | UD reject nhưng chưa stock posting hoàn tất | Phát hiện lot còn lượng chưa xử lý; không đánh dấu hoàn tất giả |
| TC06 | Chuyển 700 KG từ QI sang unrestricted | Trạng thái và quantity đúng; không tạo 700 KG mới ngoài stock |
| TC07 | Chuyển 200 KG từ QI sang blocked | Blocked 200 KG, không thể dùng trong cấp phát thông thường |
| TC08 | Scrap 100 KG từ QI theo phê duyệt | Giảm stock 100 KG; material/accounting documents và giá trị phù hợp |
| TC09 | Đối soát toàn ca 1.000 KG | Unrestricted 700 + blocked 200 + scrap 100 = 1.000 KG |
| TC10 | Restrict batch có nhiều SLoc/plant theo batch level | Phạm vi restricted được xác minh; các luồng ATP/issue/delivery kiểm tra đúng |
| TC11 | Batch restricted nhưng có quantity unrestricted stock | Không kết luận stock đã dùng được; kiểm tra toàn bộ cơ chế hạn chế |
| TC12 | Số lượng lỗi chỉ xác định được theo batch, chưa tách được | Không release một phần khi thiếu bằng chứng; hold phù hợp |
| TC13 | Có phiếu pick/warehouse task mở trước lúc hold | Tác vụ được rà soát/dừng hoặc xử lý theo tích hợp EWM |
| TC14 | Batch nằm trên production order chưa xuất nguyên liệu | Không có goods issue trái với trạng thái hạn chế và policy |
| TC15 | Batch đã giao trước khi phát hiện lỗi | Tra cứu where-used, delivery/shipments và xử lý sự cố theo phạm vi |
| TC16 | Retest đạt và muốn bỏ hold | Có kết quả/UD mới hoặc quyết định hợp lệ; batch và stock được release đúng thứ tự |
| TC17 | Rework qua production/process order | Liên kết nguyên liệu, thành phẩm, scrap và actual costs; hàng chỉ release sau xác nhận đạt |
| TC18 | Return 200 KG blocked cho NCC | Chứng từ trả phù hợp PO/GR/batch, giảm đúng số lượng; không scrap trùng |
| TC19 | Chuyển đổi số lượng giữa KG và EA hoặc batch UoM | UoM và lượng quy đổi đúng, không tạo chênh lệch do rounding |
| TC20 | Người không có quyền đổi batch status/UD/scrap | Từ chối đúng với thông báo và audit phù hợp |
| TC21 | Scrap với giá định giá khác giả định 45.000 VND/KG | Truy account determination/valuation thay vì ép FI khớp số minh họa |
| TC22 | Quality notification đã hoàn thành nhưng batch vẫn hold | Hệ thống hiển thị rõ outstanding action; không tự suy diễn release |
| TC23 | Reversal của posting sai quantity/stock type | Tạo nghiệp vụ đảo đúng chứng từ, lưu log và kiểm tra tồn cuối |
| TC24 | MRP/ATP hoặc giao hàng khi batch đang restricted | Kết quả phù hợp scope/config; không cho phép xuất trái chính sách chất lượng |

Với mọi test phải ghi **input, stock trước thao tác, thao tác và quyền, expected, actual, material document/inspection lot/batch, chứng cứ, kết quả Pass/Fail và defect ID**. Chỉ thực hiện trong môi trường kiểm thử được phép; không thử đổi trạng thái hàng thật đang phục vụ khách hàng.

### 12.1. Biểu mẫu bằng chứng cho test trọng tâm

```text
Test ID: TC08
Material: RM-QM-01      Plant: 1000      Batch: B-QM-001
Inspection lot: 1000004701
Initial stock: QI 100 KG remaining (after 700 KG release + 200 KG blocked)
Approved action: Scrap 100 KG from QI
Expected stock: QI 0; unrestricted 700; blocked 200
Expected inventory value decrease: 4.500.000 VND (giả định 45.000 VND/KG)
Actual: <Ghi material document, movement type, quantity, FI doc/value>
Approval: <Mã phê duyệt QA + phê duyệt scrap có thẩm quyền>
Evidence: <Trích xuất lot stock posting + MMBE + chứng từ + biên bản hủy>
Result: PASS / FAIL
```

## 13. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có khả năng | Cách xác minh và sửa |
| --- | --- | --- |
| Chuyển UD nhưng tồn vẫn ở QI | UD và stock posting tách bước, posting chưa hoàn tất hoặc lỗi | Xem trạng thái lot, stock-relevant quantity và thông báo posting |
| Hàng đạt vẫn không chọn được trong delivery | Batch status restricted, SLED, ATP, special stock hoặc batch determination | So batch master, stock type, điều kiện chọn batch và lệnh giao hàng |
| Hàng lỗi nằm trong unrestricted stock | Chưa thực hiện chuyển loại, chỉ có notification, lỗi tích hợp | So GR/lot/stock posting và movement history; cách ly vật lý |
| Hàng blocked bị cấp ra production | Đã dùng đường xuất không đúng, pick trước khi hold hoặc quyền sai | Truy goods issue, thời gian batch hold, reservation/EWM task |
| Restrict batch gây chặn ngoài plant dự kiến | Batch level rộng hơn phạm vi giả định | Xác minh batch level và batch status management trước khi thực hiện |
| Chỉ một mẫu lỗi mà toàn batch bị chặn lâu | Chưa hoàn thành đánh giá phạm vi ảnh hưởng hoặc thiếu quy trình retest | Bổ sung sampling/traceability và tiêu chí giải phóng có phê duyệt |
| Hai lần scrap | Scrap ở confirmation PP rồi scrap thêm ở MM hoặc thao tác lại | Đối chiếu số lệnh, movement, quantity và reversal |
| Return to vendor nhưng PO history không khớp | Chọn nhầm stock type, nhầm PO, return chưa ghi hoặc reverse sai | So PO item, GR, return delivery/material document và tồn |
| FI scrap không đúng phép nhân số lượng × giá dự kiến | Material Ledger, giá chuẩn/trung bình, valuation type, account determination | Tra accounting document và giá trị tại posting date |
| Batch master unrestricted nhưng inventory blocked | Đang so hai lớp trạng thái khác nhau | Kiểm tra riêng batch status và stock type/quantity |
| Stock SAP đã release nhưng kho vẫn có nhãn HOLD | Chậm tích hợp EWM hoặc quy trình tháo cách ly chưa được xác nhận | Đối soát ERP–EWM–kho, chỉ xuất khi đủ bằng chứng |
| Quality notification đóng quá sớm | Thiếu điều kiện close hoặc nhiệm vụ CAPA chưa thực hiện | Đánh giá workflow, trách nhiệm và bằng chứng closure |

## 14. Báo cáo vận hành và KPI

| KPI | Định nghĩa minh họa | Điều cần chú ý |
| --- | --- | --- |
| Blocked Stock Aging | Thời gian quantity bị giữ tại blocked stock/restricted-use theo lô | Tách trường hợp chặn chất lượng và chặn hành chính |
| Inspection Lot Lead Time | Thời gian từ lot creation đến quyết định, đến hoàn tất stock posting | Không đánh đồng UD timestamp với thời điểm hàng thực sự được giải phóng |
| First Pass Yield | Tỷ lệ hàng đạt lần kiểm tra đầu theo đơn vị đo đã thống nhất | Cần quy định mẫu số và cách tính lot bị skip/dynamic modification |
| Nonconformance Rate | Quantity hoặc lot không đạt trên lượng được kiểm tra | Không trộn số lot với KG/EA trong cùng một tỷ lệ |
| Rework / Scrap Cost | Chi phí rework và scrap theo nguyên nhân, material, plant | Lấy chứng từ chi phí thực tế, không chỉ dùng giá kế hoạch |
| Supplier Defect Rate | Lượng lỗi theo NCC, PO/GR và kỳ | Cẩn trọng khác biệt đơn vị, đặc tính và nguồn cung |
| Rejected-to-Disposition Time | Thời gian từ phát hiện lỗi đến quyết định trả/rework/scrap/release | Có thể nhiều bước, lưu lịch sử thay vì chỉ trạng thái cuối |

Báo cáo nên cho phép drill-down **plant → material → batch → inspection lot → stock type → material document → accounting document**. Những con số đẹp ở báo cáo QM không đủ nếu tồn kho bị chặn vẫn có thể bị xuất cho sản xuất hoặc giao hàng.

## 15. Câu hỏi tự kiểm tra

1. **Batch restricted và blocked stock có giống nhau không?** Không. Một bên là điều khiển ở cấp batch, bên kia là loại tồn kho của một quantity; phạm vi và ảnh hưởng khác nhau.
2. **Nếu inspection lot có UD “accept” thì hàng chắc chắn đã vào unrestricted-use?** Không. Phải kiểm tra stock posting và các hạn chế batch/warehouse khác.
3. **Một quality notification có tự chuyển 200 KG vào blocked stock?** Không mặc nhiên. Phải có stock posting hoặc workflow tích hợp được cấu hình.
4. **Với lô 1.000 KG trong ví dụ, sau khi release 700, blocked 200 và scrap 100, còn bao nhiêu hàng vật lý?** **900 KG**, gồm 700 unrestricted và 200 blocked.
5. **Scrap 100 KG ở giá 45.000 VND/KG gây giảm hàng tồn giá trị bao nhiêu theo giả định?** **4.500.000 VND**; kiểm tra FI/CO thực tế theo định giá và cấu hình.
6. **Có được mở batch restricted khi phát hiện 700 KG đạt nhưng chưa chắc phạm vi lỗi của 300 KG còn lại?** Không. Phải đánh giá phạm vi và đáp ứng điều kiện release do QA phê duyệt.
7. **Vì sao cần kiểm tra delivery và warehouse task đang mở khi block batch?** Vì các tác vụ có thể đã chọn batch/pick trước khi thay đổi trạng thái; cập nhật trên SAP không tự làm hàng quay lại kho.
8. **Hàng trả NCC và hàng scrap được ghi như một hướng xử lý chung?** Không. Chứng từ, trách nhiệm, tồn kho và bút toán của chúng khác nhau; không ghi kép cùng quantity.
9. **UD reject có đồng nghĩa mọi hàng không đạt phải scrap không?** Không. Có thể hold, retest, rework, concession hoặc return theo quyết định có bằng chứng.
10. **Vì sao không đọc một số từ MMBE rồi kết luận inspection lot đã được xử lý?** Vì stock overview phản ánh tình trạng tồn hiện tại; phải đọc thêm lịch sử lot, UD, stock posting, batch status và chứng từ dịch chuyển.

## 16. Tiêu chí nghiệm thu và hồ sơ cần bàn giao

Quy trình quản lý batch status và chất lượng không đạt đạt yêu cầu khi chứng minh được:

1. Từng sự cố đều xác định được **material, plant, batch, quantity, nguồn chứng từ và phạm vi ảnh hưởng**.
2. Thao tác chặn được chọn đúng cấp **batch** hoặc **stock quantity**, được áp dụng cả trên hệ thống và tại kho vật lý, có kiểm soát các giao dịch xuất đang mở.
3. Inspection lot có kết quả/UD phù hợp, stock posting hoàn tất hoặc tồn việc được ghi rõ; quality notification liên kết đúng bằng chứng và nhiệm vụ.
4. Quantity sau cùng được đối chiếu theo **đầu kỳ + phát sinh**; không có lượng nào vừa scrap vừa return hoặc bị tính kép giữa stock types.
5. Các bước rework, return, scrap, release có quyền phê duyệt, chứng từ MM–PP–SD phù hợp và bút toán FI/CO thực tế được kiểm tra khi phát sinh.
6. Việc thay đổi batch status, reversal, concession hoặc đóng notification giữ đủ lịch sử kiểm toán, không làm mất thông tin truy xuất nguồn gốc.

**Hồ sơ đầu ra của bài học SAP_FUNCTIONAL:** ma trận quyết định batch restricted/blocked/QI, bảng cấu hình kiểm tra master data và QM inspection setup, sơ đồ quy trình nonconformance, biên bản đánh giá 700/200/100 KG, báo cáo đối chiếu stock–movement–FI, bằng chứng phân quyền và kết quả UAT. Bộ hồ sơ này giúp QA, kho, sản xuất, mua hàng và kế toán thống nhất cách chặn hàng lỗi, đưa ra quyết định có kiểm soát và xác minh tác động xuyên phân hệ.
