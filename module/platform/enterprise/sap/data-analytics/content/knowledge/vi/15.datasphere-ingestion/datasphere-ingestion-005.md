# Bật delta khi nguồn hỗ trợ và kiểm tra bản ghi thay đổi

> **Trọng tâm bài học:** Delta chỉ có ý nghĩa khi đường nạp cụ thể hỗ trợ đúng nguồn, đối tượng, đích và kiểu thay đổi cần dùng. Một flow không báo lỗi vẫn có thể để lại dữ liệu thiếu, cập nhật cũ hoặc bản ghi đáng lẽ đã bị xóa.
> **Nguyên tắc cốt lõi:** Chỉ chứng nhận trạng thái đích sau khi đối chiếu baseline, mốc liên tục và readback theo khóa với oracle độc lập; không dùng count hay trạng thái runtime thay bằng chứng dữ liệu.

## Mục tiêu học tập

- Lập bằng chứng hỗ trợ delta theo nguồn, container/object, đích và load type thay vì suy từ tên connection.
- Phân biệt Initial Only, Initial and Delta và Delta Only; chỉ ra vì sao bỏ initial có thể làm thiếu dữ liệu không thay đổi.
- Diễn giải insert, update và delete theo hợp đồng, tách ảnh sau cập nhật khỏi số gia tiền và tách từng currency.
- Thiết kế baseline và oracle độc lập tại cùng mốc; kiểm khóa thiếu/thừa, cột, null và bản sao trùng trước khi tổng hợp.
- Kiểm chứng zero-change, replay, out-of-order, dòng 0 và delete bằng các ca tổng hợp có kết quả tự đối chiếu.
- Phân biệt checkpoint đã áp dụng với đã chứng nhận; viết kết luận nêu rõ bằng chứng cục bộ và phần SAP runtime chưa kiểm.

## 1. Bối cảnh và phạm vi

Trong chương **Luồng nạp Datasphere**, bài này đi từ quyết định có được dùng delta hay không đến cách chứng minh dữ liệu sau thay đổi là đúng. Đây là một phần của module **SAP_DATA_ANALYTICS**: xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP; thực hành trích xuất CDS, mô hình hóa trong SAP Datasphere và BW/4HANA, khai thác SAP Business Data Cloud và SAP Analytics Cloud, kiểm tra phân quyền và đối chiếu số liệu với hệ thống nguồn.

**Ranh giới thực hành:** Toàn bộ chứng từ, khóa, số tiền và sự kiện dưới đây là dữ liệu tổng hợp. Mã JavaScript chỉ xử lý mảng và Map trong bộ nhớ, không gọi SAP, không tạo connection, không deploy, không chạy flow và không ghi cơ sở dữ liệu. Các bước trên giao diện được mô tả như một kế hoạch kiểm chứng cho môi trường thử nghiệm được cấp quyền, không phải xác nhận đã cấu hình thành công một tenant.

Bài không hướng dẫn cài connector, sửa annotation trên hệ thống nguồn, áp dụng SAP Note hoặc can thiệp hàng đợi nguồn. Nếu thiếu quyền hay thiếu khả năng hỗ trợ, dừng nhánh delta và ghi điều kiện cần xác minh; không tìm cách vượt kiểm soát.

## 2. Hiểu đúng đối tượng đang thay đổi

### 2.1. Delta của trạng thái khác delta của số tiền

Xét chứng từ A có số tiền 120,00 EUR, sau sửa còn 125,00 EUR. Nếu nguồn đưa **ảnh sau cập nhật**, đích phải thay 120,00 bằng 125,00; không cộng thêm 125,00 để thành 245,00. Nếu một extractor đưa **biến động có dấu** +5,00 thì cách xử lý lại khác. Nếu nguồn đưa ảnh trước và ảnh sau, hai ảnh cần được diễn giải theo hợp đồng của extractor, không đếm thành hai chứng từ.

Ba câu hỏi phải có câu trả lời riêng:

- **Nguồn phát gì?** Bản ghi trạng thái, ảnh thay đổi, biến động có dấu hay tập sự kiện kỹ thuật?
- **Đích lưu gì?** Trạng thái hiện hành, lịch sử thay đổi hay dữ liệu trung gian chờ áp dụng?
- **Báo cáo đọc gì?** Bảng đã áp dụng xóa, view có quy tắc hợp nhất hay một nhật ký còn nhiều phiên bản?

Một dòng delta kỹ thuật không nhất thiết tương ứng một dòng chứng từ mới. Một thao tác nghiệp vụ cũng không nhất thiết chỉ tạo một dòng delta. Do vậy, số bản ghi delta nhận được không được dùng làm số chứng từ cuối kỳ.

### 2.2. Ba load type không phải ba mức tốc độ

SAP phân biệt Initial Only là lấy dữ liệu ban đầu rồi kết thúc; Initial and Delta lấy dữ liệu ban đầu và tiếp tục các thay đổi; Delta Only bỏ dữ liệu đang có khi bắt đầu và chỉ lấy thay đổi tiếp theo. Cả connection nguồn lẫn connection đích phải hỗ trợ load type được chọn. Đây là điều kiện cần, chưa phải bằng chứng cho từng object. [SAP: Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).

| Mục đích của bài toán | Quyết định cần xem xét | Điều phải chứng minh |
|---|---|---|
| Một ảnh chụp riêng phục vụ đối chiếu | Initial Only | Phạm vi và thời điểm ảnh chụp đã được thống nhất |
| Một bản sao hiện hành bắt đầu từ trạng thái đầy đủ | Initial and Delta nếu đường nạp hỗ trợ | Initial hoàn thành, chuyển tiếp không hở và delta đúng |
| Chỉ quan tâm thay đổi phát sinh sau một mốc | Delta Only nếu cả hai phía hỗ trợ | Người dùng chấp nhận phạm vi không có lịch sử ban đầu |
| Đích đã có baseline nhưng muốn tiếp tục bằng delta | Chưa thể chọn chỉ vì “đã có dữ liệu” | Cơ chế hỗ trợ bàn giao baseline và delta, mốc bắt đầu, không trùng/không hở |

Không dùng Delta Only như một nút “bỏ qua bước initial cho nhanh”. Tài liệu Run Settings cảnh báo việc bỏ initial làm cho tính nhất quán nguồn–đích không được bảo đảm: bản ghi không thay đổi sẽ không tự xuất hiện ở đích. Cùng tài liệu phân biệt lịch delta liên tục và xử lý delta ở thời điểm được lập lịch; vì vậy không nên bắt buộc mọi flow delta phải hiện một trạng thái kết thúc giống nhau. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).

## 3. Cổng điều kiện: xác minh trước khi đề xuất bật delta

### 3.1. Một bộ hồ sơ cho một đường nạp

Tên `SAP S/4HANA` không đủ để quyết định khả năng delta. Cần chốt đầy đủ:

| Thành phần | Thông tin cần ghi | Dấu hiệu chưa đủ bằng chứng |
|---|---|---|
| Nguồn | Sản phẩm, release, connection type và hướng sử dụng | Chỉ biết “đã kết nối được” |
| Container | CDS, SLT, ODP hoặc loại thực tế được tài liệu hỗ trợ | Lấy điều kiện SLT áp cho một CDS view |
| Object | Tên kỹ thuật, extraction capability, khóa, kiểu dữ liệu, cơ chế delta | Chỉ có tên nghiệp vụ “bút toán” |
| Đích | Connection đích, loại space, local table hay local table (file) | Chỉ biết “nạp vào Datasphere” |
| Load type | Chế độ dự kiến và mức hỗ trợ ở cả hai phía | Chỉ nguồn có ký hiệu hỗ trợ delta |
| Thay đổi | Insert, update, delete; soft delete/archiving nếu có | Chỉ thử insert rồi kết luận tất cả đều đúng |
| Phạm vi | Client, company code, kỳ, filter, projection, currency | Baseline và delta dùng hai filter khác nhau |
| Vận hành | Quyền, prerequisites, thời gian giữ thay đổi, cách tiếp tục được hỗ trợ | Dự kiến sửa token thủ công khi có lỗi |
| Bằng chứng | Tài liệu chính thức theo phiên bản, ngày kiểm tra, người xác nhận | Dựa duy nhất vào một bài ví dụ cũ |

Hồ sơ cần có ba trạng thái cho từng điều kiện: `CONFIRMED`, `NOT_SUPPORTED`, `UNVERIFIED`. Không đổi `UNVERIFIED` thành `CONFIRMED` chỉ vì không thấy lỗi trong một lần xem trước.

### 3.2. Những ví dụ giúp tránh suy rộng

- Theo bảng connection hiện hành của SAP, một số nguồn như Amazon S3 chỉ hỗ trợ Initial Only trong replication flows, trong khi khả năng làm đích của cùng công nghệ có thể khác. Không suy tính đối xứng nguồn–đích.
- Khi local table trong standard space là **nguồn**, khả năng delta phụ thuộc Delta Capture; bảng không bật tính năng đó không tự trở thành nguồn delta chỉ vì các dòng có cột ngày sửa.
- Với các đối tượng ABAP, kiểm tra tài liệu theo source object và release thay vì áp dụng một điều kiện chung cho CDS, SLT và ODP.

Hai ví dụ đầu được dùng để đọc đúng bảng khả năng, không phải danh mục hỗ trợ đầy đủ cho mọi phiên bản. Luôn tra lại dòng connection và chú thích của đúng đường nạp trước khi triển khai. [SAP: bảng nguồn, đích và load type](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).

Với ABAP, tài liệu riêng nêu prerequisites theo release và có nhánh ngoại lệ cho object không có primary key, trong đó có ODP với Initial and Delta vào standard space dưới các điều kiện riêng. Nhánh đó yêu cầu cấu hình khóa thủ công đúng tính duy nhất, không null và có ràng buộc về đích. Do vậy, không kết luận mọi ODP không khóa đều không hỗ trợ delta, cũng không tự chọn vài cột rồi coi đã đủ điều kiện. [SAP: SAP S/4HANA and Other ABAP Sources for Replication Flows, mục Replicate Source Objects Without Primary Keys](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md).

Đối với đích Datasphere, phân biệt local table lưu trên HANA với local table (file) trong file space. Tài liệu có quy tắc riêng cho Delta Capture, load type và những object/kiểu dữ liệu không hỗ trợ ở đích file; không lấy cấu hình hợp lệ của standard space áp nguyên xi sang file space. Bài thực hành này chọn **một bảng trạng thái logic trong bộ nhớ**, không tuyên bố đó là một loại bảng SAP cụ thể. [SAP: SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md).

### 3.3. Quyết định cổng điều kiện

```mermaid
flowchart TD
    A["Xác định đúng nguồn và object"] --> B["Tra load type ở cả nguồn lẫn đích"]
    B --> C{"Đủ điều kiện theo phiên bản?"}
    C -- Chưa rõ --> U["Ghi UNVERIFIED và yêu cầu bằng chứng"]
    C -- Không --> N["Không bật delta cho đường nạp này"]
    C -- Có --> D["Chốt khóa và semantics I U D"]
    D --> E["Thiết lập baseline và mốc bàn giao"]
    E --> F["Kiểm thử thay đổi và readback"]
    F --> G{"Đối chiếu đạt?"}
    G -- Không --> H["Giữ checkpoint đã chứng nhận trước đó"]
    G -- Có --> I["Chứng nhận phạm vi đã kiểm tra"]
```

Nếu không hỗ trợ delta, có thể đánh giá một thiết kế snapshot theo lô riêng, hoặc một đường tích hợp được hỗ trợ khác. Đó là quyết định thiết kế mới cần chi phí, phạm vi và kiểm chứng riêng; không tự đổi flow đang chạy để “thử cho được”.

## 4. Hợp đồng thay đổi trước khi đếm bản ghi

### 4.1. Insert, update, delete phải có kỳ vọng cụ thể

| Loại thay đổi nghiệp vụ | Kỳ vọng đối với bảng trạng thái | Điều không được mặc định |
|---|---|---|
| Thêm khóa mới | Khóa xuất hiện đúng một lần với dữ liệu đúng | Mọi dòng nhận được đều là khóa mới |
| Sửa số tiền | Giá trị cũ được thay bằng giá trị hiện hành | Cộng toàn bộ ảnh sau vào tổng cũ |
| Sửa trạng thái, số tiền giữ nguyên | Cột trạng thái đổi dù tổng tiền không đổi | Không đổi tổng tiền nghĩa là không có delta |
| Xóa vật lý | Khóa không còn trong trạng thái hiện hành theo hợp đồng | Chỉ cần giảm bộ đếm đã nạp |
| Đánh dấu xóa nghiệp vụ | Cột cờ/trạng thái thay đổi và consumer diễn giải đúng | Luôn tương đương xóa vật lý khỏi nguồn |
| Chứng từ đảo | Giữ đúng bút toán có dấu và liên hệ nghiệp vụ nếu có | Mọi số âm là thông báo delete |
| Lưu trữ chứng từ | Xử lý theo semantics nguồn đã xác minh | Mọi dấu hiệu archive đều được báo giống delete |

Mỗi thay đổi cần có khóa, giá trị trước, giá trị sau hoặc quy tắc diễn giải sự vắng mặt, mốc xuất hiện tại nguồn và kỳ vọng ở đích. Khi thông điệp xóa chỉ có khóa, kiểm tra xóa không được phụ thuộc vào việc thông điệp phải mang lại đầy đủ số tiền và trạng thái.

Trong riêng trường hợp lọc delta từ ABAP CDS được SAP Learning mô tả, delete trong ODQ chỉ có các trường khóa; lọc trên trường ngoài khóa có thể phá tính nhất quán. Không biến lời nhắc này thành khẳng định mọi connector đều dùng ODQ hay mọi loại delete đều cùng cấu trúc. [SAP Learning: Working with Replication Flows, phần Projection](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2).

### 4.2. Khóa, thứ tự và đơn vị tiền

Khóa bài thực hành là bộ bốn thành phần `(COMPANY, FISCAL_YEAR, DOCUMENT, ITEM)`. Chuỗi `1000|2026|900001|001` chỉ là cách viết ngắn trong fixture; không áp dụng phép ghép này cho dữ liệu bất kỳ có thể chứa ký tự phân cách. Trong thiết kế thật, dùng các cột khóa với kiểu dữ liệu đúng hoặc mã hóa không nhập nhằng.

Các trường `version`, `seq`, `eventId` sau đây là **hợp đồng mô phỏng**, không phải tên cột, token hay bảo đảm do SAP cung cấp:

- `version`: tăng đơn điệu trong **một khóa**, xác định trạng thái mới hơn trong fixture.
- `seq`: thứ tự toàn cục, liên tiếp trong phạm vi **một luồng mô phỏng**, phục vụ bài tập phát hiện khoảng hở.
- `eventId`: định danh bất biến cho một sự kiện; gửi lại cùng ID phải có cùng payload.
- `minor`: số nguyên theo đơn vị 1/100 EUR hoặc USD trong fixture, lưu bằng chuỗi để chuyển sang BigInt chính xác.
- `status`: dữ liệu nghiệp vụ, không dùng thay `op` của sự kiện.

Không lấy timestamp sửa chứng từ thay token của connector. Timestamp có thể trùng nhau, đến muộn, có múi giờ hoặc thay đổi độ chính xác; nó cũng không chứng minh các bản ghi cũ hơn đã tới đủ. Nếu cơ chế thật không cung cấp thứ tự hoặc version giống fixture, không được triển khai thuật toán dưới đây lên đó bằng cách tự bịa trường thay thế.

EUR và USD luôn được đối chiếu riêng. Một tổng ghép hai đồng tiền, dù là tổng có dấu hay tổng trị tuyệt đối, không phải chỉ tiêu tiền hợp lệ. Bài cũng giữ dòng 0 và số âm; không lọc `minor > 0` để làm bảng “sạch”.

## 5. Baseline và checkpoint: biết mình đang chứng minh mốc nào

### 5.1. Mốc nhất quán là điều kiện của phép so sánh

Gọi `S100` là trạng thái nguồn của fixture trước sự kiện 101 và `S108` là trạng thái sau sự kiện 108. Mục tiêu không phải “đích bằng nguồn vào lúc nào đó”, mà là:

`Target(C108) = Source(S108)` trong cùng tập khóa, cùng filter và cùng semantics.

So sánh nguồn đang tiếp tục đổi với đích ở một mốc cũ tạo ra chênh lệch khó diễn giải. Trong một kiểm thử thật, cần cơ chế tạo ảnh chụp hoặc mốc đối chiếu được sản phẩm và nguồn hỗ trợ, hay một cửa sổ thay đổi có kiểm soát trong hệ thống thử nghiệm. Không dừng nghiệp vụ thật chỉ để tiện so sánh.

Một baseline hợp lệ cần có:

1. Phạm vi object, filter, khóa và các cột đối chiếu.
2. Mốc nguồn đại diện, cơ chế gắn với lúc bắt đầu thu thay đổi và cách tránh khoảng hở.
3. Số dòng, tính duy nhất/không null của khóa và trạng thái đầy đủ theo khóa.
4. Tổng tiền theo currency, không dùng một tổng xuyên currency.
5. Kết quả đọc lại đích sau initial đã ổn định ở đúng lớp consumer sẽ đọc.
6. Bằng chứng rằng delta tiếp theo nối đúng baseline đó, không chỉ dựa vào hai lần chạy có thời gian gần nhau.

### 5.2. Hai checkpoint trong bài tập

| Mốc | Ý nghĩa trong mô phỏng | Chưa chứng minh điều gì |
|---|---|---|
| `head` | Mọi `seq` từ 101 đến mốc này đã được nhận và áp dụng theo hợp đồng | Toàn bộ dữ liệu đích bằng oracle |
| `certified` | Đã so readback với oracle độc lập tại đúng mốc `head` | Mọi thay đổi sau mốc này đã được nhận |
| `pending` | Các sequence đã nhận nhưng còn khoảng hở phía trước | Có thể nhảy qua khoảng hở để tuyên bố đầy đủ |
| Version/tombstone theo khóa | Ngăn ảnh cũ ghi đè ảnh mới trong fixture | Có một thứ tự toàn cục giống thế ở SAP thật |

Ban đầu cả `head` và `certified` là 100. Nếu nhận sự kiện 108 đầu tiên, `head` vẫn là 100 vì 101–107 chưa có đủ. Việc đã nhìn thấy số 108 không cho phép xác nhận khoảng 101–108 đã đầy đủ. Sau khi nhận đủ, `head` có thể thành 108; chỉ sau readback đúng `S108` mới chuyển `certified` sang 108.

Ở SAP thật, trạng thái tiến độ và cách tiếp tục do runtime quản lý theo connector. Bài không cung cấp lệnh sửa checkpoint SAP. Khi hồ sơ không chứng minh được một mốc khôi phục, giữ trạng thái chưa xác minh và đánh giá quy trình phục hồi được hỗ trợ, không đặt token thành “giờ hiện tại”.

## 6. Sản phẩm mẫu: bản sao chứng từ có sửa và xóa

### 6.1. Bối cảnh và ba quyết định

Một nhóm phân tích muốn đưa trạng thái chứng từ SAP vào Datasphere để xây báo cáo sau đó trên SAP Analytics Cloud. Bản sao cần phản ánh chứng từ đã sửa, dòng giá trị 0 và chứng từ bị xóa trong phạm vi thử nghiệm. Dữ liệu trong bài không lấy từ một hệ thống SAP nào.

**Quyết định 1, đường nạp:** Nhóm chỉ đề xuất Initial and Delta sau khi hồ sơ nguồn/đích/object xác nhận hỗ trợ. Việc một connection kiểm tra thành công không được dùng thay hồ sơ này. Trong bài cục bộ, điều kiện sản phẩm được ghi `NOT_EXECUTED` chứ không tự gán đã đạt.

**Quyết định 2, semantics:** Đích logic lưu một trạng thái hiện hành trên mỗi khóa. Sự kiện I/U chứa ảnh sau; D chỉ cần khóa. Dòng số âm là chứng từ hợp lệ, không phải xóa. Quy tắc này là hợp đồng fixture, không là mô tả phổ quát của CDS hay ODP.

**Quyết định 3, nghiệm thu:** Không dùng riêng số lượng hoặc tổng tiền. Nhóm đọc lại toàn bộ tập khóa của phạm vi kiểm thử, kiểm tra từng trường, tổng theo currency và checkpoint đã chứng nhận.

**Ngoại lệ:** Một sự kiện bị gửi lại hoặc đến trễ. Fixture dùng ID bất biến, version theo khóa và tombstone để chứng minh kết quả không bị nhân đôi hay hồi sinh dòng đã xóa. Với một connector không có các thuộc tính đó ở lớp người dùng, phải kiểm tra bằng chức năng/runtime và semantics thực tế; không tự bọc mã này quanh flow rồi cho rằng đã có exactly-once.

### 6.2. Baseline S100

Tất cả khóa dưới đây có company `1000`, năm `2026`, item `001`. Các ký hiệu A–H chỉ để thảo luận, không phải cột khóa.

| Nhãn | Khóa đầy đủ | Currency | Minor | Số tiền dễ đọc | Status | Version |
|---|---|---|---:|---:|---|---:|
| A | 1000\|2026\|900001\|001 | EUR | 12000 | 120,00 | OPEN | 1 |
| B | 1000\|2026\|900002\|001 | EUR | 8000 | 80,00 | OPEN | 1 |
| C | 1000\|2026\|900003\|001 | EUR | -2000 | -20,00 | REVERSAL | 1 |
| D | 1000\|2026\|900004\|001 | EUR | 0 | 0,00 | OPEN | 1 |
| E | 1000\|2026\|900005\|001 | USD | 5000 | 50,00 | OPEN | 1 |
| F | 1000\|2026\|900006\|001 | USD | 2500 | 25,00 | OPEN | 1 |

Baseline có 6 khóa. EUR có 4 dòng, tổng 18000 minor = 180,00 EUR, tổng trị tuyệt đối 22000 minor. USD có 2 dòng, tổng 7500 minor = 75,00 USD và tổng trị tuyệt đối 7500 minor. Hai tổng này phải được giữ thành hai chỉ tiêu riêng.

### 6.3. Lô thay đổi 101–108

| Seq | Event ID | Op | Khóa nhãn | Version mới | Payload ảnh sau | Kỳ vọng nghiệp vụ |
|---:|---|---|---|---:|---|---|
| 101 | ev101 | I | G = 1000\|2026\|900007\|001 | 1 | EUR, 3000, OPEN | Thêm dòng 30,00 EUR |
| 102 | ev102 | U | A | 2 | EUR, 12500, OPEN | 120,00 thành 125,00 EUR |
| 103 | ev103 | D | B | 2 | Không có | B không còn ở trạng thái đích |
| 104 | ev104 | U | D | 2 | EUR, 0, CLOSED | Đổi trạng thái dù tiền vẫn bằng 0 |
| 105 | ev105 | U | E | 2 | USD, 4500, OPEN | 50,00 thành 45,00 USD |
| 106 | ev106 | I | H = 1000\|2026\|900008\|001 | 1 | USD, -1000, REVERSAL | Thêm dòng đảo -10,00 USD |
| 107 | ev107 | U | A | 3 | EUR, 11000, OPEN | 125,00 thành 110,00 EUR |
| 108 | ev108 | D | G | 2 | Không có | Xóa dòng mới thêm ở 101 |

Có 2 insert, 4 update và 2 delete trong **hợp đồng sự kiện tổng hợp**. Không lấy con số này để dự đoán chính xác bộ đếm kỹ thuật của một connector SAP, vì một update có thể được biểu diễn khác ở các lớp khác nhau.

### 6.4. Hai oracle nhập độc lập

Oracle là tập trạng thái kỳ vọng được viết sẵn từ yêu cầu, không được tạo bằng cách chạy cùng hàm áp dụng delta rồi so với chính nó.

**S104**, sau các sự kiện 101–104: A=EUR 12500 OPEN v2; C=EUR -2000 REVERSAL v1; D=EUR 0 CLOSED v2; G=EUR 3000 OPEN v1; E và F giữ nguyên. B đã xóa. Có 6 khóa; EUR 4 dòng, tổng 13500 và tuyệt đối 17500; USD 2 dòng, tổng và tuyệt đối 7500.

**S108**, sau toàn bộ lô:

| Nhãn | Khóa đầy đủ | Currency | Minor | Status | Version |
|---|---|---|---:|---|---:|
| A | 1000\|2026\|900001\|001 | EUR | 11000 | OPEN | 3 |
| C | 1000\|2026\|900003\|001 | EUR | -2000 | REVERSAL | 1 |
| D | 1000\|2026\|900004\|001 | EUR | 0 | CLOSED | 2 |
| E | 1000\|2026\|900005\|001 | USD | 4500 | OPEN | 2 |
| F | 1000\|2026\|900006\|001 | USD | 2500 | OPEN | 1 |
| H | 1000\|2026\|900008\|001 | USD | -1000 | REVERSAL | 1 |

| Mốc | Currency | Số dòng | Tổng minor | Tổng trị tuyệt đối minor | Chênh tổng so với S100 |
|---|---|---:|---:|---:|---:|
| S100 | EUR | 4 | 18000 | 22000 | 0 |
| S100 | USD | 2 | 7500 | 7500 | 0 |
| S104 | EUR | 4 | 13500 | 17500 | -4500 EUR minor |
| S104 | USD | 2 | 7500 | 7500 | 0 USD minor |
| S108 | EUR | 3 | 9000 | 13000 | -9000 EUR minor |
| S108 | USD | 3 | 6000 | 8000 | -1500 USD minor |

Tổng số dòng S100 và S108 đều là 6 nhưng tập khóa và nội dung không giống nhau. B, G phải vắng mặt; C, F không thay đổi nhưng vẫn phải còn. Đây là bằng chứng trực quan rằng chỉ đối chiếu count không đủ.

Có thể kiểm tra phép tính EUR: A giảm tổng cộng 1000, B bị xóa làm giảm 8000, G thêm rồi xóa tạo tác động ròng 0, C và D không đổi tiền. Tổng giảm 9000 minor. USD giảm 500 ở E và thêm -1000 ở H, tổng giảm 1500 minor. Không cộng hai mức giảm thành một số tiền chung.

### 6.5. Sản phẩm giao nhận và cổng nghiệm thu

Chuỗi đầu-cuối của ca tổng hợp là: chốt hợp đồng và S100 → áp 101–104 → đối chiếu oracle S104 rồi chứng nhận 104 → áp 105–108 → đối chiếu S108 rồi chứng nhận 108 → chạy độc lập zero-change, replay, out-of-order và các ca âm. Đầu vào đầy đủ ở mục 6.2–6.4; chương trình hoàn chỉnh tại mục 7 là sản phẩm kiểm chứng có thể chạy lại, còn ma trận mục 8 ghi điều kiện đạt của từng ca. Không ghép trạng thái hoặc tổng của hai ca độc lập thành một kết quả mới.

| Given — Tiền điều kiện | When — Kiểm tra | Then — Kết luận bắt buộc |
|---|---|---|
| S100 đầy đủ; nhận 101–104 | Readback bằng S104 theo tất cả khóa/cột | Chứng nhận 104; EUR 13500, USD 7500 minor; D CLOSED dù tiền vẫn 0 |
| Đã chứng nhận 104; nhận 105–108 | Readback bằng S108 và tổng từng currency đúng | Chứng nhận 108; B/G vắng, C/F còn, A v3; EUR 9000, USD 6000 minor |
| S100 đầy đủ nhưng chỉ nhận 108,107,101 | Kiểm tiến độ liên tục và readback | Giữ certified 100, head 101; chưa gọi dữ liệu đầy đủ dù đã nhìn thấy 108 |
| Đang S108 được chứng nhận; nhận ID cũ với ảnh khác | Kiểm ID trước khi áp dụng lô | Reject xung đột; dữ liệu và mốc đầu vào giữ nguyên, không ký đạt payload lỗi |

Các giá trị trong bảng là điều kiện của fixture, không phải quan sát tenant. **Nhánh ngoại lệ nghiệp vụ:** Nếu hồ sơ object chưa xác minh delete hoặc Delta Only không chứng minh được bàn giao baseline, ghi UNVERIFIED/HOLD ở hồ sơ đường nạp dù oracle cục bộ đạt. Không dùng chương trình này để tự tuyên bố capability SAP.

Mẫu kết luận có thể kiểm chứng:

```text
Phạm vi: fixture chứng từ tổng hợp, trạng thái hiện hành theo khóa.
Oracle đã đối chiếu: S100, S104, S108.
Kiểm tra cục bộ: baseline, I/U/D, zero-change, replay, out-of-order, ca âm.
Kết quả kỳ vọng cuối: EUR 3 dòng / 9000 minor; USD 3 dòng / 6000 minor.
Checkpoint mô phỏng: applied 108, certified 108 sau readback.
SAP capability/configuration/runtime/performance: NOT_EXECUTED.
Không kết luận flow hoặc tenant SAP thật đã đạt.
```


## 7. Oracle cục bộ có thể chạy lại

### 7.1. Các giả định giới hạn của chương trình

Mã dưới đây chạy bằng Node.js có BigInt; không cần package, kết nối mạng hay tài khoản. Sao chép **toàn bộ một code block** vào môi trường JavaScript cục bộ để chạy. Mã không triển khai connector hay giải quyết giao dịch phân tán. Nó chứng minh các bất biến của fixture và cung cấp những phép kiểm mà hồ sơ nghiệm thu SAP cần diễn đạt bằng bằng chứng tương ứng.

Quy tắc của mô hình:

- I và U đều mang một ảnh sau đầy đủ và được áp vào bản sao hiện hành; `op` vẫn được ghi để phân tích ý định sự kiện.
- D có khóa và version, không bắt buộc ảnh số tiền; mô hình giữ version xóa như tombstone.
- Version mới hơn thắng; cùng version với nội dung mâu thuẫn phải lỗi. Version thấp hơn không được làm trạng thái lùi lại.
- Replay cùng ID, sequence và payload không đổi trạng thái. Cùng ID nhưng payload khác, hoặc cùng sequence nhưng sự kiện khác, phải lỗi.
- Mỗi lô được kiểm trên bản sao trong bộ nhớ; nếu lỗi, trạng thái đầu vào không bị sửa. Đây chỉ là tính nguyên tử của hàm cục bộ, không là một bảo đảm transaction SAP.
- Readback kiểm tra null/duplicate key trước, sau đó kiểm cả khóa thiếu lẫn khóa thừa và các cột. Không lọc observed theo danh sách expected.

```javascript
'use strict';
const assert = require('node:assert/strict');
const key = n => `1000|2026|90000${n}|001`;
const row = (n, currency, minor, status, version) =>
  ({key: key(n), currency, minor: String(minor), status, version});
const base = [
  row(1,'EUR',12000,'OPEN',1), row(2,'EUR',8000,'OPEN',1),
  row(3,'EUR',-2000,'REVERSAL',1), row(4,'EUR',0,'OPEN',1),
  row(5,'USD',5000,'OPEN',1), row(6,'USD',2500,'OPEN',1)
];
const evt = (seq, op, n, version, currency, minor, status) => ({
  eventId: `ev${seq}`, seq, op, key: key(n), version,
  after: op === 'D' ? null : {currency, minor: String(minor), status}
});
const events = [
  evt(101,'I',7,1,'EUR',3000,'OPEN'),
  evt(102,'U',1,2,'EUR',12500,'OPEN'),
  evt(103,'D',2,2),
  evt(104,'U',4,2,'EUR',0,'CLOSED'),
  evt(105,'U',5,2,'USD',4500,'OPEN'),
  evt(106,'I',8,1,'USD',-1000,'REVERSAL'),
  evt(107,'U',1,3,'EUR',11000,'OPEN'),
  evt(108,'D',7,2)
];
// Oracle nhập riêng từ yêu cầu; không gọi ingest để sinh expected.
const expected104 = [
  row(1,'EUR',12500,'OPEN',2), row(3,'EUR',-2000,'REVERSAL',1),
  row(4,'EUR',0,'CLOSED',2), row(5,'USD',5000,'OPEN',1),
  row(6,'USD',2500,'OPEN',1), row(7,'EUR',3000,'OPEN',1)
];
const expected108 = [
  row(1,'EUR',11000,'OPEN',3), row(3,'EUR',-2000,'REVERSAL',1),
  row(4,'EUR',0,'CLOSED',2), row(5,'USD',4500,'OPEN',2),
  row(6,'USD',2500,'OPEN',1), row(8,'USD',-1000,'REVERSAL',1)
];
function validKey(k) {
  assert.equal(typeof k, 'string', 'key phải là chuỗi');
  assert.match(k, /^1000\|2026\|[0-9]{6}\|[0-9]{3}$/, 'key sai fixture');
}
function validRow(r) {
  validKey(r.key);
  assert.ok(['EUR','USD'].includes(r.currency), 'currency ngoài fixture');
  assert.match(r.minor, /^-?(0|[1-9][0-9]*)$/, 'minor phải là chuỗi nguyên');
  assert.ok(['OPEN','CLOSED','REVERSAL'].includes(r.status), 'status sai');
  assert.ok(Number.isSafeInteger(r.version) && r.version > 0, 'version sai');
}
function indexed(rows) {
  const m = new Map();
  for (const r of rows) {
    validRow(r);
    assert.ok(!m.has(r.key), `duplicate key ${r.key}`);
    m.set(r.key, {...r});
  }
  return m;
}
function canonical(r) {
  return JSON.stringify([r.key,r.currency,r.minor,r.status,r.version]);
}
function readback(observed, expected) {
  const a = indexed(observed), b = indexed(expected);
  const missing = [...b.keys()].filter(k => !a.has(k));
  const unexpected = [...a.keys()].filter(k => !b.has(k));
  const changed = [...b.keys()].filter(k => a.has(k) &&
    canonical(a.get(k)) !== canonical(b.get(k)));
  assert.deepEqual({missing,unexpected,changed},
    {missing:[],unexpected:[],changed:[]}, 'READBACK_MISMATCH');
}
function init(rows) {
  const m = indexed(rows);
  return {
    rows:m, versions:new Map(rows.map(r => [r.key,r.version])),
    images:new Map(rows.map(r => [r.key,canonical(r)])),
    seen:new Map(), sequences:new Map(), pending:new Set(),
    head:100, certified:100
  };
}
function copy(s) {
  return {...s, rows:new Map(s.rows), versions:new Map(s.versions),
    images:new Map(s.images), seen:new Map(s.seen),
    sequences:new Map(s.sequences), pending:new Set(s.pending)};
}
function signature(e) {
  return JSON.stringify([e.eventId,e.seq,e.op,e.key,e.version,
    e.after === null ? null :
      [e.after.currency,e.after.minor,e.after.status]]);
}
function ingest(input, batch) {
  const s = copy(input);
  for (const e of batch) {
    validKey(e.key);
    assert.ok(typeof e.eventId === 'string' && e.eventId.length > 0);
    assert.ok(Number.isSafeInteger(e.seq) && e.seq > 100, 'seq sai');
    assert.ok(Number.isSafeInteger(e.version) && e.version > 0);
    assert.ok(['I','U','D'].includes(e.op));
    if (e.op === 'D') assert.equal(e.after,null, 'delete chỉ mang khóa');
    else validRow({key:e.key, ...e.after, version:e.version});
    const sig = signature(e);
    if (s.seen.has(e.eventId)) {
      assert.equal(s.seen.get(e.eventId),sig,'EVENT_ID_CONFLICT');
      continue;
    }
    assert.ok(!s.sequences.has(e.seq), 'SEQUENCE_CONFLICT');
    const oldVersion = s.versions.get(e.key) ?? 0;
    const nextRow = e.op === 'D' ? null :
      {key:e.key, ...e.after, version:e.version};
    const image = nextRow === null ? 'DELETED' : canonical(nextRow);
    if (e.version > oldVersion) {
      if (nextRow === null) s.rows.delete(e.key);
      else s.rows.set(e.key,nextRow);
      s.versions.set(e.key,e.version);
      s.images.set(e.key,image);
    } else if (e.version === oldVersion) {
      assert.equal(s.images.get(e.key),image,'VERSION_CONFLICT');
    }
    // Cả sự kiện cũ hợp lệ cũng đã được nhận; không hạ version hiện hành.
    s.seen.set(e.eventId,sig);
    s.sequences.set(e.seq,e.eventId);
    s.pending.add(e.seq);
    while (s.pending.has(s.head + 1)) {
      s.pending.delete(s.head + 1);
      s.head += 1;
    }
  }
  return s;
}
function certify(s, expected, cut) {
  assert.equal(s.head,cut, 'Chưa đủ sequence tại mốc chứng nhận');
  assert.equal(s.pending.size,0, 'Còn dữ liệu ngoài mốc chưa đối chiếu');
  readback([...s.rows.values()],expected);
  return {...copy(s), certified:cut};
}
function totals(rows) {
  indexed(rows); // Không cho tổng hợp che duplicate/null key.
  const m = new Map();
  for (const r of rows) {
    const n = BigInt(r.minor);
    const t = m.get(r.currency) ?? {count:0,sum:0n,absolute:0n};
    t.count += 1; t.sum += n; t.absolute += n < 0n ? -n : n;
    m.set(r.currency,t);
  }
  return Object.fromEntries([...m.entries()].sort().map(([c,t]) =>
    [c,{count:t.count,sum:String(t.sum),absolute:String(t.absolute)}]));
}
let s = init(base);
readback([...s.rows.values()],base);
assert.deepEqual(totals(base), {
  EUR:{count:4,sum:'18000',absolute:'22000'},
  USD:{count:2,sum:'7500',absolute:'7500'}
});
// Z0: không thay đổi trước lô; không được xóa baseline.
s = ingest(s,[]);
assert.equal(s.head,100); assert.equal(s.certified,100);
readback([...s.rows.values()],base);
// C1: mốc trung gian, rồi đọc lại trước khi chứng nhận.
s = ingest(s,events.slice(0,4));
assert.equal(s.head,104); assert.equal(s.certified,100);
s = certify(s,expected104,104);
assert.deepEqual(totals([...s.rows.values()]), {
  EUR:{count:4,sum:'13500',absolute:'17500'},
  USD:{count:2,sum:'7500',absolute:'7500'}
});
// C2: mốc cuối; ảnh cũ A=12500 phải bị thay bằng A=11000.
s = ingest(s,events.slice(4));
assert.equal(s.certified,104);
s = certify(s,expected108,108);
const finalTotals = {
  EUR:{count:3,sum:'9000',absolute:'13000'},
  USD:{count:3,sum:'6000',absolute:'8000'}
};
assert.deepEqual(totals([...s.rows.values()]),finalTotals);
assert.ok(!s.rows.has(key(2)) && !s.rows.has(key(7)));
assert.equal(s.rows.get(key(4)).status,'CLOSED');
// Z1 và R: không có thay đổi mới, rồi replay nguyên lô.
s = ingest(s,[]);
s = ingest(s,events);
s = certify(s,expected108,108);
assert.equal(s.seen.size,8);
assert.deepEqual(totals([...s.rows.values()]),finalTotals);
// O: delete G tới trước insert G, update A v3 tới trước v2.
let shuffled = init(base);
const order = [108,107,101,103,104,105,102,106];
const heads = [];
for (const seq of order) {
  shuffled = ingest(shuffled,[events.find(e => e.seq === seq)]);
  heads.push(shuffled.head);
  assert.equal(shuffled.certified,100);
}
assert.deepEqual(heads,[100,100,101,101,101,101,105,108]);
shuffled = certify(shuffled,expected108,108);
assert.equal(shuffled.versions.get(key(7)),2); // tombstone còn lại
// B: thiếu baseline, các khóa không đổi C và F sẽ không tự xuất hiện.
const withoutBaseline = ingest(init([]),events);
assert.throws(() => readback([...withoutBaseline.rows.values()],expected108),
  /READBACK_MISMATCH/);
assert.ok(!withoutBaseline.rows.has(key(3)) &&
          !withoutBaseline.rows.has(key(6)));
assert.equal(withoutBaseline.certified,100);
// N: chứng minh các dữ liệu lỗi thực sự bị chặn.
const conflict = {...events[0], after:{...events[0].after,minor:'9999'}};
assert.throws(() => ingest(s,[conflict]),/EVENT_ID_CONFLICT/);
assert.throws(() => ingest(s,[{...events[0],eventId:'different-id'}]),
  /SEQUENCE_CONFLICT/);
assert.throws(() => ingest(s,[evt(109,'U',1,3,'EUR',9999,'OPEN')]),
  /VERSION_CONFLICT/);
assert.throws(() => readback([...expected108,expected108[0]],expected108),
  /duplicate key/);
assert.throws(() => readback([{...expected108[0],key:null}],expected108));
const extra = row(9,'EUR',0,'OPEN',1);
assert.throws(() => readback([...expected108,extra],expected108),
  /READBACK_MISMATCH/);
// Lô lỗi phải không làm hỏng trạng thái đầu vào hoặc tiến checkpoint.
const before = JSON.stringify([...s.rows.values()]);
assert.throws(() => ingest(s,[evt(109,'I',9,1,'EUR',0,'OPEN'),
  {...evt(110,'I',9,2,'EUR',0,'OPEN'),key:null}]));
assert.equal(JSON.stringify([...s.rows.values()]),before);
assert.equal(s.head,108); assert.equal(s.certified,108);
console.log('PASS: baseline, changes, zero, replay, out-of-order, negatives');
console.log(JSON.stringify(totals([...s.rows.values()])));
console.log(`checkpoint applied=${s.head}; certified=${s.certified}`);
console.log('SAP_RUNTIME=NOT_EXECUTED');
```

### 7.2. Kết quả mong đợi và cách đọc lỗi

```text
PASS: baseline, changes, zero, replay, out-of-order, negatives
{"EUR":{"count":3,"sum":"9000","absolute":"13000"},"USD":{"count":3,"sum":"6000","absolute":"8000"}}
checkpoint applied=108; certified=108
SAP_RUNTIME=NOT_EXECUTED
```

`assert.throws` ở các ca âm là một phần của kết quả đạt: chương trình phải từ chối dữ liệu không hợp lệ. Không xóa các phép kiểm đó để làm chương trình “không báo lỗi”. Nếu thay fixture, phải tính lại oracle độc lập, không đổi expected bằng kết quả observed cho đến khi chúng khớp.

Một lô nhận xong nhưng readback sai không được chứng nhận. Trạng thái đã áp dụng và trạng thái đã chứng nhận có thể khác nhau trong mô hình; mã dùng bản sao hàm để minh họa ranh giới đó. Trong triển khai thật, cần quy trình cô lập dữ liệu và phục hồi do sản phẩm hỗ trợ, không được giả định có thể hoàn tác một thay đổi SAP bằng cách nạp lại một Map.

## 8. Ma trận kiểm thử và bằng chứng phải giữ

| Ca | Tiền điều kiện và đầu vào | Oracle | Điều kiện đạt |
|---|---|---|---|
| B0 | Baseline đầy đủ tại S100 | 6 khóa, tổng từng currency ở bảng baseline | Khóa và toàn bộ cột khớp |
| Z0 | Baseline + lô rỗng | Vẫn S100 | Không truncate, không mất dòng 0 |
| C1 | S100 + seq 101–104 | S104 | B vắng, G có, D CLOSED, certified chỉ tăng sau đọc lại |
| C2 | S104 + seq 105–108 | S108 | A v3, E giảm, H âm có mặt, G vắng |
| Z1 | S108 + lô rỗng | Vẫn S108 | Không hiểu “0 thay đổi” thành “0 dòng đích” |
| R | S108 + gửi lại 101–108 | Vẫn S108, 8 event ID đã thấy | Không thêm dòng, không cộng lại tiền |
| O | S100 + 108,107,101,103,104,105,102,106 | S108 sau khi đủ sự kiện | A không lùi v2; G không hồi sinh; không nhảy checkpoint qua khoảng hở |
| B1 | Đích rỗng + 101–108 | Không bằng S108 | Phải phát hiện thiếu C và F |
| N1 | ID cũ với payload khác | Reject | Không thay checkpoint/dữ liệu đầu vào |
| N2 | Sequence cũ với ID khác | Reject | Không giả định hai sự kiện đó tương đương |
| N3 | Cùng khóa/version nhưng ảnh khác | Reject | Nêu xung đột thay vì chọn ngẫu nhiên |
| N4 | Readback có null hoặc duplicate key | Reject trước tổng hợp | Không làm mất lỗi bằng Map ghi đè |
| N5 | Readback có thêm một khóa giá trị 0 | Không bằng S108 | Phát hiện unexpected dù tổng tiền không đổi |
| N6 | Một lô có sự kiện hợp lệ rồi sự kiện lỗi | Bản đầu vào còn nguyên | Không chứng nhận một nửa lô |

**Không đổi dữ liệu nguồn cũng là một ca thử.** Một lần quét không có delta phải có bằng chứng nó đã kiểm tra đúng object/phạm vi và runtime không lỗi; ở bài cục bộ, `[]` chỉ biểu diễn một lô rỗng đã biết. Một hàng đợi bị ngắt kết nối có thể cũng không đưa dữ liệu về, nhưng không được kết luận đó là zero-change.

**Replay khác một thay đổi mới có cùng số tiền.** Hai sự kiện tạo hai khóa hợp lệ khác nhau, mỗi khóa 30,00 EUR, đều phải được giữ. Chỉ vì amount và thời gian gần nhau không cho phép loại một dòng. Fixture deduplicate theo ID sự kiện bất biến, không theo nội dung nghiệp vụ giống nhau.

**Out-of-order không phải lời hứa hệ thống sẽ phát đảo thứ tự.** Đây là phép thử độ bền của hợp đồng mô phỏng. Khi nghiệm thu SAP, nếu connector bảo đảm thứ tự ở phạm vi nhất định, ghi đúng phạm vi đó; nếu không, xác minh cơ chế xử lý được hỗ trợ. Không tạo shuffle trong hàng đợi SAP thật để tái hiện bài tập.

## 9. Kế hoạch áp dụng cho kiểm thử SAP có kiểm soát

### 9.1. Trước khi chạy trong môi trường được cấp quyền

Các bước sau là checklist thiết kế, không phải yêu cầu chạy trong bài này:

1. Điền đầy đủ hồ sơ khả năng ở mục 3; dẫn tài liệu SAP cho đúng nguồn, object, target và phiên bản.
2. Chốt một phạm vi dữ liệu thử nghiệm không chứa thông tin thật nhạy cảm. Chỉ đọc metadata và dữ liệu cần thiết trong phạm vi được phép.
3. Xác nhận semantics I/U/D, khóa và hành vi với dòng không thay đổi, giá trị 0, đảo nghiệp vụ, xóa và filter.
4. Chọn load type đã được chứng minh hỗ trợ; ghi lý do chọn và điều kiện còn chưa rõ. Không chọn Delta Only để né initial nếu mục tiêu là bản sao đầy đủ.
5. Xác định baseline, cơ chế bàn giao sang delta và ảnh nguồn để đối chiếu ở các mốc. Không khẳng định tính snapshot/transaction mà nguồn không hỗ trợ.
6. Chuẩn bị tập thay đổi có kiểm soát và oracle độc lập, cùng cách đọc lại dữ liệu ở đích mà consumer thực sự dùng.
7. Chốt cách dừng thử và phục hồi được hỗ trợ, chủ sở hữu hệ thống và bằng chứng nào sẽ cho phép nghiệm thu.

Tính năng Delta Capture ở một local table theo tài liệu SAP theo dõi thay đổi bằng các cột nội bộ như Change Date/Change Type và có prerequisites riêng. Nó không có nghĩa là mọi bảng nguồn từ bên ngoài đã đủ điều kiện CDC, cũng không thay thế việc chứng minh đường nạp. [SAP: Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md).

### 9.2. Trong khi kiểm tra

Giữ tách biệt ba lớp bằng chứng:

| Lớp | Câu hỏi | Ví dụ bằng chứng cần có |
|---|---|---|
| Điều kiện sản phẩm | Có hỗ trợ hay không? | Tài liệu SAP, release/object settings và metadata có quyền xem |
| Runtime | Đã nhận/xử lý đến đâu, có lỗi không? | Chi tiết object/run ở monitor, chế độ lịch, các trạng thái liên quan |
| Dữ liệu | Consumer đọc được trạng thái đúng chưa? | Readback khóa/cột, tập thiếu/thừa, tổng theo đơn vị và mốc đối chiếu |

Đừng thay bằng chứng lớp dữ liệu bằng màn hình xanh của runtime. Riêng replication flow trong **file space**, cần phân biệt inbound buffer với local table (file) mà consumer truy vấn. Tài liệu Creating a Replication Flow nêu rằng ở flow mới dùng **Initial and Delta** với đích SAP Datasphere, Merge Data Automatically mặc định tắt; khi tắt, dữ liệu mới còn trong inbound buffer cho tới tác vụ merge thủ công hoặc theo lịch riêng. Vì vậy, “delta đã nhận” chưa đủ chứng minh “báo cáo đã đọc được”; phải kiểm bằng chứng merge và readback của đúng bảng/mốc. Đây không phải mô tả buffer của mọi đích HANA, cũng không phải yêu cầu bật auto-merge trong bài này. [SAP: Creating a Replication Flow, Merge Data Automatically](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md?plain=1#L1623-L1635).

Đối với phép so sánh dữ liệu, đọc toàn bộ phạm vi thử ở cả hai phía tại mốc đã thống nhất. Nếu dữ liệu lớn, có thể chia phân vùng, nhưng phải chứng minh các phân vùng phủ đủ và không giao nhau; không chỉ kiểm những khóa đã xuất hiện trong bảng expected. Giữ sự khác nhau giữa `NULL`, chuỗi rỗng và giá trị 0 theo hợp đồng dữ liệu, không tự chuẩn hóa để xóa chênh lệch.

### 9.3. Khi có gián đoạn hoặc nghi mất khoảng thay đổi

Pause, resume, stop và restart không phải các tên gọi tương đương. Tài liệu SAP giải thích pause giữ việc theo dõi thay đổi tại nguồn và resume sao chép phần tích lũy; pause lâu có thể làm logging tăng. Với chế độ lịch, cách dừng có/không clean up ảnh hưởng runtime state. Cần đọc đúng nhánh vận hành trước một hành động; bài này không thực hiện những hành động đó. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md).

Khi không chứng minh được tính liên tục:

- Ghi rõ khoảng thời gian hoặc phạm vi chưa xác minh và ảnh hưởng tới dữ liệu được tiêu thụ.
- Không chứng nhận một mốc mới chỉ vì flow chạy trở lại.
- Không xóa đích, reset token hay tạo lại subscription để “làm sạch lỗi” mà chưa có kế hoạch tác động và cách khôi phục.
- Đối chiếu theo khóa tại một mốc nhất quán; nếu cần tái lập baseline, thiết kế lại bước đó theo cách sản phẩm hỗ trợ và thử riêng.
- Nếu không có SAP trong bài thực hành, kết quả hợp lệ là `NOT_EXECUTED` cho runtime, không là `PASS` giả định.

## Lỗi thường gặp và cách sửa

| Lỗi | Nguyên nhân thường gặp | Hậu quả | Cách sửa tiêu chí kiểm chứng |
|---|---|---|---|
| Bật delta vì connection test thành công | Nhầm quyền kết nối với capability từng object | Chọn load type không được hỗ trợ | Hồ sơ nguồn/container/object/đích đầy đủ trước khi chọn |
| Áp điều kiện CDS sang ODP hoặc SLT | Cùng là ABAP nên tưởng cơ chế giống nhau | Bỏ sót ngoại lệ hoặc prerequisites | Dẫn đúng tài liệu object và release, không dùng quy tắc phổ quát |
| Dùng Delta Only cho một đích rỗng nhưng muốn đủ hiện trạng | Tưởng các dòng không đổi sẽ được gửi dần | C và F trong fixture vắng mãi | Chứng minh baseline và cơ chế bàn giao, hoặc thay mục tiêu đã được chấp nhận |
| Cộng ảnh sau update vào tổng cũ | Nhầm trạng thái với số gia | A sai số tiền và tổng báo cáo bị thổi phồng | Ghi rõ after-image/delta amount; kiểm từng khóa |
| Chỉ thử insert | Dễ tạo dữ liệu mới hơn thử xóa | Dòng cũ tồn tại sau delete | Có update tiền, update trạng thái, delete và dòng 0 |
| Gộp tổng EUR và USD | Chỉ quan tâm một con số “đối soát tổng” | Chỉ tiêu không có đơn vị đúng | Group theo currency; quy đổi nếu có phải là bài toán riêng có tỷ giá/mốc |
| Dùng max timestamp hoặc max seq như checkpoint đầy đủ | Nhầm nhìn thấy mốc lớn với hết khoảng hở | Công bố đầy đủ khi còn thiếu sự kiện | Mốc liên tục có bằng chứng; certified sau readback |
| Replay làm nhân đôi dữ liệu | Dedup theo amount hoặc không xác định ID | Dòng trùng hoặc bỏ nhầm hai giao dịch hợp lệ | Dựa semantics được hỗ trợ; fixture dùng eventId bất biến |
| Delete tới trước insert cũ làm dòng hồi sinh | Không giữ thông tin mới hơn của khóa đã xóa | G quay lại dù đã bị xóa | Kiểm hợp đồng thứ tự và trạng thái xóa; fixture giữ tombstone |
| Count/tổng khớp nên bỏ readback | Bỏ qua thay đổi ở cột không tiền | D vẫn OPEN dù yêu cầu CLOSED | So cột, khóa thiếu/thừa, null/duplicate trước tổng hợp |
| So nguồn mới với đích cũ | Không chốt mốc nhất quán | Chênh lệch không biết do trễ hay sai | Gắn mọi readback với phạm vi và mốc tương ứng |
| Reset/clean up để xóa lỗi | Muốn đưa monitor về trạng thái đẹp | Mất liên tục hoặc gây nạp lại ngoài dự kiến | Giữ bằng chứng, tra nhánh runtime và kế hoạch phục hồi trước |

Một lỗi tinh vi khác là để validator dùng Map ngay từ đầu mà không kiểm duplicate key: dòng sau ghi đè dòng trước, làm observed trông như đã duy nhất. Hàm `indexed` trong bài bắt lỗi trước thao tác đó. Tương tự, khóa thừa giá trị 0 không làm tổng tiền thay đổi nhưng vẫn phải khiến readback thất bại.

## Bài thực hành

Các bài độc lập, tăng dần từ lập hồ sơ đến thiết kế nghiệm thu; chỉ tính trên dữ liệu tổng hợp hoặc soạn bằng chứng trên giấy, không kết nối hay cấu hình SAP thật.

### Bài 1. Có thể chọn delta chưa?

**Đầu vào:** Một nhóm chỉ đưa ra ba dữ kiện: connection SAP S/4HANA kiểm tra thành công, object tên nghiệp vụ là “chứng từ kế toán”, và cần báo cáo thường xuyên. Họ đề xuất bật Initial and Delta ngay.

**Đầu ra cần nộp:** Bảng ít nhất sáu thông tin còn thiếu, loại bằng chứng cần có để đóng từng điều kiện và trạng thái hồ sơ hiện tại. Kết luận rõ đã đủ cơ sở đề xuất bật chưa; phân biệt thiếu bằng chứng với không được hỗ trợ.

<details>
<summary>Tự đối chiếu bài 1</summary>

Chưa đủ cơ sở để chọn. Cần ít nhất source release/connection type, container thực, tên object kỹ thuật và capability extraction, khóa/semantics delta, loại space và target object, load type ở cả hai phía, filter/phạm vi, prerequisites/quyền và bằng chứng nguồn chính thức. Bằng chứng tối thiểu tương ứng gồm: metadata/version được phép xem cho source release và loại connection; thông tin container/object kỹ thuật cho đúng đối tượng; tài liệu SAP cùng capability/khóa để diễn giải delta; metadata loại space/target; bảng hỗ trợ load type ở cả hai phía; hợp đồng filter và phạm vi được chủ dữ liệu xác nhận. Prerequisites/quyền cần xác nhận từ người phụ trách, không tự nâng quyền để thử. Ghi `UNVERIFIED` cho điều kiện chưa có bằng chứng. Không gọi `NOT_SUPPORTED` nếu thực tế chỉ chưa được kiểm tra; cũng không ghi `CONFIRMED` từ connection test.

</details>

### Bài 2. Tính mốc S104 và S108

**Đầu vào:** Dùng nguyên S100 ở mục 6.2 và tám sự kiện ở mục 6.3; ảnh sau thay thế trạng thái cũ, delete bỏ khóa, EUR/USD tách riêng.

**Đầu ra cần nộp:** Bảng số dòng, tổng minor và tổng trị tuyệt đối theo currency ở S104/S108, cùng danh sách khóa cuối. Giải thích bằng thay đổi cụ thể vì sao S108 vẫn có 6 dòng nhưng không thể xem là “không thay đổi”; tính tay trước khi chạy oracle.

<details>
<summary>Tự đối chiếu bài 2</summary>

S104: EUR 4 dòng, 13500 minor, tuyệt đối 17500; USD 2 dòng, 7500 minor, tuyệt đối 7500. S108: EUR 3 dòng, 9000 minor, tuyệt đối 13000; USD 3 dòng, 6000 minor, tuyệt đối 8000. Không cộng các tổng khác currency. Tập khóa cuối S108 là A, C, D, E, F, H; B và G vắng. B bị xóa, H được thêm, G thêm rồi xóa; A/E đổi tiền và D đổi trạng thái. Count tổng 6 không mô tả được tập khóa hay dữ liệu của từng dòng.

</details>

### Bài 3. Zero-change và dòng bằng 0

**Đầu vào:** Bắt đầu độc lập từ S108 đã chứng nhận, không có sự kiện mới. Một người kiểm thử chỉ xác nhận “received rows = 0” và bỏ D vì số tiền bằng 0.

**Đầu ra cần nộp:** Chỉ ra hai nhầm lẫn, viết oracle tập đích sau lô rỗng và thiết kế một observed sai không làm đổi tổng tiền nhưng phải bị từ chối. Nêu phép kiểm bắt lỗi cùng bằng chứng còn thiếu nếu đây là lần đọc delta thật.

<details>
<summary>Tự đối chiếu bài 3</summary>

Received 0 là số thay đổi, không phải số dòng phải tồn tại ở đích. Đích vẫn đúng S108 với 6 khóa; D=0 EUR, CLOSED v2 phải còn. Cần chứng minh lần đọc delta không lỗi và đúng phạm vi trong bài thật. Ca âm: thêm một khóa mới số tiền 0 vào observed; tổng tiền giữ nguyên nhưng `unexpected` phải khác rỗng. Hoặc đổi D thành OPEN; cả count và tổng vẫn khớp nhưng dữ liệu sai.

</details>

### Bài 4. Replay và không đúng thứ tự

**Đầu vào:** Bắt đầu độc lập từ S100 với head=certified=100. Nhận theo thứ tự 108,107,101,103,104,105,102,106. Sau khi đối chiếu đủ S108, thử riêng gửi lại ev102 nhưng đổi minor thành 9999.

**Đầu ra cần nộp:** Dãy head sau từng lần nhận, certified trước readback, trạng thái cuối A/G và quyết định với ID xung đột. Giải thích vì sao nhìn thấy 108 không cho phép đặt ngay checkpoint đầy đủ bằng 108, cùng bất biến phải giữ khi reject lô lỗi.

<details>
<summary>Tự đối chiếu bài 4</summary>

Chưa được. `head` sau cả chuỗi lần lượt là 100, 100, 101, 101, 101, 101, 105, 108; `certified` vẫn 100 trước readback. Version G=2 của delete giữ dưới dạng tombstone nên insert G v1 đến trễ không hồi sinh G. A v3 không bị A v2 ghi đè. Khi nhận đủ và readback đúng S108 mới chứng nhận 108. ev102 cùng ID nhưng payload khác là xung đột, không phải replay hợp lệ; phải reject và không làm thay đổi trạng thái đầu vào.

</details>

### Bài 5. Thiết kế hồ sơ khi thiếu baseline

**Đầu vào:** Trong một ca riêng, khởi tạo trạng thái rỗng nhưng head=certified=100 theo hàm init của fixture, rồi áp đủ 101–108. Nhóm nhận kết quả muốn công bố bản sao đầy đủ và dùng chính thuật toán version này như bảo đảm khôi phục cho mọi connector SAP.

**Đầu ra cần nộp:** Danh sách khóa cuối, tổng theo currency, khóa thiếu so với S108; một biên bản HOLD ngắn nêu phạm vi chưa chứng minh, ba lớp bằng chứng để xem xét lại và một tiêu chí Given–When–Then cho nghiệm thu lại. Giải thích vì sao thuật toán không thể tạo các dòng chưa được cung cấp hay bảo đảm khôi phục phổ quát cho SAP.

<details>
<summary>Tự đối chiếu bài 5</summary>

Có A, D, E, H trong trạng thái cuối của fixture; B và G bị xóa, C và F chưa từng được gửi vì không thay đổi. Thiếu C=-2000 EUR và F=2500 USD. EUR chỉ còn 2 dòng, tổng 11000 minor; USD 2 dòng, tổng 3500 minor, không bằng S108. Biên bản ghi HOLD cho yêu cầu bản sao đầy đủ: chưa có baseline và readback không bằng S108; `certified` vẫn 100 trong fixture, không diễn giải mốc khởi tạo đó thành nguồn đã được chứng nhận. Ba lớp bằng chứng cần có: capability/object/đích theo tài liệu phiên bản; baseline và bàn giao liên tục với runtime được hỗ trợ; readback đầy đủ khóa/cột tại mốc thống nhất. Given baseline đầy đủ và chuỗi thay đổi liên tục có bằng chứng, When readback tại mốc mục tiêu khớp oracle độc lập và kiểm tra chất lượng đạt, Then mới chứng nhận đúng mốc/phạm vi đó; thiếu bằng chứng bắt buộc vẫn HOLD. Thuật toán version chỉ đúng theo giả định đã nêu; nó không bổ sung các dòng chưa được cung cấp và không là cơ chế khôi phục phổ quát cho SAP.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hỗ trợ delta ở connection chưa đủ để bật cho một object?
2. Một lần không nhận thay đổi có chứng minh dữ liệu đích đúng không?
3. Vì sao delete chỉ có khóa vẫn cần nằm trong bộ kiểm thử?
4. Điểm khác nhau giữa `head` và `certified` trong fixture là gì?
5. Replay có thể được nhận diện chỉ bằng số tiền và ngày chứng từ không?
6. Vì sao không lấy kết quả của hàm apply làm expected cho chính hàm đó?
7. Những điều gì bài thử cục bộ không chứng minh về SAP?

<details>
<summary>Đáp án tự kiểm</summary>

1. Còn container, extraction capability, semantics, khóa, release, target, load type, kiểu dữ liệu và prerequisites cụ thể. Điều kiện phải được chứng minh trên toàn đường nạp.
2. Không. Có thể là zero-change hợp lệ hoặc lỗi/không đọc đúng phạm vi. Đích vẫn cần bằng trạng thái kỳ vọng và giữ dữ liệu không đổi.
3. Để không viết một phép kiểm vô tình đòi ảnh đầy đủ cho mọi thông điệp xóa; phải kiểm khóa vắng ở trạng thái hiện hành theo hợp đồng. Hành vi nguồn thật vẫn cần xác minh.
4. `head` là tiến độ nhận liên tục của fixture; `certified` là mốc đã có readback đúng oracle độc lập. Nhận được sequence lớn nhất không đồng nghĩa khoảng trước đó đầy đủ.
5. Không. Hai chứng từ hợp lệ có thể giống amount/ngày; dùng cách đó sẽ xóa nhầm. Fixture dựa ID bất biến, còn SAP dựa cơ chế được hỗ trợ trong đường nạp thực tế.
6. Hai phía cùng mắc một lỗi sẽ vẫn khớp. Oracle cần được suy từ yêu cầu và tính độc lập, có ca âm để chứng minh validator bắt được sai.
7. Không chứng minh quyền, prerequisites, capability nguồn/đích, chạy flow, runtime checkpoint, hiệu năng, độ trễ hoặc khôi phục của tenant thật. Những phần đó là `NOT_EXECUTED` trong bài này.

</details>

## Checklist nghiệm thu

Bài thực hành cục bộ đạt khi có đủ:

- [ ] Nêu đúng phạm vi tổng hợp và không tuyên bố đã chạy SAP.
- [ ] Phân biệt ba load type, đặc biệt việc bỏ initial không tạo baseline đầy đủ.
- [ ] Có hồ sơ eligibility theo nguồn/container/object/đích/load type; chỗ chưa kiểm chứng được ghi rõ.
- [ ] Hợp đồng I/U/D, khóa, version và sequence của fixture được nêu tường minh, không gán chúng cho mọi connector.
- [ ] Baseline S100 và oracle S104/S108 được nhập độc lập, đúng tiền tệ và phép tính.
- [ ] Dòng 0, dòng âm, update không đổi tiền và delete chỉ khóa đều được kiểm.
- [ ] Readback kiểm null/duplicate, khóa thiếu/thừa và cột; không chỉ count/tổng.
- [ ] Zero-change không xóa baseline; replay không làm nhân đôi; out-of-order không hồi sinh G hay hạ version A.
- [ ] Không chứng nhận checkpoint đi qua khoảng hở hoặc trước khi readback đạt.
- [ ] Ca âm ID/sequence/version xung đột, khóa lỗi và khóa thừa bị bắt thật sự.
- [ ] Phân biệt tiến độ nhận dữ liệu với thời điểm dữ liệu được consumer nhìn thấy.
- [ ] Mọi khuyến nghị áp dụng thật còn phụ thuộc tài liệu phiên bản và quyền hợp lệ.

Mẫu biên bản được đặt tại mục 6.5; chỉ ký kết luận trong đúng phạm vi bằng chứng được ghi ở đó.

Chỉ nâng kết luận sang “delta của đường nạp thực đã được kiểm chứng” khi có thêm bằng chứng hợp lệ ở cả ba lớp điều kiện sản phẩm, runtime và dữ liệu. Một bản sao đủ mới nhưng sai khóa, sai xóa hay sai đơn vị tiền vẫn không phải dữ liệu đáng tin cậy cho SAP Analytics Cloud hoặc một sản phẩm dữ liệu tiếp theo.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu ngày **17/12/2026**, dùng để xác minh hành vi sản phẩm, không phải nguồn của fixture. Khi áp dụng vào tenant cụ thể, kiểm tra lại tài liệu tương ứng release, space type, source object và target; các tính năng cloud có thể thay đổi.

1. [SAP Datasphere: Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): đối chiếu hướng sử dụng, load type và các chú thích hỗ trợ.
2. [SAP Datasphere: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): load type và chế độ chạy delta, cùng cảnh báo về Delta Only.
3. [SAP Datasphere: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md): prerequisites theo release, loại object và điều kiện không primary key.
4. [SAP Datasphere: SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md): phân biệt đích local table và local table (file).
5. [SAP Datasphere: Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md): ý nghĩa và điều kiện của Delta Capture tại bảng nội bộ.
6. [SAP Datasphere: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): khác biệt pause, resume và các nhánh stop/runtime state.
7. [SAP Learning: Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2): bối cảnh replication flow, lưu ý filter với ABAP CDS delta và cách dữ liệu được nhìn thấy ở đích file.

8. [SAP Datasphere: Creating a Replication Flow — Merge Data Automatically](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md?plain=1#L1623-L1635): điều kiện file-space Initial and Delta, inbound buffer và lúc dữ liệu được merge vào local table (file).
