# Chọn trường khóa và cột thay đổi cần giữ ở đích

> **Trọng tâm bài học:** chọn và bảo toàn khóa dòng, cột nghiệp vụ cùng bằng chứng thay đổi cần để cập nhật đúng dữ liệu SAP ở đích. **Nguyên tắc cốt lõi:** nhận diện đúng đối tượng và diễn giải đúng bản ảnh trước khi tổng hợp; tổng khớp không thay thế được tập khóa, thứ tự có thẩm quyền, ngữ nghĩa xóa và khả năng phát lại không đổi kết quả.

## Mục tiêu học tập

1. Phân biệt hạt dữ liệu, khóa hiện trạng, khóa sự kiện và khóa snapshot để không trộn nhiều phiên thành nhiều khoản tiền.
2. Thiết kế mapping bảo toàn mã, measure–unit, thuộc tính biến động và nguồn gốc các cột thời gian.
3. Tính và đối chiếu trạng thái cuối, nhóm và tập khóa khi có after-image, delete chỉ mang khóa, số âm và replay.
4. Phát hiện lỗi cùng timestamp, ảnh cũ đến muộn, xung đột cùng version và reset generation bằng ca thử cụ thể.
5. Lập hồ sơ bàn giao có cổng chặn, retest và phạm vi ký, tách kết quả fixture khỏi bằng chứng SAP runtime.

Một luồng trích xuất có thể trả đúng tổng trong lần tải đầu, rồi mất khả năng cập nhật ngay khi một dòng đổi thuộc tính. Nguyên nhân thường nằm ở một quyết định tưởng như vô hại: bỏ năm tài chính vì báo cáo chỉ xem năm nay, đổi số chứng từ thành số nguyên, không giữ loại bản ghi vì giao diện không dùng, hoặc dùng thời điểm nạp để chọn phiên bản mới nhất.

Bài học này thiết kế **hợp đồng trường tối thiểu** cho đường đi từ nguồn SAP đến lớp lưu ở Datasphere/BW và báo cáo. Mục tiêu không phải giữ mọi cột vô điều kiện, mà giữ đủ thông tin để trả lời: dòng nào đang được nói tới, bản thay đổi mang ý nghĩa gì, thứ tự nào có thẩm quyền, và bằng chứng nào cho phép chạy lại mà không đổi kết quả.

Các tên trường và dữ kiện dưới đây là **hợp đồng học tập tự thiết kế**, không phải cấu trúc của một CDS/API chuẩn áp dụng cho mọi edition SAP.

## 1. Chốt hạt dữ liệu trước khi đánh dấu cột khóa

### 1.1. Một dòng ở đích đại diện cho điều gì?

Câu “lấy dữ liệu chứng từ” chưa xác định hạt. Một chứng từ có thể có nhiều dòng, nhiều phân bổ, nhiều sổ và nhiều biểu diễn tiền. Ngược lại, một nguồn phân tích có thể đã gộp nhiều dòng nghiệp vụ thành một dòng tháng–công ty–tài khoản. Khóa của hai loại nguồn không thể hoán đổi.

Viết một câu có thể kiểm chứng:

> Trong contract AR-KEY-V1, mỗi dòng trạng thái là một khoản mục phân tích theo nguồn, client, sổ, công ty, năm tài chính, số chứng từ và số dòng. Một dòng chỉ có một giá trị OpenAmount và mã tiền ở cùng phiên trạng thái.

Câu này là quy ước của nguồn giả lập. Khi chọn nguồn thật, phải thay bằng hạt công bố trong metadata và bằng chứng dữ liệu của đúng source object. Không tự lấy khóa bảng nền làm khóa view có join, cũng không suy rằng view mang chữ Item chắc chắn có một dòng cho mỗi số dòng chứng từ.

Ba thử nghiệm nhanh cho hạt:

1. Cùng số chứng từ và số dòng nhưng khác năm có cùng tồn tại không?
2. Thêm text theo ngôn ngữ có tạo hai dòng vật lý cho cùng khoản mục không?
3. Khi đổi sổ hoặc biểu diễn tiền, đó là dòng khác hay cột khác trong nguồn này?

Nếu chưa trả lời được, chưa đủ cơ sở cấu hình UPSERT.

### 1.2. Khóa hiện trạng, khóa sự kiện và khóa phiên công bố

| Loại khóa | Nhận diện | Cách dùng trong bài | Không thay thế được |
| --- | --- | --- | --- |
| Khóa hiện trạng K | Một đối tượng ở hạt đã chốt | Tìm dòng để thay bản ảnh hoặc đánh dấu xóa | Danh tính của từng lần thay đổi |
| Khóa sự kiện E | Một thay đổi hoặc bản ghi trong luồng có ngữ nghĩa xác định | Nhận diện phát lại, truy vết gói và xử lý trùng | Khóa nghiệp vụ của dòng ở báo cáo |
| Khóa snapshot S | Một tập trạng thái đã công bố | Mở lại S0/S1 và đối chiếu phiên cũ | Thứ tự thay đổi của từng dòng |
| Khóa thay thế ở kho | Định danh nội bộ do mô hình tạo | Tối ưu liên kết hoặc quản lý lịch sử | Hợp đồng ánh xạ từ khóa nguồn |

Không thêm LoadRunId vào khóa bảng hiện trạng chỉ để hết lỗi trùng. Việc đó biến mỗi lần chạy thành một bản sao hợp lệ theo khóa mới, trong khi nghiệp vụ vẫn chỉ có một dòng. Nếu chủ đích lưu lịch sử, hãy thiết kế bảng lịch sử riêng và nói rõ khóa phiên bản.

Tương tự, một UUID sinh ngẫu nhiên ở mỗi lần nhận không phải bằng chứng sự kiện nguồn mới. Cùng một message được gửi lại sẽ có UUID nhận mới nhưng không được làm tăng số tiền lần nữa.

### 1.3. Khóa phải đi qua toàn bộ phép biến đổi

Giả sử nguồn có K đầy đủ, nhưng projection chỉ giữ DocumentNo, Amount và CustomerGroup. Khóa đã mất trước khi dữ liệu tới đích. Đánh dấu DocumentNo là primary key tại đích không khôi phục thông tin đã bỏ.

Một phép join còn có thể làm hỏng hạt mà không xóa cột khóa. Nếu một khoản mục ghép được hai text, hai dòng kết quả mang cùng K. Cần sửa điều kiện ngôn ngữ/hiệu lực hoặc chọn mô hình text riêng, không dùng DISTINCT để che tùy tiện các dòng khác nội dung.

Trong cơ chế CDS CDC được mô tả bởi SAP, ánh xạ khóa của bảng nền tới phần tử view là một yêu cầu của ghi nhận thay đổi; trường hợp đơn giản và join phức tạp có cách khai báo khác nhau. Đây là lý do phải kiểm tra mapping thực tế, không chỉ tìm một annotation có chữ delta. Tham khảo [SAP: Loading and Replicating Data from ABAP CDS Views](https://help.sap.com/docs/SAP_LANDSCAPE_TRANSFORMATION_REPLICATION_SERVER_FOR_SAP_S4HANA/6c1517d53535498181a2c12d31d1b54a/369eff37c3144f5b894d84d8dc7ff645.html) trong đúng phạm vi sản phẩm.

## 2. Lập danh sách cột theo trách nhiệm, không theo màn hình

### 2.1. Nhóm nhận diện và không gian tên

Hợp đồng mẫu chọn:

```text
K = (
  SourceSystem, SourceClient, Ledger, CompanyCode,
  FiscalYear, DocumentNo, ItemNo
)
SourceObjectContract = AR_EDU_V1
```

`SourceObjectContract` được ghi trong manifest và cấu hình tuyến. Nếu nhiều object có hạt hoặc ý nghĩa khác nhau cùng đi vào một vùng lưu, phải có namespace đủ để không trộn chúng. Không đơn giản thêm tên object vào một tổng chung rồi gọi đó là hợp nhất dữ liệu: hai object có thể cùng biểu diễn một nghiệp vụ.

| Thành phần | Lý do giữ trong contract mẫu | Bằng chứng cần lấy ở nguồn thật |
| --- | --- | --- |
| SourceSystem | Hai hệ thống có thể phát cùng số chứng từ | Danh tính hệ thống ổn định, không phải nhãn connection đổi tùy ý |
| SourceClient | Tách phạm vi client khi tuyến thực sự bao gồm nhiều client | Metadata tuyến và quy tắc cô lập client |
| Ledger | Cùng khoản mục có thể xuất hiện ở nhiều căn cứ sổ | Hạt view, phạm vi sổ và chính sách báo cáo |
| CompanyCode | Số chứng từ có thể trùng giữa công ty | Khóa đối tượng và chứng từ mẫu |
| FiscalYear | Phân biệt số được sử dụng lại giữa các năm | Khóa nguồn; không thay bằng YEAR(PostingDate) nếu khác ngữ nghĩa |
| DocumentNo | Nhận diện chứng từ trong phạm vi trên | Kiểu, độ dài, quy tắc số 0 đầu |
| ItemNo | Phân biệt các dòng cùng chứng từ | Hạt dòng, khóa phân bổ nếu nguồn có thêm cấp |

Đây không phải lời khuyên thêm client hoặc ledger vào mọi API. Có API đã cô lập client ngoài payload; có nguồn không có hạt sổ; có object cần thêm khóa khác. Hãy giữ chiều bị cố định như một **ràng buộc có bằng chứng** trong manifest, hoặc đưa thành cột khi phạm vi có thể mở rộng. Không bịa giá trị 100 hay 0L để lấp chỗ chưa biết.

### 2.2. Nhóm giá trị nghiệp vụ và ngữ nghĩa

Cột thay đổi không thay thế cột nghiệp vụ. Muốn giải thích số sau cập nhật cần giữ đủ các trường làm thay đổi phép tính hoặc phạm vi:

- Amount đi với Currency; Quantity đi với Unit, nếu nguồn có lượng.
- Dấu có nghĩa gì, amount đã mang dấu hay phải áp DebitCreditIndicator.
- PostingDate, FiscalYear, FiscalPeriod và vai trò riêng của từng trường cần cho báo cáo.
- Trạng thái dùng để nhận hoặc loại dòng; không bỏ rồi suy lại từ việc amount có bằng 0.
- Khóa tham chiếu đảo/hủy nếu nguồn và yêu cầu cần truy vết.
- Khóa tổ chức phục vụ quyền và đối chiếu, không chỉ nhãn đang hiển thị.
- Thuộc tính có thể đổi mà không làm amount đổi, ví dụ CustomerGroup trong bài.

Một thay đổi nhóm từ G1 sang G3 có thể làm tổng toàn bộ đứng yên nhưng chuyển tiền giữa hai nhóm. Luồng chỉ so Amount để phát hiện thay đổi sẽ bỏ sót nghiệp vụ báo cáo này.

Nếu không cần text ở lớp lưu dòng, có thể để text ở dimension riêng. Nhưng phải giữ khóa join, ngôn ngữ/ngày hiệu lực cần thiết và cơ chế cập nhật dimension. Không ép giữ mọi tên người, email hay ghi chú tự do chỉ vì đang “giữ dữ liệu để audit”. Phạm vi dữ liệu và thời hạn lưu phải phù hợp mục đích, quyền truy cập và chính sách được duyệt.

### 2.3. Nhóm mô tả thay đổi

| Trường logic | Câu hỏi giải được | Điều phải xác minh, không được tự giả định |
| --- | --- | --- |
| ChangeKind | Thêm, thay trạng thái, xóa hay hiệu chỉnh cộng dồn? | Bộ mã của đúng nguồn/consumer; có before-image hay không |
| SourcePosition hoặc SourceVersion | Bản nào đi sau trong phạm vi được bảo đảm? | So sánh theo khóa, partition, request hay toàn luồng |
| SourceChangedAt | Thay đổi ở nguồn xảy ra khi nào? | Múi giờ, precision, nullable, sự kiện nào làm nó đổi |
| EventIdentity | Đây là sự kiện mới hay bản phát lại? | Phạm vi duy nhất và việc ID có ổn định khi retry không |
| SubscriptionGeneration | Có phải cùng vòng đăng ký ban đầu? | Reset/reinitialize có tái sử dụng vị trí hoặc ID không |
| ImageKind | Payload là toàn bộ trạng thái, phần thay đổi hay ảnh trước? | Cách xử lý cột không xuất hiện khác NULL |
| IngestedAt | Đích nhận được lúc nào? | Là thời gian của đích, không mặc nhiên là thứ tự nguồn |
| LoadRunId / PackageId | Dòng đi qua lần chạy, gói nào? | Chỉ phục vụ vận hành/truy vết, không tạo nghiệp vụ mới |
| ContractVersion | Dòng được hiểu theo cấu trúc/ngữ nghĩa nào? | Quy tắc chuyển schema và xử lý dữ liệu cũ |

Không phải tuyến SAP nào cũng cung cấp từng trường trên. Bảng mô tả **nhu cầu bằng chứng**. Nếu thiếu version ổn định, có thể phải dựa vào thứ tự do connector được hỗ trợ bảo đảm, snapshot nhất quán hoặc chiến lược đối chiếu khác. Không tự sinh một số đếm ở đích rồi tuyên bố đó là thứ tự commit nguồn.

### 2.4. Cột có thể được giữ ngoài bảng phục vụ báo cáo

“Giữ ở đích” không có nghĩa phơi toàn bộ technical envelope cho mọi người xem SAC. Một thiết kế hợp lý có thể chia:

1. Vùng nhận được bảo vệ: K, payload và envelope cần để xử lý, với retention đã chốt.
2. Bảng hiện trạng: mỗi K một trạng thái, cùng dấu vết phiên được chấp nhận.
3. Bảng nhật ký quyết định: event nào áp dụng, phát lại, quá cũ hay xung đột.
4. Manifest công bố: snapshot, phạm vi, số dòng, tập khóa kiểm chứng, thời điểm và trạng thái đầy đủ.
5. Mô hình tiêu thụ: chỉ trường nghiệp vụ và lineage cần cho người dùng được phép.

Có thể dùng chức năng quản lý sẵn của sản phẩm thay vì tự xây cả năm thành phần. Thiết kế logic phải có chỗ trả lời các câu hỏi trên; không yêu cầu truy cập trực tiếp bảng nội bộ không được hỗ trợ.

```mermaid
flowchart LR
    A["Nguồn và metadata đúng release"] --> B["Chốt hạt và K"]
    B --> C["Giữ payload cùng envelope hợp lệ"]
    C --> D["Kiểm schema, null và cardinality"]
    D --> E["Diễn giải image và thứ tự"]
    E --> F["Nhận diện replay hoặc xung đột"]
    F --> G["Áp dụng trạng thái theo K"]
    G --> H["Đối chiếu khóa, nhóm và tổng"]
    H --> I["Công bố snapshot đủ điều kiện"]
    E --> J["Giữ bằng chứng xử lý"]
    F --> J
    H --> J
```

## 3. Ví dụ hoàn chỉnh: tám khóa, cùng timestamp nhưng khác phiên

### 3.1. Phạm vi và hợp đồng của ví dụ

Nguồn `AR_EDU_V1` là mô phỏng các khoản mục công nợ quản trị theo sổ. `OpenAmount` là **giá trị trạng thái của chỉ tiêu mô phỏng**, không phải hướng dẫn sửa số tiền bút toán đã ghi sổ. Các cập nhật và xóa ở đây là sự kiện thử nghiệm trong fixture; không yêu cầu xóa chứng từ FI thật.

Các quy tắc độc lập với tên sản phẩm:

```text
Contract: AR-KEY-V1
Current-state key: K đã nêu ở mục 2.1
Currency: EUR cho toàn bộ fixture
Image: UPSERT mang ảnh trạng thái đầy đủ; DELETE mang đủ K
Order: SourceVersion tăng trong từng K và cùng Generation G1
Event identity: (Generation, EventId), ổn định khi phát lại
Same version + same canonical payload: lặp, không đổi nghiệp vụ
Same version + different payload: xung đột, chặn công bố ứng viên
Old version: không ghi đè trạng thái mới; lưu quyết định
Report R: SYS-A, client 100, ledger 0L, company 1000, FY2026
```

`SourceVersion` là khả năng được giả lập để người học tính được kết quả. Nó **không khẳng định** mọi CDS, API hay ODP đều cung cấp cột này. Không so version 31 của R04 với version 12 của R01 để chọn bỏ dòng: thứ tự chỉ có nghĩa trong cùng K.

### 3.2. Snapshot S0

Trong bảng, `Doc` và `Item` được giữ dạng chuỗi. Mỗi Rxx là nhãn tiện theo dõi, không thay K trong xử lý thật.

| ID | System | Client | Ledger | Company | FY | Doc | Item | Group | OpenAmount EUR | Version |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: |
| R01 | SYS-A | 100 | 0L | 1000 | 2026 | 0000000100 | 001 | G1 | 100.00 | 10 |
| R02 | SYS-A | 100 | 0L | 1000 | 2026 | 0000000100 | 002 | G1 | 60.00 | 20 |
| R03 | SYS-A | 100 | 0L | 1000 | 2027 | 0000000100 | 001 | G2 | 30.00 | 10 |
| R04 | SYS-A | 100 | 0L | 2000 | 2026 | 0000000100 | 001 | G2 | 80.00 | 30 |
| R05 | SYS-B | 100 | 0L | 1000 | 2026 | 0000000100 | 001 | G1 | 200.00 | 10 |
| R06 | SYS-A | 100 | 2L | 1000 | 2026 | 0000000100 | 001 | G1 | 100.00 | 10 |
| R07 | SYS-A | 200 | 0L | 1000 | 2026 | 0000000100 | 001 | G3 | 40.00 | 10 |
| R08 | SYS-A | 100 | 0L | 1000 | 2026 | 0000000101 | 001 | G1 | -20.00 | 10 |

Có tám dòng, tám K phân biệt. Tổng kiểm soát kỹ thuật toàn fixture:

```text
Tổng dương = 610.00 EUR
Tổng âm    = -20.00 EUR
Tổng thuần = 590.00 EUR
R tại S0   = R01 + R02 + R08 = 140.00 EUR, 3 khóa
```

590 là checksum số học của bộ thử nhiều sổ/nhiều phạm vi, **không phải doanh thu hợp nhất**. Không cộng thêm sổ 2L vào 0L rồi diễn giải thành một kết quả kinh doanh. Báo cáo R có phạm vi cụ thể để kiểm chứng việc khóa và quyền không bị mất.

Các cặp R01/R03, R01/R04, R01/R05, R01/R06, R01/R07 và R01/R02 lần lượt làm lộ thiếu năm, công ty, hệ thống, sổ, client và item. Mẫu cố ý dùng các số giống nhau để kiểm thử khóa, không phải dữ liệu thật của doanh nghiệp.

### 3.3. Các sự kiện thay đổi hợp lệ từ S0 sang S1

Mọi thời điểm nguồn trong bảng thuộc ngày 2027-01-15 và dùng UTC. Với UPSERT, các cột không in lại giữ giá trị của ảnh đầy đủ đã xác định; đây là cách rút gọn trình bày, không phải partial-update protocol.

| EventId | K tham chiếu | ChangeKind | SourceVersion mới | SourceChangedAt UTC | Ảnh mới hoặc hành vi |
| --- | --- | --- | ---: | --- | --- |
| E101 | R01 | UPSERT | 11 | 12:00:00.100Z | OpenAmount = 120.00, Group = G1 |
| E102 | R02 | UPSERT | 21 | 12:00:00.100Z | OpenAmount = 60.00, Group = G2 |
| E103 | R04 | DELETE | 31 | 12:00:00.200Z | Chỉ K và envelope, không có amount |
| E104 | R09 mới | UPSERT | 1 | 12:00:00.300Z | SYS-A/100/0L/1000/2026/0000000102/001, -25.00 EUR, G1 |
| E105 | R01 | UPSERT | 12 | 12:00:00.300Z | OpenAmount = 110.00, Group = G1 |
| E106 | R02 | UPSERT | 22 | 12:00:00.100Z | OpenAmount = 60.00, Group = G3 |

E102 và E106 cùng K, cùng timestamp nhưng khác version và thuộc tính. Đồng hồ được công bố có độ phân giải hữu hạn; không được dùng timestamp một mình để kết luận hai sự kiện giống nhau. Bộ thử cho phép E106 tới trước E102; SourceVersion trong hợp đồng vẫn xác định ảnh cuối của R02 là G3.

R09 có số âm là một khoản mục nghiệp vụ thử nghiệm riêng. Nó có K riêng và phải tồn tại trong hiện trạng. Nó không có nghĩa “xóa R01”, dù số âm xuất hiện cùng đợt thay đổi.

### 3.4. Phát lại và đến sai thứ tự

Sau khi nhận sáu thay đổi trên, đích còn nhận:

- Bản gửi lại **E101**, cùng Generation G1, cùng payload và version 11.
- Bản ảnh cũ của R01 version 10, amount 100.00, được nhận muộn hơn E105.
- Một lần đọc lại cùng bộ E101–E106 do xử lý retry.

Cả ba tình huống đều không được tạo thêm tiền hoặc đưa R01 từ 110 về 100/120. `IngestedAt` mới hơn chỉ chứng minh đích nhận muộn hơn. Nó không thay đổi ý nghĩa cũ/mới của bản ảnh nguồn.

Một hệ thống có thể không phát từng trạng thái trung gian theo cách fixture làm. Khi dùng connector được hỗ trợ, cần kiểm chứng cam kết thứ tự/bản ảnh của tuyến đó. Không tự ghép mã tự xử lý vào bảng nội bộ của sản phẩm chỉ để giống ví dụ này.

### 3.5. Kết quả chuẩn S1

| ID còn hoạt động | OpenAmount EUR | Group cuối | Bằng chứng quyết định |
| --- | ---: | --- | --- |
| R01 | 110.00 | G1 | Version 12; E101 lặp/version cũ không ghi đè |
| R02 | 60.00 | G3 | Version 22 dù cùng timestamp với version 21 |
| R03 | 30.00 | G2 | Không đổi |
| R05 | 200.00 | G1 | Không đổi, không bị trộn SYS-A |
| R06 | 100.00 | G1 | Không đổi, riêng sổ 2L |
| R07 | 40.00 | G3 | Không đổi, riêng client 200 |
| R08 | -20.00 | G1 | Dòng âm hợp lệ được giữ |
| R09 | -25.00 | G1 | Dòng âm mới có khóa riêng |

R04 không còn trong tập hoạt động. Dấu vết xóa/version có thể vẫn cần ở vùng xử lý theo thiết kế để ngăn bản ảnh cũ làm sống lại dòng. Không nhầm số dòng vật lý của vùng kỹ thuật với số dòng active của báo cáo.

```text
Tập K(S1) = K(S0) - {K(R04)} + {K(R09)}
Số active = 8; số K phân biệt = 8
Tổng dương = 540.00; tổng âm = -45.00
Tổng thuần = 495.00 EUR
Bridge = 590 + (120-100) - 80 - 25 + (110-120) = 495
Hai thay đổi nhóm của R02 đóng góp 0 vào bridge tiền

Báo cáo R(S1): R01, R02, R08, R09
R = 110 + 60 - 20 - 25 = 125.00 EUR, 4 khóa
G1 trong R = 110 - 20 - 25 = 65.00 EUR
G3 trong R = 60.00 EUR; G2 trong R = 0.00 EUR
```

590→495 không đủ để nghiệm thu một mình. S0/S1 đều có tám active, nhưng khác tập khóa; R02 phải chuyển nhóm; hai dòng âm phải còn. Bộ kiểm chứng cần so cả ba mặt.

### 3.6. Các quyết định thiết kế và lý do

1. **Giữ K đầy đủ và kiểu chuỗi cho mã.** Mẫu chứa xung đột có chủ đích ở từng chiều. Cắt số 0 hoặc bỏ năm để tiết kiệm cột làm mất khả năng ánh xạ về nguồn.
2. **Tách hiện trạng với lịch sử xử lý.** Báo cáo cần một ảnh cuối theo K; retry cần chứng cứ event. Thêm event ID vào khóa hiện trạng sẽ làm cả version 11 và 12 cùng được cộng.
3. **Giữ thứ tự có thẩm quyền, không lấy thứ tự đến.** E106/E102 cùng timestamp, E101 có thể tới lại sau E105. Version theo K là bằng chứng trong fixture; tuyến thật phải có cam kết tương đương hoặc chiến lược khác được chứng minh.
4. **Giữ delete và số âm như hai khái niệm khác nhau.** E103 chỉ K nhưng có tác động xóa active R04. R09 mang -25 vẫn là dòng active. Suy ChangeKind từ dấu amount sẽ xử lý sai cả hai.
5. **Kiểm tập và nhóm ngoài tổng thuần.** Hai thay đổi của R02 không làm tổng đổi; cùng tổng vẫn có thể sai drill-down. Khóa tổ chức còn giúp chứng minh không có dữ liệu ngoài phạm vi R.

### 3.7. Sản phẩm bàn giao có thể kiểm lại

Hồ sơ mẫu `KEY-MAP-01` gồm contract AR-KEY-V1, dictionary K, bảng mapping cột, manifest S0, sáu event hợp lệ, các bản replay, kết quả S1 và nhật ký quyết định. Trong dữ liệu thật, bằng chứng source object/release/connection và quyền nằm ở nơi được kiểm soát, không nhúng credential vào tài liệu.

| Cổng | Điều kiện và thao tác | Kết quả bắt buộc |
| --- | --- | --- |
| G1 — metadata | Xác nhận nguồn và hạt đúng contract | K đầy đủ; type/length không làm mất mã; edition/release được ghi |
| G2 — initial | Đọc S0 nhất quán và đưa vào hiện trạng | 8 dòng/8 K; checksum 590; báo cáo R 140/3 K |
| G3 — cập nhật | Áp E101–E106 theo nghĩa after-image của bài | Active S1 8/8 K, 495; R01 110; R02 G3; không R04 |
| G4 — replay | Nhận E101 lại và chạy lặp cùng input | S1 không đổi; quyết định lặp/quá cũ có dấu vết |
| G5 — sai thứ tự | Cho E106 tới trước E102, ảnh R01 v10 tới cuối | R02 vẫn G3; R01 vẫn 110; không lấy IngestedAt thắng |
| G6 — tiêu thụ | Đọc/export R bằng danh tính chỉ được phạm vi R | 4 khóa, 125 EUR, G1=65/G3=60; không lộ phạm vi khác |
| G7 — ngoại lệ | Cùng K/version nhưng payload khác nhau | Không chọn ngẫu nhiên; chặn chứng nhận ứng viên và giữ S1 đã công bố |

Các kết quả trên là **oracle của fixture**, chưa phải tuyên bố đã chạy SAP runtime. Khi thử thật phải điền quan sát, định danh run, phiên bản mapping và người kiểm chứng. Cổng G7 đạt về hành vi khi hệ thống phát hiện/chặn xung đột, không phải khi buộc một trong hai payload thành số chính thức.

**Phiếu kết luận mẫu `KEY-MAP-01/S1`:** bộ đầu ra đã điền gồm mapping ở mục 5.1, tám khóa active ở mục 3.5, manifest S1 có 540/-45/495 EUR, báo cáo R bốn khóa/125 EUR và nhật ký replay/quá cũ trong Generation G1. Các quan sát dưới đây là **giả lập để hướng dẫn kết luận**, không phải log của một hệ thống SAP đã được thực thi. Mỗi ca bắt đầu từ trạng thái được ghi; không cộng kết quả các ca với nhau.

| Lượt trong hồ sơ | Đầu vào và thao tác | Quan sát giả lập | Quyết định và retest |
| --- | --- | --- | --- |
| G3-F — bỏ sót đổi nhóm | S0 rồi đủ sáu event, nhưng bản hiện thực sai bỏ E106 do timestamp trùng E102 | Current 8 K/495 và R 4 K/125; R02 vẫn version21/G2, R có G1=65/G2=60/G3=0 | FAIL bảo toàn thuộc tính; không ký chỉ vì tổng khớp. Sửa nhận diện/thứ tự đúng contract, không chỉnh group thủ công ở báo cáo. |
| G3-R — kiểm lại sau sửa | Từ S0 sạch, dùng mapping đã sửa, áp lại E101–E106 và so từng K | R02 version22/G3; S1 đủ tám K, R04 vắng; R gồm R01/R02/R08/R09, G1=65/G3=60; 495 và 125 đúng | PASS phạm vi cập nhật của fixture; giữ cả bằng chứng G3-F và G3-R cùng phiên mapping tương ứng. |
| G4/G5 — thử lại và ảnh cũ | Từ S0, cho E106 tới trước E102 và nhận đủ các event còn lại; sau khi đạt S1, replay E101–E106 rồi ảnh R01 version10 | R01 vẫn version12/110, R02 vẫn version22/G3; tám active/495 và bốn K/125 không đổi | PASS tính không đổi khi replay và bảo vệ ảnh mới; nhật ký phân biệt lặp với quá cũ, không tăng nghiệp vụ theo RunId. |
| G7-X — cùng phiên khác nội dung | Từ S1 đã công bố, ứng viên nhận E199/G1 cho K(R02), version22, amount60 nhưng Group=G9 | Phát hiện payload khác G3 ở cùng K/version; ứng viên bị chặn, S1 cũ vẫn G3/60 và R125 | PASS hành vi chặn xung đột, **không** PASS dữ liệu G9. Điều tra nguồn/mapping; chỉ tạo và thử lại ứng viên hợp lệ sau khi có bằng chứng giải quyết. |

Người phụ trách nguồn xác nhận hạt, khả năng và nghĩa cột; người phát triển chịu trách nhiệm mapping/diễn giải ảnh; người kiểm thử xác nhận G2–G7 bằng tập khóa và kết quả thật. Đây là phân công trong tình huống học tập, không phải tên role SAP mặc định. Hồ sơ có thể ghi **PASS kiểm chứng fixture** sau các lượt đạt trên; hỗ trợ source–release–interface–consumer, quyền hiệu lực, phục hồi và hiệu năng của tuyến SAP thật vẫn **NOT_TESTED** nếu chưa thu bằng chứng. Chỉ ký phạm vi tích hợp đã quan sát, giữ cổng thiếu bằng chứng ở BLOCKED/NOT_TESTED thay vì sao chép nhãn PASS của mô phỏng.

## 4. Đọc đúng ngữ nghĩa thay đổi của tuyến SAP

### 4.1. After-image không phải phần tiền được cộng thêm

Trong contract mẫu, E101=120 là ảnh mới của R01; thay 100 bằng 120 chứ không thêm 120 vào 100. Sau E105, ảnh cuối là 110. Cầu nối của hai lần là +20 và -10, không phải +120 và +110.

Nếu giữ S0 rồi append các UPSERT E101/E102/E104/E105/E106, bỏ qua delete E103, tổng sai là:

```text
590 + 120 + 60 - 25 + 110 + 60 = 915 EUR
```

Nhận E101 lại và append tiếp sẽ thành 1035 EUR. Đây là **một ca lỗi được định nghĩa cụ thể**, không phải tổng của mọi loại lỗi trong bài. Muốn sửa phải dùng đúng semantics hiện trạng hoặc mô hình delta cộng dồn được thiết kế riêng, không tạo dòng bù -420 để ép 915 về 495.

BW có các ngữ nghĩa record mode/bản ảnh khác nhau. Tài liệu [Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html) mô tả ảnh trước, ảnh sau và ảnh cộng dồn trong bối cảnh tích hợp tương ứng. Vì vậy không đặt một bảng CASE dùng cho mọi extractor chỉ dựa trên tên trường “record mode”.

Tài liệu [Remote Subscription of Type UPSERT](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/a9f926ea021d49da826bdb68537cf6c8.html) và [Remote Subscription of Type INSERT](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/6219dc9683684ad6804a59ae118b3a79.html) cho thấy cách ánh xạ/tiêu thụ thay đổi phụ thuộc loại subscription. Đây là các tuyến BW cụ thể, không phải cam kết rằng mọi luồng Datasphere phải tạo cùng trường SDI hoặc cùng bảng mã.

### 4.2. Xóa có thể chỉ mang khóa

Một thông điệp xóa không cần lặp lại amount cũ nếu consumer biết K của trạng thái cần gỡ. Bởi vậy phép lọc `Amount IS NOT NULL` trước khi diễn giải ChangeKind có thể xóa luôn thông điệp E103 khỏi đường xử lý.

SAP mô tả các kiểu bản ghi CDC theo target và phase trong [Apache Kafka Targets for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6df55db4028842c1b1866e709ffef456.html), bao gồm trường hợp delete chỉ có khóa. Dùng điều này để đặt câu hỏi kiểm chứng envelope của tuyến đang dùng, không sao chép mã operation giữa Kafka, BW và local table.

Xóa trong nguồn, archive, bị loại khỏi filter và mất quyền đọc có thể tạo các tập kết quả nhìn giống nhau nhưng không cùng ý nghĩa. Không đánh dấu mọi khóa “không thấy trong lần đọc này” là xóa nếu lần đọc chưa phải snapshot đầy đủ cùng quyền. Một trang API lỗi hoặc user bị thu hẹp quyền không phải bằng chứng nguồn đã xóa các dòng vắng mặt.

### 4.3. Timestamp và watermark không phải một thứ

`SourceChangedAt` cần mô tả sự kiện nào làm nó đổi. `PostingDate` có thể cũ dù thuộc tính vừa thay đổi; `IngestedAt` mới có thể do replay. Timestamp chỉ có độ phân giải giây/millisecond còn có thể trùng ở nhiều bản.

Với luồng tùy thiết kế đọc theo timestamp, phải quyết định biên lấy lại, tie-break, vùng chồng lấn và cách chống lặp. Ví dụ giữ điều kiện `ChangedAt > last_seen` mà hai phiên R02 cùng `.100Z` có thể bỏ E106 sau khi đã chốt E102. Không chữa bằng cách tự tăng timestamp của E106: cần giữ semantics nguồn hoặc dùng đường tải khác phù hợp.

Riêng [Watermarks trong SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/890897f00a4944c7a6f90d3816a8d4c6.html) mô tả checkpoint cho transformation flow dùng delta, với biên thời gian của sản phẩm. Không suy rằng đó chính là thời điểm nghiệp vụ SAP hay một cột source commit đã được bảo đảm. Reset checkpoint cũng không tự sửa khóa đã mất ở đích.

### 4.4. Có primary key chưa chứng minh delta hoạt động đúng

Trong [ma trận source/target replication flow của SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html), tổ hợp nguồn và đích phải cùng hỗ trợ load type; CDS/ODP không có primary key chỉ được Initial Only. Từ đó không được đảo mệnh đề thành “có primary key là chắc chắn dùng được mọi delta”.

Sau metadata, vẫn cần thử insert, update không đổi tiền, delete nếu thuộc phạm vi, replay và reset đúng quy trình. Nếu nguồn không cung cấp cơ chế thay đổi đáp ứng yêu cầu, ghi hạn chế và chọn chiến lược snapshot/đối chiếu hoặc nguồn được hỗ trợ khác. Không giả lập delta bằng ngày ghi sổ rồi khẳng định đã đầy đủ.

### 4.5. Delta capture tại đích khác đồng hồ nguồn

[SAP: Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html) mô tả cột Change Date/Change Type, yêu cầu key và cách tiêu thụ active records. Các cột delta capture không được đặt làm key; bộ mã còn phụ thuộc ứng dụng/nguồn.

Không đổi tên một thời điểm ghi ở local table thành `SAPCommitAt` nếu chưa có mapping chứng minh. Bảng hiện trạng hoặc delta capture nội bộ cũng không mặc nhiên là nhật ký đầy đủ của mọi phiên bản trung gian ở nguồn. Đặc biệt, tài liệu phân biệt cột nội bộ với cách data product BDC cung cấp thay đổi; không mặc định consumer BDC sẽ nhận nguyên các cột nội bộ ấy.

Thiết kế bàn giao phải nêu **giao diện được hỗ trợ** mà consumer sẽ dùng. Bản SAP-docs hiện hành lưu ý đối tượng delta nội bộ có thể thay đổi không tương thích; chia sẻ delta ra ngoài cần đi theo tuyến được hỗ trợ như external delta replication thuộc Premium Outbound Integration hoặc data product với giao diện CDF tương ứng. Không suy rằng các lựa chọn đó cấp quyền truy vấn vật lý bảng/cột nội bộ; phải kiểm chứng điều kiện của đúng tuyến, không tự tái dựng protocol bằng Change Date/Change Type.

## 5. Mapping và kiểu dữ liệu phải bảo toàn ý nghĩa

### 5.1. Một mapping đủ dùng

Bảng sau là thiết kế cho fixture, không phải bản đồ tên field SAP cụ thể:

| Cột nguồn/envelope logic | Đích logic | Quy tắc bảo toàn | Kiểm thử tối thiểu |
| --- | --- | --- | --- |
| SourceSystem | SourceSystem | ID ổn định theo namespace | SYS-A không đè SYS-B |
| SourceClient | SourceClient | Chuỗi 3 ký tự trong contract mẫu | 100 và 200 là hai phạm vi |
| Ledger, CompanyCode | Cùng tên | Không lấy text thay code | 0L/2L và 1000/2000 không đè |
| FiscalYear | FiscalYear | Giữ năm nguồn theo hạt | R01/R03 cùng tồn tại |
| DocumentNo, ItemNo | Cùng tên | Chuỗi, không mất số 0 đầu | 0000000100 và 001 đọc lại nguyên |
| OpenAmount, Currency | Cặp measure–unit | Decimal có scale, dấu giữ nguyên | -20/-25 không bị chuyển trị tuyệt đối |
| CustomerGroup | CustomerGroup | Cập nhật cả khi amount không đổi | R02 G1→G2→G3 |
| ChangeKind, ImageKind | Envelope xử lý | Bảng nghĩa theo tuyến | DELETE key-only không bị lọc mất |
| SourceVersion | AppliedVersion / log | Chỉ so trong K/G1 của ví dụ | v10 không thắng v12 vì đến muộn |
| EventId, Generation | Log sự kiện | Danh tính ổn định khi retry | E101 lặp không đổi tiền |
| IngestedAt, RunId | Log vận hành | Không gắn nghĩa nghiệp vụ mới | Đổi run không thêm bản current |

Với partial image, thêm phân biệt **field vắng mặt** với **field có NULL**. Trong JSON chẳng hạn, `{}` không thể tùy tiện hiểu là lệnh xóa mọi giá trị; nhưng `{"CustomerGroup": null}` cũng không được âm thầm hiểu là “giữ giá trị cũ” nếu contract quy định NULL là thay đổi thật. Fixture dùng full image để không trộn hai cơ chế trong phép tính.

### 5.2. Chuẩn hóa khóa không được phá khả năng phân biệt

Có thể cần ánh xạ kiểu giữa nguồn và đích, nhưng mỗi phép chuẩn hóa phải có kiểm thử va chạm:

- Không cast DocumentNo thành integer nếu số 0 đầu là thành phần biểu diễn chuẩn cần truy về nguồn.
- Không cắt ItemNo còn hai ký tự để vừa cột cũ.
- Không tự gộp chữ hoa/thường hoặc xóa khoảng trắng nếu chưa biết domain nguồn xem chúng có tương đương.
- Không nối khóa bằng dấu phân cách có thể xuất hiện trong giá trị mà không có quy tắc mã hóa.
- Nếu dùng hash làm khóa thay thế, giữ mapping tới bộ khóa gốc và có kiểm soát va chạm/lỗi mapping; hash không chữa thiếu thành phần K.

Ví dụ `AB|C` + `D` và `AB` + `C|D` có thể tạo chuỗi nối giống nhau nếu chỉ chèn `|`. Dùng tuple có schema/length hoặc encoding rõ ràng thay vì một phép nối không có hợp đồng.

### 5.3. Không đặt thuộc tính biến động vào khóa hiện trạng

Nếu thêm CustomerGroup vào K, E102/E106 dễ thành hai hoặc ba dòng thay vì cập nhật R02. Nếu thêm SourceChangedAt, mỗi bản ảnh tạo khóa mới. Nếu thêm Amount, thay tiền cũng thành một dòng khác.

Trường hợp nghiệp vụ thật sự cần lịch sử theo hiệu lực, thiết kế K nghiệp vụ cùng khóa phiên bản, khoảng hiệu lực và quy tắc đóng phiên cũ. Không gọi bảng lịch sử đó là current rồi để dashboard SUM toàn bộ phiên.

Một view tổng hợp theo Group có hạt khác: thay nhóm R02 đòi hỏi giảm nhóm cũ và tăng nhóm mới hoặc tái tính từ current đúng. Không chỉ ghi 60 vào G3 mà bỏ quên 60 từng có ở G1/G2. Đây là lý do giữ lineage của thay đổi trước khi tổng hợp.

### 5.4. Schema đổi phải được quản trị như thay đổi contract

Thêm một cột mô tả khác với đổi khóa, đổi type amount hay đổi nghĩa record mode. Đổi type đủ làm mất độ chính xác cũng có thể khiến payload cũ không còn so được với payload mới.

[SAP: Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html) nêu các điều kiện và xử lý riêng cho thay đổi tương thích/không tương thích. Không suy mọi nguồn/đích tự lan truyền schema giống nhau.

Trong hồ sơ học tập, một thay đổi K sang bỏ Ledger là thay đổi hạt, không phải thao tác “dọn cột”. Trước khi triển khai cần chỉ rõ migration, backfill, đối chiếu tập, rollback và ảnh hưởng snapshot cũ. Đổi generation hoặc tái khởi tạo phải có mapping ranh giới; không so SourceVersion thuộc hai vòng đăng ký khác nhau như một dãy liên tục nếu nguồn không cam kết.

## 6. Quy trình thực hành lựa chọn trường và kiểm chứng

### 6.1. Quy trình tám bước

1. Ghi nguồn edition/release/object, interface, consumer, load type và scope. Tách bằng chứng tài liệu với khả năng quan sát trong tenant.
2. Mô tả hạt bằng một câu; liệt kê K và các chiều cố định có bằng chứng.
3. Lấy bộ chứng từ có collision qua hệ thống/client/sổ/công ty/năm/dòng, thay vì chỉ chọn mười số ngẫu nhiên không trùng.
4. Lập mapping field theo các nhóm nhận diện, measure–unit, thay đổi, thời gian và vận hành. Đánh dấu cột do nguồn cung cấp, cột do đích tạo, cột hằng có căn cứ.
5. Chốt update semantics: after-image, additive delta, partial image, delete; ghi bộ mã của đúng tuyến. Không trộn bảng mã của tuyến khác.
6. Kiểm initial và từng loại thay đổi độc lập; sau đó thử replay và thứ tự đến khác nhau trong phạm vi contract.
7. Đối chiếu current, nhóm, tập khóa và snapshot tiêu thụ dưới đúng quyền. Lưu cả ca hệ thống chặn công bố.
8. Chỉ ký phạm vi đã quan sát; ghi hạn chế về xóa, thứ tự, lịch sử và retention. Có thay đổi source release/contract thì chạy lại các cổng bị ảnh hưởng.

Công việc đọc metadata phải dùng quyền được cấp. Một khoản mục không xuất hiện do user kiểm thử không được xem không phải lý do mở rộng quyền hoặc thay source bằng bảng thô ngoài phạm vi được duyệt.

### 6.2. Mã giả của bộ kiểm chứng, không phải cấu hình SAP

Mã sau chỉ diễn tả contract AR-KEY-V1. Với sản phẩm quản lý delta sẵn, hãy cấu hình và quan sát chức năng được hỗ trợ; không chạy mã này trên đối tượng nội bộ.

```text
for event in received_events:
    require event.contract == AR_KEY_V1
    require complete_non_null_key(event.K)
    require known_generation(event.generation)
    require known_kind_and_image(event)

    prior_event = event_log.lookup(event.generation, event.EventId)
    if prior_event exists:
        if canonical_content(prior_event) != canonical_content(event):
            reject_candidate("same event identity, different content")
        else:
            record_decision("replay; no business change")
        continue

    previous = applied_state_or_tombstone.lookup(event.K)
    if previous exists and event.SourceVersion < previous.SourceVersion:
        record_decision("older image; no overwrite")
        remember_event_safely(event)
        continue

    if previous exists and event.SourceVersion == previous.SourceVersion:
        if same_semantic_content(previous, event):
            record_decision("same version; no business change")
        else:
            reject_candidate("same key/version, conflicting content")
        continue

    if event.ChangeKind == DELETE:
        remove_from_active(event.K)
        retain_delete_order_evidence(event.K, event.SourceVersion)
    else:
        require full_image_valid(event)
        replace_current_by_key(event.K, event.payload)
        retain_applied_order_evidence(event.K, event.SourceVersion)

    remember_event_and_apply_result_atomically(event)

publish_only_if_scope_complete_and_controls_pass()
```

Hai điểm cần chú ý khi chuyển thành hệ thống thật:

- Nhận diện event và ghi trạng thái/đánh dấu đã xử lý phải có cơ chế nhất quán; không đánh dấu đã xong rồi mất cập nhật khi tiến trình lỗi. Khả năng giao dịch/checkpoint phụ thuộc nền tảng.
- Không giải xung đột bằng “dòng đầu tiên thắng” nếu chưa có quy tắc nguồn. Giữ snapshot đã công bố, chặn ứng viên và điều tra bằng chứng.

### 6.3. Ma trận ca thử độc lập

Mỗi hàng bắt đầu từ trạng thái nêu trong ca, không cộng chênh lệch của các ca lỗi.

| Ca | Đầu vào/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T01 | S0 với K đầy đủ | 8 active/8 K; checksum 590; R=140/3 K |
| T02 | Kiểm uniqueness với từng thành phần K bị bỏ | Bắt collision của cặp tương ứng, không deploy khóa thiếu |
| T03 | S0 rồi E101–E106 | S1 8 active/8 K, 495; R=125/4 K |
| T04 | S1 nhận lại E101 nguyên vẹn | S1 không đổi; R01 vẫn v12/110 |
| T05 | S1 nhận ảnh R01 v10 sau cùng | Không về 100; có quyết định quá cũ |
| T06 | E106 tới trước E102 từ S0, các event khác đủ | R02 cuối G3/60; S1 vẫn 495 |
| T07 | E103 key-only, amount vắng mặt | R04 ra khỏi active; không coi event sai chỉ vì thiếu amount |
| T08 | Nhận R09=-25 | Giữ K R09 active; không dùng dấu âm làm lệnh delete |
| T09 | E106 đổi nhóm, amount không đổi | R trong S1 G1=65, G3=60; không còn 60 ở G2 |
| T10 | Cùng EventId/G1 nhưng đổi amount | Xung đột; chặn ứng viên, không chọn tùy thứ tự |
| T11 | Cùng K/version22 của R02 nhưng group khác | Chặn xung đột ngữ nghĩa dù EventId khác |
| T12 | Delete đã áp dụng rồi ảnh cũ R04 v30 tới lại | Không làm R04 hoạt động trở lại; giữ bằng chứng phiên xóa |
| T13 | Reinitialize sang generation mới | Không so version khác generation tùy tiện; theo quy trình tái khởi tạo đã duyệt |
| T14 | Một trang initial lỗi nhưng các trang còn lại có tổng | Không chứng nhận snapshot đầy đủ, không xóa các khóa chưa đọc được |
| T15 | Projection bỏ K hoặc join text nhân dòng | Fail kiểm khóa/cardinality trước áp dụng current |
| T16 | Người dùng chỉ có phạm vi R export S1 | Chỉ 4 K và 125 EUR; không lộ SYS-B/client200/2L/công ty2000 |

Với T12, amount của tombstone không bắt buộc có. Điều cần là đủ K và bằng chứng thứ tự được tuyến bảo đảm. Nếu thiết kế không có khả năng ngăn bản ảnh cũ hồi sinh dòng sau xóa, phải ghi đó là thiếu sót của contract, không che bằng một khoảng thời gian chờ tùy ý.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao/hệ quả trong bài | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chỉ dùng DocumentNo làm K | Nhiều dòng và phạm vi bị đè | Khôi phục hạt/K từ nguồn; chạy collision test và backfill có kiểm soát |
| Bỏ FiscalYear vì đang xem một năm | Mở phạm vi sang năm sau làm trộn R01/R03 | Giữ khóa hoặc ràng buộc scope có version; thử dữ liệu qua năm |
| Đổi mã thành số/cắt độ dài | Mất khả năng đọc lại khóa chuẩn, có thể va chạm | Giữ domain/length phù hợp; so round-trip từng thành phần |
| Đưa ChangedAt/RunId vào current key | Mỗi phiên thành dòng tiền khác | Tách bảng current với log/history; thử lại một run phải không tăng tiền |
| Chỉ so Amount để nhận thay đổi | R02 không chuyển nhóm dù tiền đúng | So ảnh/cột thuộc contract; kiểm subtotal G1/G3 và tập K |
| Append mọi after-image | Ca sai 915 thay 495 | Dùng đúng semantics theo K/record mode của tuyến, không bù tay |
| Lấy bản nhận sau cùng thắng | Ảnh cũ R01 v10 đưa 110 về 100 | Dùng thứ tự có thẩm quyền hoặc strategy được chứng minh |
| Dedupe chỉ theo timestamp | E102/E106 bị coi cùng bản | Giữ event identity/order thích hợp; thử cùng K/cùng timestamp |
| Bỏ event amount NULL trước ChangeKind | E103 key-only bị mất | Diễn giải loại bản ghi trước validation payload tương ứng |
| Coi amount âm là delete | R08/R09 mất khỏi báo cáo | Giữ dấu nghiệp vụ; delete theo protocol, thử số âm riêng |
| Thấy dòng vắng là xóa | Initial thiếu trang/quyền gây xóa nhầm | Chỉ diff snapshot đã xác nhận đầy đủ cùng scope và quyền |
| Dùng cột delta nội bộ làm source time | Sai lineage/thứ tự khi tái tải | Ghi origin của timestamp; phân biệt đồng hồ nguồn và cục bộ |
| Dùng hash thay cho suy luận K | Hash của bộ khóa thiếu vẫn đè | Giữ mapping khóa gốc và kiểm hạt trước tối ưu |
| Thay bảng mã record mode giữa tuyến | Before/after/delete bị diễn giải sai | Mapping theo tài liệu đúng nguồn–consumer; kiểm ảnh mẫu |

## Bài thực hành

Các bài độc lập, dùng AR-KEY-V1 và fixture của bài trừ khi có thay đổi được nêu rõ. Người học phải nộp cả phép tính lẫn điều kiện chặn, không chỉ số tổng.

### Bài 1 — Chứng minh từng thành phần khóa

Từ S0, chỉ ra một cặp khác nhau ở đúng một chiều K cho mỗi chiều SourceSystem, SourceClient, Ledger, CompanyCode, FiscalYear và ItemNo. Nếu đích bỏ SourceClient, đọc R01 trước R07 và dùng last-write-wins theo khóa bị rút gọn, hãy tính số dòng cuối và checksum toàn fixture. Các dòng còn lại giữ thứ tự không gây collision thêm. Vì sao chỉ sửa nhãn client ở dashboard không phục hồi được dòng đã mất?

### Bài 2 — Ảnh sau và phát lại

Từ S0, chỉ áp E101 rồi E105 của R01; chưa áp các event khác. Tính amount R01, checksum toàn bộ và báo cáo R. Sau đó nhận lại E101. Hãy nêu kết quả đúng và kết quả nếu dùng “nhận sau thắng” mà không kiểm version. Không cộng E101 như một delta tiền.

### Bài 3 — Tổng không đổi nhưng nhóm sai

Ở S1 chuẩn, giả sử pipeline bỏ E106 vì nó cùng timestamp với E102 và amount đều là 60. Các event khác đúng. Tính tổng thuần toàn fixture, tổng R và subtotal theo Group của R. Nêu bằng chứng khiến ca này phải FAIL dù tổng chính không đổi.

### Bài 4 — Xóa và số âm

Hai triển khai độc lập cùng xuất phát S0 và nhận đủ E101–E106:

- A bỏ E103 vì payload không có amount, các event khác đúng.
- B áp delete đúng nhưng loại mọi khoản mục amount âm khỏi tập active sau khi xử lý.

Tính số active và checksum toàn fixture của A/B; tính báo cáo R của mỗi triển khai. Nêu cách sửa không làm thay đổi số liệu nguồn và viết một điều kiện nghiệm thu riêng cho key-only delete.

### Bài 5 — Chọn cột và ranh giới công bố

Nhóm đích đề nghị chỉ giữ DocumentNo, ItemNo, Amount và LoadedAt; GeneratedUuid mới được tạo ở mỗi lần nhận. Hãy lập bộ trường logic tối thiểu cho current, log xử lý và manifest theo bài. Chỉ ra ít nhất bốn câu hỏi không thể giải bằng bộ cột đề nghị. Nếu một event mang cùng K/version với R02 v22 nhưng group G9 khác G3, đề xuất hành vi công bố và bằng chứng cần giữ.

### Bài 6 — Lịch sử hay hiện trạng?

Sau S1, đội báo cáo muốn xem lại S0=140 EUR của phạm vi R. Current chỉ có S1=125 và một cột LoadedAt cuối. Hãy giải thích vì sao một timestamp cuối không tái tạo được S0. Đề xuất hai phương án lưu trữ có thể phục vụ yêu cầu, kèm khóa/phạm vi và một kiểm thử replay. Không giả định Delta Capture của bất kỳ sản phẩm nào mặc nhiên giữ đầy đủ mọi phiên trung gian để phục vụ truy vấn lịch sử.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** So R01 lần lượt với R05, R07, R06, R04, R03 và R02. Bỏ SourceClient làm R01/R07 chung khóa rút gọn; R07 tới sau thay R01, còn R07 chỉ tồn tại một lần. Có 7 active, checksum `590 - 100 = 490 EUR`. Một báo cáo không thể lấy nhãn client để khôi phục payload 100 đã bị đè; cần sửa K rồi phục hồi từ nguồn/snapshot hợp lệ, kiểm lại tập và quyền.

**Bài 2.** R01 cuối 110, checksum `590 - 100 + 110 = 600`, R=`110+60-20=150 EUR` với ba K. E101 lặp không đổi kết quả. Nếu ảnh version11 tới sau thắng tùy tiện, R01 thành120, checksum610 và R160. Đây là một ca riêng chưa áp E103/E104/E106, nên không lấy tổng S1=495 hay125 để trả lời.

**Bài 3.** Tổng toàn fixture vẫn495, R vẫn125. R01/R08/R09 ở G1 tổng65; R02 sai ở G2=60, G3=0. Chuẩn phải G3=60, G2=0. So `K(R02), AppliedVersion, CustomerGroup` và log bỏ event sẽ chỉ ra lỗi; cần nhận hai event khác version theo contract dù timestamp trùng. Sai nhóm là FAIL chứ không phải sai số làm tròn.

**Bài 4.** A giữ thừa R04=80: 9 active, checksum575; R vẫn125 vì R04 ngoài công ty1000. B chỉ còn sáu dòng dương của S1: 6 active, checksum540; R chỉ R01/R02, 170 EUR và hai K. Sửa A bằng xử lý envelope delete trước yêu cầu amount của ảnh đầy đủ; sửa B bằng giữ các khoản mục âm hợp lệ, không dùng dấu làm operation. GWT mẫu: Given R04 tồn tại ở S0 và E103 có đủ K/version31 nhưng không có amount, When consumer áp delete, Then R04 không có trong active/export phù hợp quyền, có dấu vết xử lý xóa và ảnh v30 tới sau không hồi sinh nó.

**Bài 5.** Current cần K đầy đủ theo scope, payload measure–currency/thuộc tính cần dùng và liên kết đến version được chấp nhận hoặc bằng chứng tương đương. Log cần event identity, generation/phạm vi, kind/image, source order nếu có, nhận lúc nào/run nào, kết quả áp dụng và tham chiếu payload được phép lưu. Manifest giữ contract version, source scope, initial/delta boundary được chứng minh, snapshot, controls và trạng thái đầy đủ. Bốn thiếu sót dễ thấy: trùng công ty/năm/hệ thống; phân biệt replay; key-only delete; thứ tự cũ/mới; cập nhật nhóm không đổi tiền; truy đúng snapshot. GeneratedUuid mới không giải được danh tính sự kiện. K/version22 khác group là xung đột: chặn ứng viên, giữ S1 đã công bố, giữ cả bằng chứng có kiểm soát và điều tra source/mapping; không chọn G9 chỉ vì tới sau.

**Bài 6.** Timestamp cuối không chứa payload cũ, tập R04/R09, version và mapping của S0; không suy ngược được trạng thái trước từ tổng125. Phương án một là snapshot bất biến S0/S1 kèm manifest, khóa logic `(SnapshotId,K)` và chỉ tiêu đọc đúng snapshot. Phương án hai là lịch sử thay đổi đủ tái dựng, có baseline nhất quán, order/image/delete và phiên contract; materialize current riêng. Hai phương án phải giữ phạm vi quyền và retention. Kiểm thử: Given S0 đã công bố140/3 K, When nạp S1 rồi replay E101–E106 và mở lại S0, Then vẫn140 với R01/R02/R08 đúng payload cũ; S1 vẫn125/4 K, không cộng các snapshot với nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa primary được khai báo ở đích chưa chứng minh hạt nguồn đúng?
2. Hai event cùng K và timestamp có nhất thiết là trùng không?
3. Khi nào một field không xuất hiện khác với một field có giá trị NULL?
4. Vì sao operation xóa và amount âm phải được kiểm thử độc lập?
5. Nếu current lưu đúng495 nhưng R02 vẫnG2, đã đạt chưa?
6. SourceChangedAt, local Change Date và IngestedAt có mặc nhiên đồng nghĩa không?
7. Khi đổi generation, có thể lấy version lớn nhất của tất cả các vòng đăng ký không?
8. Một snapshot initial thiếu trang có được dùng để xóa các khóa không xuất hiện không?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Có thể đã mất cột trước projection hoặc join nhân hạt; khai báo key không khôi phục lineage/hạt. Cần metadata và collision/cardinality test.
2. Không; R02 v21/v22 cùng `.100Z` nhưng đổi nhóm. Cần identity/order theo contract, không chỉ timestamp.
3. Khi protocol phân biệt partial image và lệnh đặt giá trị NULL. Không tự gán một nghĩa cho mọi nguồn.
4. Delete thay tập active theo K; amount âm là giá trị của dòng nghiệp vụ có thể vẫn active. R04 và R09 minh họa hai tác động khác nhau.
5. Chưa. Tổng đúng nhưng phân loại sai, AppliedVersion/thuộc tính chưa bảo toàn; subtotal G3 phải60.
6. Không. Cần ghi nguồn tạo, múi giờ, precision và sự kiện kích hoạt của từng trường; không đổi nhãn để tạo cam kết không tồn tại.
7. Không nếu contract không bảo đảm so sánh liên vòng. Reinitialize có thể đổi phạm vi/vị trí; cần ranh giới và quy trình phục hồi được kiểm chứng.
8. Không. Thiếu trang không phải snapshot đầy đủ; chặn công bố/diff-delete, xử lý lỗi và đọc lại theo tuyến được hỗ trợ.

</details>

## Checklist nghiệm thu mapping khóa và cột thay đổi

- [ ] Nguồn, edition/release, interface, consumer và load type được ghi đúng phạm vi.
- [ ] Hạt một dòng được viết rõ; K có bằng chứng từ metadata và dữ liệu va chạm.
- [ ] Mọi chiều bị cố định ngoài payload có scope/manifest, không phải giá trị tự đoán.
- [ ] Kiểu, length, số 0 đầu và cách mã hóa tuple được bảo toàn qua mapping.
- [ ] Projection, join và aggregate không âm thầm làm mất hoặc nhân K.
- [ ] Current key không chứa RunId, timestamp hay thuộc tính biến động chỉ để tránh trùng.
- [ ] Amount–Currency/Quantity–Unit và dấu được giữ đúng nghĩa.
- [ ] Operation, image, thứ tự và danh tính replay được xác minh cho đúng tuyến.
- [ ] Cập nhật không đổi amount vẫn truyền đúng thuộc tính và subtotal.
- [ ] Key-only delete, dòng âm và ảnh cũ sau delete có ca riêng.
- [ ] Cùng timestamp, replay, xung đột cùng version và reset generation có kết quả kỳ vọng.
- [ ] Initial/delta được đối chiếu bằng active count, K, payload, nhóm, tổng dương/âm/thuần.
- [ ] Snapshot thiếu trang hoặc thiếu bằng chứng không bị công bố như đầy đủ.
- [ ] Trường kỹ thuật và payload được lưu/tiêu thụ đúng quyền, mục đích và retention.
- [ ] Lịch sử cần tái tạo được thiết kế riêng, không suy từ timestamp cuối hay đối tượng nội bộ.
- [ ] Kết luận tách kiểm chứng fixture với quan sát SAP runtime thực tế.

## Tài liệu tham khảo

Các nguồn sau xác minh các điểm sản phẩm riêng lẻ; chọn đúng version/edition và đường kết nối trước khi triển khai. Contract AR-KEY-V1, các Rxx/Exxx, thuật toán kiểm chứng và toàn bộ số liệu là thiết kế học tập của bài, không phải dữ liệu mẫu hay bảo đảm giao thức chung của SAP.

1. [SAP Help — Loading and Replicating Data from ABAP CDS Views](https://help.sap.com/docs/SAP_LANDSCAPE_TRANSFORMATION_REPLICATION_SERVER_FOR_SAP_S4HANA/6c1517d53535498181a2c12d31d1b54a/369eff37c3144f5b894d84d8dc7ff645.html): quan hệ giữa CDC và mapping khóa nền/view trong phạm vi tài liệu.
2. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): tương thích load type và giới hạn nguồn CDS/ODP không có primary key.
3. [SAP Help — Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html): các ngữ nghĩa bản ảnh cần phân biệt khi tích hợp extractor.
4. [SAP Help — Remote Subscription of Type UPSERT, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/a9f926ea021d49da826bdb68537cf6c8.html): khóa và ánh xạ change/record mode trong tuyến được mô tả.
5. [SAP Help — Remote Subscription of Type INSERT, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/6219dc9683684ad6804a59ae118b3a79.html): cách tiêu thụ ảnh thay đổi khác loại UPSERT; không dùng chung giả định tùy tiện.
6. [SAP Help — Apache Kafka Targets for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6df55db4028842c1b1866e709ffef456.html): envelope CDC theo tuyến và thông điệp xóa có thể chỉ giữ khóa.
7. [SAP Help — Watermarks](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/890897f00a4944c7a6f90d3816a8d4c6.html): watermark ở transformation flow, không đồng nhất với ngày nghiệp vụ.
8. [SAP Help — Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html): key, cột delta capture, active records và phạm vi tiêu thụ. Có [bản tài liệu chính thức trên SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md).
9. [SAP Help — Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html): điều kiện và giới hạn khi thay đổi cấu trúc replication object/target.
