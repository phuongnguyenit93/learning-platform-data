# Chốt khóa nghiệp vụ và chiến lược lưu dấu vết nguồn

> **Trọng tâm bài học:** Chốt grain và khóa nghiệp vụ đủ namespace trước khi chọn cơ chế cập nhật BW/4HANA, đồng thời thiết kế đường chứng minh từ dòng báo cáo về đúng phiên bản nguồn. **Nguyên tắc cốt lõi:** Tách danh tính nghiệp vụ, phiên bản nguồn, lần nhận và tọa độ BW; không dùng tổng tiền đúng hoặc request thành công để thay thế kiểm tra tập khóa và bằng chứng đóng góp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt khóa nghiệp vụ K, phiên bản K/rev, snapshot, receipt và khóa nhóm báo cáo bằng các phản ví dụ va chạm.
- Thiết kế hợp đồng grain giữ nguyên namespace, số không đầu, vai trò tiền và quy tắc chuẩn hóa có phiên bản.
- Tính và giải thích riêng số lần nhận, số phiên bản, số đối tượng hiện hành và tổng tiền theo currency/scale.
- Kiểm chứng overwrite, full-scope replacement và replay bằng oracle giả lập, kể cả xung đột phiên bản và dữ liệu đến muộn.
- Thiết kế liên kết đóng góp nhiều đầu vào để truy ngược một dòng tổng và đánh giá ảnh hưởng từ một phiên bản nguồn.
- Xác định bằng chứng cần bổ sung từ SAP thật, quyền drill-through và điều kiện lưu/xóa được phê duyệt trước khi dùng thiết kế ngoài fixture.

Một báo cáo BW/4HANA có thể giữ đúng tổng tiền hôm nay nhưng vẫn sai: hai chứng từ khác nhau đã bị gộp, một dòng số không biến mất, hoặc không ai chứng minh được phiên bản nguồn nào tạo ra con số đó. Ngược lại, một kho lưu đủ request cũng chưa chắc phân biệt được việc nhận lại cùng dữ liệu với một nghiệp vụ phát sinh mới.

Bài này đặt ra hợp đồng nhận diện và bằng chứng cho một luồng chứng từ SAP đi qua BW/4HANA. Trọng tâm là quyết định trước khi xây dựng: một dòng đại diện cho điều gì, khi nào được ghi đè, khi nào phải giữ cả hai dòng, và bằng chứng nào còn đủ sau biến đổi, tổng hợp hoặc chạy lại. Dữ liệu và nhãn kỹ thuật trong phần thực hành hoàn toàn giả lập. Không có kết nối SAP, truy vấn bảng hệ thống, cấu hình ADSO/DTP hay thao tác tải dữ liệu thật.

## 1. Bắt đầu bằng câu hỏi “cùng một cái gì?”

“Trùng dữ liệu” không có nghĩa nếu chưa chỉ rõ tầng nhận diện. Cùng một dòng chứng từ có thể được nhìn thấy trong hai ảnh chụp nguồn, được tải qua hai lần thử, rồi đóng góp vào một dòng báo cáo tổng hợp.

| Câu hỏi | Định danh cần dùng | Không thể thay bằng |
|---|---|---|
| Đây có phải cùng đối tượng nghiệp vụ? | Khóa nghiệp vụ theo grain đã chốt | Số request |
| Đây có phải cùng phiên bản nội dung nguồn? | Khóa nghiệp vụ + phiên bản nguồn có hợp đồng | Thời gian BW nhận dữ liệu |
| Đây có phải cùng tập trạng thái tại một lát cắt? | Phạm vi + mã lát cắt nguồn | Mã gói |
| Đây có phải cùng lần quan sát/nhận dữ liệu? | Mã lần thử + vị trí nhận có phạm vi | Khóa chứng từ |
| Đây có phải cùng bản ghi kỹ thuật trong BW? | Đối tượng, tầng, request/run và tọa độ bản ghi phù hợp | Một số record đứng riêng |
| Đây có phải cùng dòng báo cáo? | Khóa nhóm + phiên bản quy tắc + lát cắt báo cáo | Một chứng từ đại diện |

Ví dụ, chứng từ `0000000710`, dòng `001`, trong công ty C100 và C200 là hai đối tượng khác nhau trong hợp đồng bài này. Dòng C100 thay số tiền từ 100.000 thành 125.000 là cùng đối tượng nhưng khác phiên bản. Gửi lại toàn bộ ảnh chụp chứa 125.000 không tạo ra thêm một nghiệp vụ 125.000.

Có ba phép đếm không được đánh tráo:

- **Số lần nhận:** phục vụ vận hành và điều tra lần thử.
- **Số phiên bản nguồn:** phục vụ tái dựng nội dung đã thay đổi.
- **Số đối tượng hiện hành:** phục vụ báo cáo trạng thái hiện tại.

Một kết quả “36 bản ghi nhận, 14 phiên bản nguồn, 12 đối tượng hiện hành” có thể hoàn toàn đúng. Lấy một con số để nghiệm thu cả ba yêu cầu sẽ dẫn tới xóa nhầm bằng chứng hoặc nhân đôi tiền.

### Luồng quyết định nhận diện và bằng chứng

Sơ đồ là hợp đồng logic của fixture, không phải process chain hay sơ đồ bảng vật lý BW. Nhánh HOLD dừng xuất bản; việc lưu bằng chứng từ chối ở hệ thật vẫn phải theo chính sách bảo vệ và thời hạn được phép.

```mermaid
flowchart TD
  A["Chốt grain, K và hợp đồng nguồn"] --> B["Nhận snapshot, manifest và attemptId"]
  B --> C{"Đủ scope, khóa và thứ tự hợp lệ?"}
  C -->|Không| H["HOLD phạm vi và lý do"]
  C -->|Có| D{"Cut đã biết?"}
  D -->|Có| W{"Nội dung cut khớp bản đã nhận?"}
  W -->|Không| H
  W -->|Có| E["Thêm receipt cho lần quan sát"]
  E --> F["Giữ current và snapshot không đổi"]
  D -->|Không| V{"K và sourceRev không xung đột?"}
  V -->|Không| H
  V -->|Có| I["Giữ phiên bản và lịch sử được phép"]
  I --> J["Thay current toàn scope"]
  J --> K["Tạo nhóm G và bridge theo ruleVersion"]
  K --> L["Đối soát tập thành viên, tiền và bằng chứng"]
  L --> M{"Đạt tiêu chí và quyền xem?"}
  M -->|Không| H
  M -->|Có| N["Gói kết quả cùng reportCut và ruleVersion"]
```

Replay chỉ thêm quan sát vào E, không đi lại nhánh cộng đóng góp. Cửa kiểm tra cuối là yêu cầu nghiệm thu thiết kế; oracle chỉ kiểm tra tập khóa, số học và liên kết, không thực thi quyền xem hay lưu trữ bền vững.

## 2. Hợp đồng grain đi trước lựa chọn khóa ADSO

### 2.1. Viết grain thành một câu có thể kiểm tra

Trong tình huống giả lập, một dòng là:

> Một dòng chứng từ ở một hệ nguồn, client, công ty, năm tài chính và ledger xác định, biểu diễn đúng một vai trò số tiền của dòng đó.

Từ câu này suy ra khóa K gồm tám trường, theo đúng thứ tự:

```text
K = (
  sourceSystem, client, company, fiscalYear,
  ledger, document, item, amountRole
)
```

Đây là **hợp đồng riêng của fixture**, không phải khẳng định mọi CDS view, DataSource hay bảng kế toán SAP đều có khóa tám trường này. Nguồn khác có thể thêm schedule line, loại giá trị, phiên bản kế hoạch, phân bổ, hoặc cung cấp một định danh đã bao hàm một phần namespace. Chỉ bỏ trường khi đã chứng minh định danh còn lại vẫn duy nhất trong toàn bộ phạm vi và vòng đời cần giữ.

| Thành phần | Tác dụng trong fixture | Lỗi nếu bỏ |
|---|---|---|
| `sourceSystem` | Phân biệt S1 và S2 | Gộp chứng từ hai hệ |
| `client` | Phân biệt client 100 và 200 | Gộp hai namespace |
| `company` | Phân biệt C100, C200, U100 | Ghi đè chéo công ty |
| `fiscalYear` | Phân biệt năm 2025 và 2026 | Chứng từ tái sử dụng số bị gộp |
| `ledger` | Phân biệt 0L và 2L | Gộp góc nhìn sổ |
| `document` | Số chứng từ giữ dạng chuỗi | Mất số không đầu nếu ép số |
| `item` | Dòng chi tiết | Gộp các dòng cùng chứng từ |
| `amountRole` | Vai trò tiền, ở đây chỉ có DOC | Gộp hai loại số tiền khi mở rộng |

`currency` và `scale` là thuộc tính đo lường phải lưu cùng giá trị. Trong fixture, một K tại một phiên bản chỉ có một đồng tiền và thang đo của vai trò DOC. Nếu dữ liệu thật có nhiều đồng tiền đồng thời cho cùng vai trò và K, hợp đồng này không đủ: phải thay grain hoặc thêm chiều phân biệt trước khi tải. Không chữa bằng `DISTINCT`.

### 2.2. Đừng làm khóa “trông có vẻ đúng”

Khóa chỉ gồm `document + item` ngắn, dễ đọc và sai trong fixture. Khóa có thêm `amountMinor` cũng sai: một lần điều chỉnh tiền sẽ tạo đối tượng mới, khiến trạng thái cũ không được thay thế. Thêm request vào khóa nghiệp vụ làm mỗi lần chạy lại trở thành một dòng mới.

Ngược lại, thêm quá nhiều thuộc tính có thể biến mọi thay đổi mô tả thành dòng mới. Tên khách hàng, diễn giải và trạng thái duyệt thường là dữ liệu của đối tượng, không tự nhiên trở thành danh tính của đối tượng. Quyết định phụ thuộc grain, không phụ thuộc trường có sẵn trong màn hình chọn khóa.

Trước khi chốt, cần viết được ít nhất hai phản ví dụ:

1. Hai dòng khác nghiệp vụ nhưng giống ứng viên khóa: khóa thiếu chiều nào?
2. Hai phiên bản cùng nghiệp vụ nhưng khác ứng viên khóa: khóa chứa nhầm thuộc tính thay đổi nào?

Phép kiểm tra duy nhất trên một file nhỏ chưa đủ chứng minh khóa đúng. Một file chỉ có một công ty sẽ không phát hiện lỗi thiếu công ty. Fixture ở bài này cố ý có các dòng va chạm để kiểm tra lập luận.

### 2.3. Chuẩn hóa phải có hợp đồng và có thể giải thích

Đọc `"001"` thành `1` rồi ghi lại `"1"` không phải thao tác vô hại nếu định dạng chuỗi là một phần hợp đồng. Cũng không tự động trim, đổi hoa/thường hoặc chuyển alias nguồn khi chưa biết quy tắc nghiệp vụ.

Thiết kế nên tách:

- Giá trị nguồn nguyên bản được phép giữ.
- Giá trị chuẩn hóa dùng để nối.
- Phiên bản ánh xạ và lý do áp dụng.
- Kết quả kiểm tra thiếu trường, chiều dài và miền giá trị.

Nối chuỗi bằng dấu `|` có thể va chạm nếu một thành phần chứa chính dấu ấy. Trong oracle, khóa được mã hóa bằng mảng JSON có thứ tự và từ chối thành phần rỗng. Đây là cách mã hóa của bài tập, không phải định dạng khóa nội bộ BW. Trong triển khai thật, kiểu dữ liệu, mã hóa ký tự và quy tắc null cũng phải được đặc tả.

## 3. Đặt khóa nghiệp vụ cạnh khóa kỹ thuật BW/4HANA

Ở Standard DataStore Object, bảng active data có semantic key do người mô hình hóa xác định. Dữ liệu vào inbound trước khi được xử lý khi activation; change log ghi nhận thay đổi để phục vụ luồng delta. Khóa kỹ thuật của change log gắn với request, data package và record number. Đối với key figure, hành vi cập nhật có thể là Overwrite, Add hoặc Not Update; các lựa chọn đó không tương đương nhau. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Không lấy mô tả này áp dụng nguyên xi cho mọi kiểu ADSO. Đặc tính mô hình quyết định bảng/tầng được đọc và cách xử lý. Bài này dùng mô hình Standard ADSO để giải thích sự khác biệt giữa **đối tượng nghiệp vụ** và **vị trí xử lý kỹ thuật**, không cung cấp cấu hình cho một hệ thống cụ thể.

BW/4HANA dùng quản lý request RSPM dựa trên Request TSN, gắn với `0REQTSN`, thay vì sao chép nguyên cách hiểu request ID của BW cổ điển. Tài liệu SAP cũng phân biệt khóa kỹ thuật ở inbound/change log và semantic key ở active data. Không thiết kế ứng dụng đọc trực tiếp ba bảng vật lý ADSO như một giao diện tích hợp được hỗ trợ. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Trong hợp đồng bằng chứng, lưu tọa độ BW như thông tin **có phạm vi**:

```text
BW observation reference
  BW system / object / processing stage
  DTP or relevant flow reference
  request TSN and applicable run reference
  package / record coordinate when available at that stage
  observation time / status evidence reference
```

Không phải mọi màn hình hay runtime đều cung cấp tất cả các trường trên theo cùng cách. Khi trường không có, ghi “không thu thập tại tầng này” cùng phương án truy vết thay thế, không tự chế một số để lấp ô.

### 3.1. Bốn điều không được suy ra từ một request

1. **Cùng request không có nghĩa cùng nghiệp vụ.** Một request có thể chứa nhiều chứng từ.
2. **Khác request không có nghĩa nghiệp vụ mới.** Có thể đang tải lại cùng ảnh chụp.
3. **Request mới hơn không chứng minh nội dung nguồn mới hơn.** Dữ liệu cũ có thể đến muộn.
4. **Một tọa độ record không theo nguyên vẹn qua mọi phép biến đổi.** Một đầu ra có thể xuất phát từ nhiều dòng đầu vào.

Đổi thứ tự gói hoặc chia lại gói có thể làm tọa độ nhận thay đổi. Không dùng record number đứng riêng làm “khóa nguồn”, cũng không nối source record number với target record number chỉ vì hai số bằng nhau.

### 3.2. Sửa lỗi request khác với sửa nội dung nguồn

Tài liệu DTP Monitor nêu rằng khi repair request, hệ thống tạo run ID mới và thử lại gói có lỗi. Điều này là lý do phải phân biệt lần thực thi với danh tính nghiệp vụ; không phải bằng chứng rằng nghiệp vụ đã phát sinh thêm. [SAP Help: Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html)

Một biên bản điều tra vì vậy nên nói rõ “cùng lát cắt, lần thử khác” hoặc “nguồn có phiên bản mới”, thay vì chỉ ghi “đã chạy lại request”. Nếu nguồn đã thay đổi giữa hai lần thử, cần bảo toàn quan hệ với nội dung thực nhận, không ép cả hai lần về một nhãn lát cắt cũ.

## 4. Chốt ý nghĩa cập nhật trước khi chốt cách chống trùng

### 4.1. After-image không phải delta số học

Trong ví dụ, A phiên bản 1 có 100.000 VND, phiên bản 2 có 125.000 VND. Giá trị 125.000 là trạng thái đầy đủ của dòng tại phiên bản mới, không phải khoản phát sinh cần cộng vào 100.000. Nếu hợp đồng đích là trạng thái hiện tại, kết quả A phải bằng 125.000, không phải 225.000.

SAP phân biệt các đặc tính delta và cách cập nhật phù hợp; nguồn chỉ gửi after-image cần được xử lý theo ngữ nghĩa overwrite thích hợp, không mặc định cộng. Cần xác nhận đặc tính DataSource và record mode thực tế trước khi thiết kế luồng. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Bảng quyết định của bài tập:

| Tình huống | Nhận diện | Đích hiện tại | Bằng chứng cần giữ |
|---|---|---|---|
| Nhận lại cùng snapshot | Cùng scope/cut và cùng nội dung | Không nhân đôi | Lần nhận mới liên kết snapshot cũ |
| Cùng K, phiên bản mới hợp lệ | Nội dung after-image mới | Thay trạng thái của K | Cả phiên bản cũ và mới nếu cần tái dựng |
| Khác K, cùng số tiền | Hai nghiệp vụ | Giữ cả hai | Liên kết từng dòng |
| Cùng K và phiên bản, khác payload | Xung đột nội dung | HOLD, không chọn theo thứ tự đến | Hai payload và quyết định xử lý theo chính sách |
| Chứng từ đảo có K riêng | Nghiệp vụ khác, có tham chiếu | Giữ cả gốc và đảo | Quan hệ đảo và dấu tiền |
| Dòng vắng trong full snapshot hoàn chỉnh | Không còn thuộc trạng thái lát cắt đó | Bỏ khỏi current của scope | Snapshot trước và bằng chứng phạm vi đầy đủ |
| Dòng vắng trong delta hoặc full chưa hoàn chỉnh | Chưa đủ kết luận | Không suy ra xóa | Chờ xác nhận hợp đồng/tính đầy đủ |

Các mục “giữ phiên bản” là thiết kế bằng chứng của bài học. Chúng không khẳng định active data tự giữ mọi nội dung cũ hoặc mọi hệ đều có chính sách lưu trữ giống nhau.

### 4.2. Full snapshot cần ranh giới thay thế

“FULL” phải trả lời đủ: đầy đủ **phạm vi nào**, tại **lát cắt nào**, có **bộ lọc nào**, và có **dòng bị loại/lỗi nào**. Không được suy ra dòng đã bị xóa ở nguồn chỉ vì nó không nằm trong một gói, một trang hoặc một tải còn thiếu.

Tài liệu Standard DataStore Object mô tả thuộc tính Snapshot Support cho nguồn chỉ cung cấp tập hiện tại dạng FULL, và cảnh báo cần chứa đủ mọi record trong mỗi lần tải. Tài liệu cũng gắn khả năng rollback request đã activation với Write Change Log. Đây là các đặc tính phải kiểm tra theo phiên bản và mô hình thật, không phải chỉ thị bật chúng trong bài. [SAP Help: Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

Oracle bên dưới mô phỏng **thay toàn bộ trạng thái một scope trong bộ nhớ** sau khi kiểm tra toàn bộ đầu vào. Nó không mô phỏng activation, record mode, change log hay Snapshot Support của SAP. Việc phân biệt hai thứ giúp người học chứng minh hợp đồng nghiệp vụ trước, rồi mới chọn cơ chế sản phẩm phù hợp.

### 4.3. Không dùng “last writer wins” thay cho phiên bản

Giờ nhận dữ liệu phản ánh thời điểm một hệ trung gian quan sát, không tự chứng minh thứ tự nghiệp vụ. Một payload cũ đến sau có thể ghi đè phiên bản đúng nếu quy tắc chỉ là “bản đến cuối thắng”.

Trong fixture, `cutSeq` là thứ tự lát cắt được hợp đồng nguồn giả lập bảo đảm. Nó không phải TSN của BW và không được suy ra từ chuỗi mã request. `sourceRev` là phiên bản nội dung theo K; số phiên bản của A không so sánh với số phiên bản của B. Hai trường có vai trò khác nhau:

- `cutSeq` quyết định lát cắt toàn scope có được xuất bản sau lát cắt hiện tại hay không.
- `sourceRev` cùng K nhận diện một phiên bản payload để phát hiện xung đột.
- Quy tắc toàn vẹn bổ sung yêu cầu phiên bản của cùng K không giảm giữa hai snapshot được chấp nhận.

Nếu nguồn thật không có phiên bản hoặc thứ tự có bảo đảm, cần hợp đồng lát cắt nhất quán và quy tắc giải quyết dữ liệu muộn phù hợp. Không thay sự thiếu bảo đảm đó bằng thời gian máy nhận.

## 5. Bộ dữ liệu giả lập để phản bác các khóa sai

### 5.1. Phạm vi và đơn vị

`scopeId = DEMO-FULL-01` bao gồm đúng các hệ/client/công ty/năm/ledger trong bộ dữ liệu dưới đây. Đây là một scope cố định phục vụ học tập, không phải quyền truy cập thật. Có hai snapshot đầy đủ, mỗi snapshot 12 dòng, không có dòng lỗi hay bị lọc. Tính đầy đủ được thiết lập bằng chính bộ đề, không được “chứng minh” chỉ bằng việc đếm được 12 dòng.

| Snapshot | `cutSeq` | Lát cắt nguồn giả lập | Cách hiểu |
|---|---:|---|---|
| CUT-0 | 10 | 2026-12-01T00:00:00Z | Trạng thái đầu |
| CUT-1 | 20 | 2026-12-02T00:00:00Z | Trạng thái mới, thay toàn scope |
| CUT-1 nhận lại | 20 | Vẫn cùng lát cắt trên | Lần nhận khác, không phải snapshot mới |

`amountMinor` là số nguyên **dạng chuỗi**, có dấu; số tiền hiển thị bằng `amountMinor / 10^scale`. VND dùng `scale=0`; USD dùng `scale=2` trong fixture. Đây là biểu diễn độc lập của bài tập, không mô tả cách lưu CURR nội bộ SAP và không áp dụng quy tắc thập phân này một cách mù quáng lên extractor thực tế.

Mọi dòng dùng `amountRole=DOC`. Các cột mã giữ nguyên chuỗi, kể cả số không đầu. Nhãn A đến M chỉ giúp đọc đề, không nằm trong khóa nghiệp vụ.

### 5.2. CUT-0: nguồn chi tiết đầy đủ

| Nhãn | Hệ | Client | Công ty | Năm | Ledger | Chứng từ | Dòng | Rev | Tiền | Scale | `amountMinor` |
|---|---|---|---|---|---|---|---|---:|---|---:|---:|
| A | S1 | 100 | C100 | 2026 | 0L | 0000000710 | 001 | 1 | VND | 0 | 100000 |
| B | S1 | 100 | C100 | 2026 | 0L | 0000000710 | 002 | 1 | VND | 0 | 25000 |
| C | S1 | 100 | C200 | 2026 | 0L | 0000000710 | 001 | 1 | VND | 0 | 80000 |
| D | S1 | 200 | C100 | 2026 | 0L | 0000000710 | 001 | 1 | VND | 0 | 7000 |
| E | S2 | 100 | C100 | 2026 | 0L | 0000000710 | 001 | 1 | VND | 0 | 11000 |
| F | S1 | 100 | C100 | 2025 | 0L | 0000000710 | 001 | 1 | VND | 0 | 9000 |
| G | S1 | 100 | C100 | 2026 | 2L | 0000000710 | 001 | 1 | VND | 0 | 12000 |
| H | S1 | 100 | C100 | 2026 | 0L | 0000000711 | 001 | 1 | VND | 0 | 0 |
| I | S1 | 100 | C100 | 2026 | 0L | 0000000712 | 001 | 1 | VND | 0 | 5000 |
| J | S1 | 100 | C100 | 2026 | 0L | 0000000713 | 001 | 1 | VND | 0 | 5000 |
| K | S1 | 100 | C100 | 2026 | 0L | 0000000714 | 001 | 1 | VND | 0 | 3000 |
| L | S1 | 100 | U100 | 2026 | 0L | 0000000710 | 001 | 1 | USD | 2 | 20000 |

Tổng kiểm soát CUT-0: 11 dòng VND = **257.000 VND**; 1 dòng USD = **200,00 USD**. Không có tổng cộng chung “257.200”, vì hai đồng tiền khác nhau và chưa có quy tắc quy đổi.

### 5.3. CUT-1: chỉ ba thay đổi, còn lại giữ nguyên

CUT-1 gồm A đến J, L và M, tức 12 dòng:

1. A giữ cùng K, `sourceRev=2`, `amountMinor="125000"`.
2. K không xuất hiện trong snapshot đầy đủ mới; nó vẫn tồn tại trong lịch sử CUT-0.
3. M là dòng mới: `document="0000000715"`, `item="001"`, `sourceRev=1`, VND, scale 0, `amountMinor="-25000"`. Các chiều namespace giống B. M có `reversalOf=K(B)`, tức tham chiếu khóa nghiệp vụ của B.

B vẫn tồn tại với +25.000; M tồn tại riêng với −25.000. Quan hệ đảo không biến M thành cùng K với B, và không có thao tác xóa B trong hợp đồng này.

Số tiền CUT-1:

```text
VND = 257000 + (125000 - 100000) - 3000 - 25000
    = 254000
USD = 20000 minor / 100 = 200,00 USD
```

Tổng giảm 3.000 nhưng bên trong đồng thời có điều chỉnh tăng 25.000, bỏ dòng 3.000 và thêm đảo −25.000. Chỉ nhìn chênh lệch tổng sẽ không giải thích được ba thay đổi này.

### 5.4. Ba lần nhận và năm con số khác nhau

Nhận CUT-0 với `ATT-0`; nhận CUT-1 với `ATT-1`; nhận lại CUT-1 nguyên vẹn với `ATT-1-REPLAY`. Mỗi lần nhận có 12 vị trí dòng, minh họa một gói giả lập số 1.

| Đại lượng sau ba lần nhận | Kỳ vọng | Vì sao |
|---|---:|---|
| Quan sát dòng theo lần nhận | 36 | 12 × 3 |
| Dòng lịch sử theo snapshot | 24 | 12 của CUT-0 + 12 của CUT-1 |
| Phiên bản nguồn khác nhau | 14 | 12 ban đầu + A rev 2 + M rev 1 |
| K khác nhau từng xuất hiện | 13 | 12 ban đầu + M |
| K hiện hành | 12 | CUT-1 bỏ K và thêm M |

Các con số lịch sử không được cộng để tính tiền hiện hành. Lưu 24 dòng snapshot nhằm tái dựng hai thời điểm, không nhằm coi chúng là 24 phát sinh độc lập.

## 6. Bằng chứng nguồn phải sống qua phép biến đổi

### 6.1. Một bộ hồ sơ tối thiểu có quan hệ rõ ràng

Bảng sau là thiết kế logic đề xuất, không phải tên bảng chuẩn SAP và không yêu cầu tạo đối tượng:

| Thành phần bằng chứng | Định danh logic | Nội dung cần giải thích |
|---|---|---|
| Hợp đồng nguồn | `sourceContractVersion` | Grain, phạm vi, phiên bản, thời gian, đơn vị, xóa/đảo |
| Snapshot manifest | `scopeId + cutId` | Bộ lọc, lát cắt, trạng thái đủ/chưa đủ, thống kê đối soát |
| Phiên bản dòng nguồn | `K + sourceRev` | Payload được phép giữ và dấu vân tay nội dung |
| Quan sát nhận | `attemptId + sourcePosition` | Nhận phiên bản nào ở đâu, khi nào, trạng thái gì |
| Quan sát BW | Tọa độ có namespace | Request/run/tầng tương ứng khi có bằng chứng |
| Quy tắc biến đổi | `ruleVersion` | Ánh xạ, loại trừ, dấu, đơn vị, lookup, điều kiện hiệu lực |
| Liên kết đóng góp | `reportRowId + inputVersionRef` | Dòng nào góp bao nhiêu vào kết quả nào |
| Gói xuất bản báo cáo | `reportCut + ruleVersion` | Tham số, kết quả kiểm soát, người/phạm vi được xem |

Manifest không chỉ là một file ghi “OK”. Cần biết ai/hệ nào xác nhận scope đầy đủ, số trang hoặc phân vùng cần có, trạng thái lỗi và bằng chứng chốt nguồn. Một dòng bị reject trước khi vào target phải có vị trí trong đối soát, không được biến mất giữa “nguồn đã nhận” và “đích đã tải”.

`sourceRev` không đủ nếu bị dùng lại cho hai payload. Hash giúp nhận ra payload khác, nhưng hash không chứng minh nguồn đã ký xác nhận hay dữ liệu là thật. Muốn chứng minh xuất xứ và chống sửa cần cơ chế xác thực, kiểm soát truy cập và lưu trữ được thiết kế riêng. `Map` trong oracle không có các thuộc tính an ninh đó.

### 6.2. Chuẩn hóa 1:1 vẫn cần lưu quy tắc

Nếu công ty nguồn `C100` được ánh xạ sang đơn vị báo cáo `VN-A`, phải giữ quan hệ với giá trị nguồn và phiên bản ánh xạ. Một tháng sau ánh xạ đổi sang `VN-B`, việc tái dựng báo cáo cũ không được âm thầm dùng bảng ánh xạ hôm nay.

Cũng cần bảo toàn:

- Dấu tiền trước và sau quy tắc.
- Tiền tệ, thang đo và kiểu số.
- Giá trị đầu vào của phép đổi đơn vị hoặc quy đổi, nếu có.
- Mã phiên bản lookup và thời điểm hiệu lực dùng để chọn bản ghi.
- Lý do loại trừ, làm tròn hay điều chỉnh.

Trong bài, không có đổi tiền, đổi đơn vị hoặc lookup. Vì vậy đóng góp tiền ở report bằng đúng `amountMinor` của dòng nguồn hiện hành cùng currency/scale. Đây là giới hạn cố ý để quan sát lỗi nhận diện, không phải khẳng định luồng thật đơn giản như vậy.

### 6.3. Tổng hợp là quan hệ nhiều đầu vào, không phải “lấy một dòng làm mẫu”

Báo cáo bài tập nhóm theo:

```text
G = (
  sourceSystem, client, company, fiscalYear,
  ledger, amountRole, currency, scale
)
```

Trong CUT-1, nhóm `S1/100/C100/2026/0L/DOC/VND/0` có:

| Dòng nguồn | Phiên bản | Đóng góp VND |
|---|---:|---:|
| A | 2 | 125000 |
| B | 1 | 25000 |
| H | 1 | 0 |
| I | 1 | 5000 |
| J | 1 | 5000 |
| M | 1 | -25000 |
| **Tổng** | **6 dòng** | **135000** |

Một ô tiền 135.000 không được gắn duy nhất A làm “source document”. Cần sáu liên kết đóng góp để chứng minh cả tổng tiền lẫn tập thành viên. H đóng góp 0 vẫn là một thành viên. I và J góp cùng số tiền nhưng là hai thành viên khác nhau.

Đường truy vết cần đi được hai chiều:

```text
Dòng báo cáo
  -> đúng tập đóng góp của reportCut/ruleVersion
  -> đúng K + sourceRev + payload
  -> snapshot nguồn và các quan sát nhận liên quan

Một phiên bản nguồn
  -> các phép biến đổi sử dụng nó
  -> những dòng/gói báo cáo chịu ảnh hưởng
```

Một phiên bản nguồn có thể được quan sát nhiều lần. Bridge đóng góp không được nối trực tiếp với tất cả các receipt rồi cộng tiền, vì replay sẽ nhân bản dòng đóng góp. Trong oracle, bridge nối về phiên bản logic; receipt là bằng chứng nhiều lần quan sát của cùng phiên bản đó.

### 6.4. Phân bổ hoặc lookup có thể thay cardinality

Nếu một dòng 100.000 được phân bổ thành hai đầu ra 60.000 và 40.000, cần lưu cả hai đóng góp và phiên bản quy tắc phân bổ. Nếu lookup ngoài ý muốn trả hai dòng, đầu vào có thể bị nhân đôi mà không xuất hiện khóa kỹ thuật trùng. Khi đó “request thành công” không trả lời được tính đúng.

Trước một phép nối, hãy nêu cardinality kỳ vọng: 1:1, nhiều:1 hay 1:n có chủ đích. Sau phép nối, kiểm tra số dòng và kiểm soát tiền theo nhóm, không chỉ tổng toàn cục. Hai lỗi bù trừ có thể làm tổng toàn cục vẫn bằng nguồn.

Đối với phép biến đổi không bảo toàn tổng, như tỷ lệ, làm tròn hay chỉ tiêu không cộng được, phải thay công thức đối soát. Không ép mọi sản phẩm dữ liệu vào đẳng thức SUM đầu vào = SUM đầu ra.

## 7. Oracle JavaScript chỉ chạy trong bộ nhớ

Đoạn mã dưới đây là chương trình độc lập cho dữ liệu giả lập trên. Nó dùng thư viện chuẩn Node.js, không đọc/ghi file, không mạng, không SQL và không gọi API SAP. Có thể lưu nội dung vào công cụ chạy mã được phép hoặc đưa trực tiếp qua standard input. Mục đích là kiểm chứng số học, tập khóa, replay và liên kết đóng góp, không mô phỏng runtime BW.

Thuật ngữ `requestLabel`, `packageLabel`, `recordOrdinal` dưới đây chỉ là tọa độ giả lập. Chúng không có định dạng TSN thật và không chứng minh có request thật nào tồn tại.

```javascript
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");

const keyFields = [
  "sourceSystem", "client", "company", "fiscalYear",
  "ledger", "document", "item", "amountRole"
];
const groupFields = [
  "sourceSystem", "client", "company", "fiscalYear",
  "ledger", "amountRole", "currency", "scale"
];
const ruleVersion = "RULE-IDENTITY-1";
const scopeId = "DEMO-FULL-01";
const clone = value => structuredClone(value);
const hash = value => createHash("sha256")
  .update(JSON.stringify(value), "utf8").digest("hex");

function key(row) {
  for (const field of keyFields) {
    if (typeof row[field] !== "string" || row[field] === "") {
      throw new Error("INVALID_KEY:" + field);
    }
  }
  return JSON.stringify(keyFields.map(field => row[field]));
}
function groupKey(row) {
  return JSON.stringify(groupFields.map(field => row[field]));
}
function versionKey(row) {
  return JSON.stringify([key(row), row.sourceRev]);
}
function payload(row) {
  return [
    key(row), row.sourceRev, row.currency, row.scale,
    row.amountMinor, row.reversalOf ?? null
  ];
}
function validateRow(row) {
  key(row);
  if (!Number.isSafeInteger(row.sourceRev) || row.sourceRev < 1) {
    throw new Error("INVALID_REV");
  }
  if (!["VND", "USD"].includes(row.currency)) {
    throw new Error("INVALID_CURRENCY");
  }
  if (row.scale !== (row.currency === "VND" ? 0 : 2)) {
    throw new Error("INVALID_SCALE");
  }
  if (typeof row.amountMinor !== "string" ||
      !/^-?(0|[1-9][0-9]*)$/.test(row.amountMinor) ||
      row.amountMinor === "-0") {
    throw new Error("INVALID_AMOUNT");
  }
  if (row.reversalOf != null && typeof row.reversalOf !== "string") {
    throw new Error("INVALID_REVERSAL_REF");
  }
}
function make(label, amountMinor, overrides = {}) {
  return {
    label, sourceSystem: "S1", client: "100", company: "C100",
    fiscalYear: "2026", ledger: "0L", document: "0000000710",
    item: "001", amountRole: "DOC", sourceRev: 1,
    currency: "VND", scale: 0, amountMinor, ...overrides
  };
}
const rows0 = [
  make("A", "100000"),
  make("B", "25000", { item: "002" }),
  make("C", "80000", { company: "C200" }),
  make("D", "7000", { client: "200" }),
  make("E", "11000", { sourceSystem: "S2" }),
  make("F", "9000", { fiscalYear: "2025" }),
  make("G", "12000", { ledger: "2L" }),
  make("H", "0", { document: "0000000711" }),
  make("I", "5000", { document: "0000000712" }),
  make("J", "5000", { document: "0000000713" }),
  make("K", "3000", { document: "0000000714" }),
  make("L", "20000", { company: "U100", currency: "USD", scale: 2 })
];
const bKey = key(rows0.find(row => row.label === "B"));
const rows1 = rows0.filter(row => row.label !== "K").map(row => ({
  ...row,
  ...(row.label === "A" ? { sourceRev: 2, amountMinor: "125000" } : {})
}));
rows1.push(make("M", "-25000", {
  document: "0000000715", reversalOf: bKey
}));
const cut0 = {
  scopeId, cutId: "CUT-0", cutSeq: 10,
  asOf: "2026-12-01T00:00:00Z", complete: true, rows: rows0
};
const cut1 = {
  scopeId, cutId: "CUT-1", cutSeq: 20,
  asOf: "2026-12-02T00:00:00Z", complete: true, rows: rows1
};

function totals(rows) {
  const result = {};
  for (const row of rows) {
    const unit = row.currency + "/" + row.scale;
    result[unit] = (BigInt(result[unit] ?? "0") +
      BigInt(row.amountMinor)).toString();
  }
  return Object.fromEntries(Object.entries(result).sort());
}
function cutDigest(cut) {
  const contents = cut.rows.map(row => [key(row), payload(row)])
    .sort((left, right) => left[0].localeCompare(right[0]));
  return hash([
    cut.scopeId, cut.cutId, cut.cutSeq, cut.asOf, contents
  ]);
}

const receipts = [];
const attemptIds = new Set();
const versions = new Map();
const history = new Map();
const cuts = new Map();
let current = new Map();
let currentCut = null;

// Validate and stage everything before changing any published state.
// This is single-process in-memory logic, not a transactional SAP API.
function acceptCut(cut, attemptId) {
  if (cut.scopeId !== scopeId || cut.complete !== true) {
    throw new Error("INCOMPLETE_OR_WRONG_SCOPE");
  }
  if (!Number.isSafeInteger(cut.cutSeq) || cut.cutSeq < 1) {
    throw new Error("INVALID_CUT_SEQUENCE");
  }
  if (attemptIds.has(attemptId)) {
    throw new Error("DUPLICATE_ATTEMPT_ID");
  }
  const staged = new Map();
  for (const row of cut.rows) {
    validateRow(row);
    const k = key(row);
    if (staged.has(k)) throw new Error("DUPLICATE_BUSINESS_KEY");
    staged.set(k, clone(row));
  }
  const digest = cutDigest(cut);
  const knownCut = cuts.get(cut.cutId);
  if (knownCut && knownCut.digest !== digest) {
    throw new Error("CUT_CONTENT_CONFLICT");
  }
  if (currentCut && cut.cutSeq < currentCut.cutSeq) {
    throw new Error("STALE_CUT");
  }
  if (currentCut && cut.cutSeq === currentCut.cutSeq &&
      cut.cutId !== currentCut.cutId) {
    throw new Error("NON_ADVANCING_CUT");
  }
  for (const row of staged.values()) {
    const existing = versions.get(versionKey(row));
    if (existing && existing.payloadHash !== hash(payload(row))) {
      throw new Error("SOURCE_VERSION_CONFLICT");
    }
    const priorRevisions = [...versions.values()]
      .filter(entry => key(entry.row) === key(row))
      .map(entry => entry.row.sourceRev);
    const maximumSeenRev = Math.max(0, ...priorRevisions);
    if (currentCut && cut.cutSeq > currentCut.cutSeq &&
        row.sourceRev < maximumSeenRev) {
      throw new Error("SOURCE_REV_REGRESSION");
    }
  }

  // Accepted observations are retained even for an exact replay.
  const stagedReceipts = cut.rows.map((row, index) => ({
    receiptId: JSON.stringify([attemptId, index + 1]),
    attemptId, requestLabel: "SIM-" + attemptId,
    stageLabel: "SIM-SOURCE-RECEIVE", packageLabel: "1",
    recordOrdinal: index + 1, scopeId, cutId: cut.cutId,
    businessKey: key(row), sourceVersionKey: versionKey(row),
    payloadHash: hash(payload(row)), row: clone(row)
  }));
  for (const row of staged.values()) {
    versions.set(versionKey(row), {
      row: clone(row), payloadHash: hash(payload(row))
    });
    history.set(JSON.stringify([scopeId, cut.cutId, key(row)]), {
      scopeId, cutId: cut.cutId, row: clone(row)
    });
  }
  receipts.push(...stagedReceipts);
  attemptIds.add(attemptId);
  cuts.set(cut.cutId, { digest, cutSeq: cut.cutSeq, asOf: cut.asOf });
  if (!knownCut) {
    current = staged; // Whole-scope replacement, including absent keys.
    currentCut = {
      scopeId, cutId: cut.cutId, cutSeq: cut.cutSeq, asOf: cut.asOf
    };
  }
  return knownCut ? "REPLAY_OBSERVED" : "PUBLISHED";
}

let checks = 0;
function eq(actual, expected) {
  assert.deepEqual(actual, expected);
  checks++;
}
function rejected(candidate, attemptId, reason) {
  const before = {
    current: hash([...current]), currentCut: clone(currentCut),
    receipts: receipts.length, history: history.size,
    versions: versions.size, cuts: cuts.size, attempts: attemptIds.size
  };
  assert.throws(() => acceptCut(candidate, attemptId),
    error => error.message === reason);
  eq({
    current: hash([...current]), currentCut: clone(currentCut),
    receipts: receipts.length, history: history.size,
    versions: versions.size, cuts: cuts.size, attempts: attemptIds.size
  }, before);
}

eq(totals(rows0), { "USD/2": "20000", "VND/0": "257000" });
eq(totals(rows1), { "USD/2": "20000", "VND/0": "254000" });
eq(acceptCut(cut0, "ATT-0"), "PUBLISHED");
eq(acceptCut(cut1, "ATT-1"), "PUBLISHED");
const stateBeforeReplay = hash([...current]);
eq(acceptCut(clone(cut1), "ATT-1-REPLAY"), "REPLAY_OBSERVED");
eq(hash([...current]), stateBeforeReplay);
eq({
  receipts: receipts.length, history: history.size,
  versions: versions.size, everKeys: new Set(
    [...versions.values()].map(entry => key(entry.row))
  ).size, current: current.size
}, { receipts: 36, history: 24, versions: 14, everKeys: 13, current: 12 });
eq(totals([...current.values()]),
  { "USD/2": "20000", "VND/0": "254000" });
eq(totals([...history.values()].filter(e => e.cutId === "CUT-0")
  .map(e => e.row)), { "USD/2": "20000", "VND/0": "257000" });
eq(totals([...history.values()].filter(e => e.cutId === "CUT-1")
  .map(e => e.row)), { "USD/2": "20000", "VND/0": "254000" });

const groups = new Map();
const bridge = [];
for (const row of current.values()) {
  const g = groupKey(row);
  const group = groups.get(g) ?? {
    reportRowId: g, cutId: currentCut.cutId,
    ruleVersion, count: 0, amountMinor: 0n
  };
  group.count++;
  group.amountMinor += BigInt(row.amountMinor);
  groups.set(g, group);
  bridge.push({
    reportRowId: g, cutId: currentCut.cutId, ruleVersion,
    businessKey: key(row), sourceVersionKey: versionKey(row),
    payloadHash: hash(payload(row)), contributionMinor: row.amountMinor
  });
}
const mainKey = groupKey(rows1.find(row => row.label === "A"));
eq(groups.size, 7);
eq({ count: groups.get(mainKey).count,
  amountMinor: groups.get(mainKey).amountMinor.toString() },
  { count: 6, amountMinor: "135000" });
eq(bridge.length, 12);
eq(new Set(bridge.map(e => e.businessKey)).size, 12);
for (const [g, group] of groups) {
  const members = bridge.filter(entry => entry.reportRowId === g);
  eq(members.length, group.count);
  eq(members.reduce((sum, entry) => sum +
    BigInt(entry.contributionMinor), 0n).toString(),
    group.amountMinor.toString());
}
eq(bridge.every(entry =>
  versions.get(entry.sourceVersionKey)?.payloadHash === entry.payloadHash),
  true);

// Deliberately wrong designs, retained only to demonstrate their failure.
eq(new Set(rows1.map(row => JSON.stringify(
  [row.document, row.item]))).size, 6);
eq(totals(receipts.map(receipt => receipt.row)),
  { "USD/2": "60000", "VND/0": "765000" });
const wrongUpsert = new Map(rows0.map(row => [key(row), row]));
for (const row of rows1) wrongUpsert.set(key(row), row);
eq({ count: wrongUpsert.size, money: totals([...wrongUpsert.values()]) },
  { count: 13, money: { "USD/2": "20000", "VND/0": "257000" } });
eq(rows1.filter(row => BigInt(row.amountMinor) !== 0n).length, 11);
const mainAmounts = rows1.filter(row => groupKey(row) === mainKey)
  .map(row => row.amountMinor);
eq([...new Set(mainAmounts)].reduce((sum, value) =>
  sum + BigInt(value), 0n).toString(), "130000");

rejected({ ...clone(cut1), complete: false }, "BAD-INCOMPLETE",
  "INCOMPLETE_OR_WRONG_SCOPE");
const missingKey = clone(cut1);
missingKey.cutId = "BAD-KEY";
missingKey.cutSeq = 30;
missingKey.rows[0].company = "";
rejected(missingKey, "BAD-KEY", "INVALID_KEY:company");
const duplicated = clone(cut1);
duplicated.cutId = "BAD-DUP";
duplicated.cutSeq = 30;
duplicated.rows.push(clone(duplicated.rows[0]));
rejected(duplicated, "BAD-DUP", "DUPLICATE_BUSINESS_KEY");
const conflicting = clone(cut1);
conflicting.cutId = "CUT-2";
conflicting.cutSeq = 30;
conflicting.rows[0].amountMinor = "126000"; // A rev 2 reused.
rejected(conflicting, "BAD-VERSION", "SOURCE_VERSION_CONFLICT");
const changedCut = clone(cut1);
changedCut.rows[0].sourceRev = 3;
changedCut.rows[0].amountMinor = "126000";
rejected(changedCut, "BAD-CUT", "CUT_CONTENT_CONFLICT");
rejected(clone(cut0), "LATE-OLD-CUT", "STALE_CUT");
const regressed = clone(cut1);
regressed.cutId = "CUT-3";
regressed.cutSeq = 30;
regressed.rows[0] = clone(rows0[0]); // A rev 1 in a newer cut.
rejected(regressed, "BAD-REGRESSION", "SOURCE_REV_REGRESSION");
rejected(clone(cut1), "ATT-1", "DUPLICATE_ATTEMPT_ID");

console.log(JSON.stringify({
  status: "PASS", checks,
  receiptRows: receipts.length, snapshotRows: history.size,
  sourceVersions: versions.size, currentRows: current.size,
  reportGroups: groups.size, bridgeRows: bridge.length,
  currentTotalsMinor: totals([...current.values()]),
  mainGroup: { rows: groups.get(mainKey).count,
    amountMinor: groups.get(mainKey).amountMinor.toString() },
  runtime: "synthetic-in-memory-only; no SAP connection"
}, null, 2));
```

Kết quả cần nhận:

```json
{
  "status": "PASS",
  "checks": 42,
  "receiptRows": 36,
  "snapshotRows": 24,
  "sourceVersions": 14,
  "currentRows": 12,
  "reportGroups": 7,
  "bridgeRows": 12,
  "currentTotalsMinor": {
    "USD/2": "20000",
    "VND/0": "254000"
  },
  "mainGroup": {
    "rows": 6,
    "amountMinor": "135000"
  },
  "runtime": "synthetic-in-memory-only; no SAP connection"
}
```

Số checks chỉ mô tả các assertion trong chương trình, không thay thế đánh giá thiết kế sản phẩm. Khi sửa code hoặc thêm kiểm tra, số này có thể đổi; các đại lượng nghiệp vụ vẫn phải được giải thích độc lập.

### 7.1. Những điều oracle thực sự chứng minh

- Hai snapshot được biểu diễn đúng theo bộ đề và giữ riêng tiền tệ/thang đo.
- Replay nhận thêm bằng chứng quan sát nhưng không thêm snapshot hay tiền hiện hành.
- Tập K hiện hành được thay toàn scope; dòng K cũ không sót lại.
- Khóa document/item bị phản bác bằng số khóa còn lại là 6 thay vì 12.
- I và J không bị gộp vì cùng tiền, H không mất dù đóng góp bằng không.
- Bridge có 12 thành viên hiện hành và cộng lại đúng từng nhóm.
- Dữ liệu thiếu khóa, trùng K trong snapshot, xung đột phiên bản, đổi nội dung cut, cut cũ và giảm revision đều không sửa trạng thái đã công bố.

`rejected` kiểm tra không có thay đổi trong các cấu trúc trạng thái của mô hình khi gặp ca HOLD. Nó không lưu bằng chứng payload bị từ chối. Trong hệ thật, phải có cơ chế thu nhận và bảo vệ bằng chứng lỗi theo chính sách mà vẫn không xuất bản một phần ngoài ý muốn. Không coi thiếu nhật ký lỗi trong đoạn mã ngắn này là thiết kế vận hành đầy đủ.

### 7.2. Những điều oracle không chứng minh

Chương trình không chứng minh nguồn SAP đầy đủ, thứ tự commit nghiệp vụ, CDC đúng, snapshot nhất quán giao dịch, authorization, hiệu năng, khóa đồng thời, rollback bền vững hoặc cơ chế exactly-once của một nền tảng. Nó không kiểm thử transformation ABAP/HANA, record mode, activation hay process chain.

`sourceRev` và `cutSeq` có bảo đảm vì bộ đề quy định. Code không thể tự tạo bảo đảm đó cho một extractor thiếu phiên bản. `complete=true` là điều kiện đầu vào được tin cậy trong fixture, không phải phép kiểm tra tính đầy đủ từ nguồn thật.

Mã băm trong ví dụ dùng mảng trường cố định để ổn định serialization. Đây không phải chuẩn chữ ký, chuẩn hash tích hợp SAP hay biện pháp ẩn danh. Một bên có quyền sửa payload và tính lại hash vẫn có thể thay đổi cả hai.

## 8. Từ chứng minh khóa sang quyết định kiến trúc BW/4HANA

Không nên chọn “một ADSO giữ tất cả” chỉ vì một sơ đồ nhìn ngắn. Cần phân biệt các vai trò logic, dù triển khai vật lý có thể khác:

| Vai trò | Câu hỏi trả lời | Rủi ro nếu bỏ |
|---|---|---|
| Bằng chứng nhận được phép lưu | Đã nhận payload nào, ở lần thử nào? | Không giải thích replay hoặc xung đột |
| Lịch sử lát cắt/phiên bản theo nhu cầu | Trạng thái đã biết tại thời điểm trước là gì? | Báo cáo cũ không tái dựng được |
| Trạng thái hiện hành theo K | Bây giờ đối tượng có giá trị nào? | Cộng lẫn nhiều thời điểm |
| Dữ liệu báo cáo theo grain tiêu dùng | Nhóm chỉ tiêu dùng tập nào? | Truy vết bằng chứng từ đại diện |
| Hồ sơ quy tắc và xuất bản | Đã dùng luật, tham số và phạm vi nào? | Chạy lại cùng dữ liệu ra số khác không rõ lý do |

Các vai trò không đồng nghĩa phải tạo đúng năm ADSO. Cũng không đồng nghĩa bằng chứng cần sao chép toàn bộ nguồn vô thời hạn. Hãy xác định nhu cầu truy vết, nghĩa vụ lưu trữ và quyền xem trước, rồi chọn cơ chế được hỗ trợ.

### 8.1. Active state không đủ để tái dựng mọi quá khứ

Nếu A đã overwrite thành 125.000, báo cáo current có thể đúng nhưng riêng current không chứng minh giá trị trước là 100.000. Cần lịch sử được giữ theo yêu cầu và được gắn với nguồn/quy tắc đúng thời điểm.

Ngược lại, lưu cả A rev 1 và rev 2 rồi SUM trực tiếp sẽ sai nếu chỉ tiêu hỏi trạng thái hiện tại. “Có lịch sử” là khả năng lưu và chọn đúng lát cắt, không phải quy tắc cộng tất cả phiên bản.

Tài liệu SAP minh họa việc cập nhật cùng semantic key và ghi thay đổi qua activation của Standard ADSO. Khi thiết kế truy vết, cần phân biệt thời điểm tải, thời điểm activation và thời điểm nghiệp vụ mà báo cáo muốn biểu diễn. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

Không giả định dữ liệu lịch sử hoặc log luôn tồn tại. Hồ sơ kiến trúc phải ghi cái gì giữ bao lâu, điều kiện housekeeping, việc lưu bằng chứng độc lập nếu có và khả năng phục hồi trong thời gian cam kết. Khi nguồn bị xóa theo chính sách, quan hệ lineage còn lại có thể chỉ là metadata được phép giữ.

### 8.2. Change log không thay thế toàn bộ hồ sơ nguồn

Change log phục vụ cơ chế thay đổi của ADSO; nó không tự cung cấp đầy đủ hợp đồng nguồn, bộ lọc extract, phiên bản lookup ngoài, tham số báo cáo và quyền xem tại thời điểm xuất bản. Ngược lại, một kho raw có payload cũng không tự biết active data đã xử lý record mode ra sao.

Do đó bằng chứng cần nối giữa các tầng, không chọn một tầng rồi gọi đó là “audit đủ”. Mỗi yêu cầu nghiệm thu phải trỏ đến loại bằng chứng tương ứng:

- Đúng danh tính: hợp đồng grain và kiểm tra va chạm.
- Đúng nội dung nhận: payload/manifest và dấu vân tay.
- Đúng xử lý: quy tắc và quan sát kỹ thuật liên quan.
- Đúng kết quả: đối soát thành viên, số tiền, đơn vị và scope.
- Có thể điều tra: quan hệ liên kết và thời gian lưu còn hiệu lực.

### 8.3. Error stack không phải kho audit vĩnh viễn

DTIS được SAP mô tả là vùng lưu trung gian phục vụ các tình huống như xử lý lỗi; dữ liệu có vòng đời liên quan trạng thái request và việc xử lý. Không coi error stack là bản lưu lâu dài của mọi dòng nguồn đã thành công. [SAP Help: Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fa1acfcf2c1aa2e10000000a422035.html?locale=en-US&state=PRODUCTION&version=latest)

Tùy chọn error handling ảnh hưởng việc truy vết record, ghi error stack và khả năng phần dữ liệu hợp lệ sẵn sàng cho báo cáo. Các tùy chọn/giới hạn phụ thuộc release và runtime. Vì thế không khẳng định “request xanh nghĩa là toàn bộ dữ liệu nghiệp vụ đã đủ”. [SAP Help: Options for Error Handling, tài liệu BW/4HANA 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00)

Ở giai đoạn thiết kế, cần hỏi: có bao nhiêu dòng nguồn, bao nhiêu hợp lệ, bao nhiêu chờ lỗi, bao nhiêu bị loại có chủ đích? Một phương trình đối soát phải tách các tập này, tránh đếm dòng lỗi vừa trong accepted vừa trong pending. Bài này có pending=0 vì fixture không chứa tải lỗi từng phần.

## 9. Đối soát theo danh tính và số tiền, không chỉ một tổng

### 9.1. Bốn lớp đối soát cho một lát cắt

**Lớp phạm vi.** Nguồn và báo cáo có cùng hệ/client/công ty/năm/ledger, cùng vai trò tiền và thời điểm chốt không? Người dùng xem một công ty không thể đối soát với tổng toàn bộ công ty mà không ghi rõ khác biệt.

**Lớp tập khóa.** So K có trong nguồn mà thiếu ở current, K thừa ở current và K trùng không hợp lệ. CUT-1 yêu cầu không còn K nhãn K cũ và có M. Tổng 254.000 chưa nói được điều đó.

**Lớp thuộc tính và đo lường.** Với từng K, so phiên bản, currency, scale, dấu và amount. Không dùng sai số tùy tiện để bỏ qua chênh lệch do nhân dòng. Với số nguyên minor trong fixture, đối chiếu phải bằng tuyệt đối.

**Lớp tổng hợp.** So số thành viên và tổng tiền từng nhóm G. Tổng nguồn có thể đúng nhưng tiền nằm sai công ty hoặc ledger. Nếu nhóm sai bị bù bởi nhóm khác, tổng toàn cục không phát hiện.

Một bảng chênh lệch nên có loại lỗi và bằng chứng:

| Loại chênh | Ví dụ trong bài | Hướng kiểm tra |
|---|---|---|
| Missing current key | M không được tải | Bản nhận, bộ lọc, lỗi hoặc ánh xạ |
| Extra current key | K vẫn còn sau CUT-1 | Thiếu ngữ nghĩa full-scope replacement |
| Wrong version/value | A còn 100000 | Thứ tự nguồn và overwrite |
| Wrong membership | H mất nhưng tổng đúng | Lọc nhầm zero |
| Collapsed identity | I/J chỉ còn một dòng | DISTINCT theo tiền hoặc grain sai |
| Wrong unit aggregation | USD bị cộng với VND | Grouping/định nghĩa measure |
| Trace missing | Nhóm đúng tiền nhưng thiếu bridge H | Quan hệ bằng chứng không đầy đủ |

### 9.2. Tại sao tổng đúng vẫn có thể FAIL?

Nếu loại H=0, tổng tiền CUT-1 vẫn đúng. Nếu bỏ I=5.000 rồi nhân đôi J=5.000, tổng và số dòng có thể vẫn đúng. Vì vậy phải đối chiếu **tập định danh**, không chỉ `COUNT` và `SUM`.

Nếu A bị thiếu 25.000 nhưng M âm cũng bị bỏ, hai lỗi có thể bù nhau về tổng. Cần đối chiếu theo từng K và giải thích từng thay đổi giữa hai snapshot.

Nếu payload đúng nhưng cầu nối report đến nguồn chỉ giữ một nhãn A, không đủ bằng chứng cho nhóm sáu thành viên. Bài nghiệm thu có hai kết luận tách biệt: **số liệu đúng** và **truy vết đủ**. Một kết luận PASS không tự kéo theo kết luận còn lại.

### 9.3. Dữ liệu current và bằng chứng phải cùng “thế hệ xuất bản”

Không xuất bản current từ CUT-1 rồi để người đọc truy bridge của CUT-0. Khóa gói báo cáo nên bao gồm lát cắt và phiên bản quy tắc để con số, thành viên, tham số và bằng chứng tương ứng nhau.

Trong oracle, current thay sau toàn bộ kiểm tra đầu vào và bridge được tạo từ current đó. Trong hệ thật, phải xác định cơ chế xuất bản nhất quán và hành vi khi một tầng thất bại. Bài này không tuyên bố việc gán `Map` mô phỏng được giao dịch nhiều tầng hay nhiều người dùng đồng thời.

Khi chưa đủ bằng chứng, kết quả là HOLD phạm vi liên quan, kèm lý do và phiên bản cuối đã được chấp thuận nếu cần tiếp tục phục vụ người dùng. Không tự đổi trạng thái kỹ thuật để che thiếu đối soát nghiệp vụ.

## 10. Lưu bằng chứng đủ dùng nhưng không mở rộng quyền xem

Lineage có thể tiết lộ nhiều hơn con số tổng: công ty khác, mã nhân viên, đối tác, tài khoản hay diễn giải chứng từ. Quyền xem report không tự cấp quyền đọc raw payload của mọi thành viên đóng góp.

Hợp đồng lưu dấu vết cần chỉ rõ:

- Người dùng báo cáo thấy mức tổng hợp và drill-through nào.
- Ai được xem khóa nguồn, ai được xem toàn payload.
- Bằng chứng cần che hoặc giảm thiểu trường nào.
- Thời gian giữ raw, phiên bản, manifest, bridge và log kỹ thuật.
- Xử lý yêu cầu xóa, thay đổi phân quyền và các bản sao bằng chứng.
- Khả năng điều tra sau khi một loại bằng chứng hết hạn.

Một người chỉ có quyền C100 có thể nhận kết quả đối soát C100 cùng kết luận “các phạm vi khác không thuộc quyền xem”, thay vì được gửi file đầy đủ C200/U100 để tự kiểm tra. Không làm lộ dữ liệu qua thông báo “có một chứng từ ở công ty khác” nếu điều đó cũng ngoài phạm vi được phép.

Không dùng hash của định danh nhạy cảm như một bảo đảm ẩn danh: miền giá trị nhỏ có thể bị dò. Mã fixture không chứa thông tin người thật và không thiết lập cơ chế bảo mật thật.

## 11. Sản phẩm mẫu: hồ sơ quyết định và gói truy vết đầu-cuối

Phần dưới là một quyết định thiết kế có thể được phản biện, không phải cấu hình đã triển khai.

```text
Decision: IDENTITY-AND-PROVENANCE-DEMO-1

Nguồn:
  Dữ liệu giả lập, sourceContractVersion = SYNTHETIC-1.
  Grain: dòng chứng từ theo hệ/client/công ty/năm/ledger/vai trò tiền.
  K: tám trường đã liệt kê; giữ chuỗi và số không đầu.

Nội dung:
  sourceRev nhận diện phiên bản theo K.
  Cùng K/rev khác payload => HOLD.
  Một K chỉ xuất hiện một lần trong một snapshot.

Thời gian/phạm vi:
  scopeId = DEMO-FULL-01, scope không thay đổi giữa hai cut.
  CUT-0 seq 10; CUT-1 seq 20; cả hai đầy đủ theo bộ đề.
  Cut cũ đến sau => không hạ trạng thái hiện hành.
  Cùng K trong cut mới không được lùi sourceRev.

Cập nhật:
  Snapshot mới thay toàn scope sau kiểm tra.
  A overwrite 100000 -> 125000; không cộng hai after-image.
  K vắng ở full CUT-1 => không thuộc current CUT-1.
  M là nghiệp vụ đảo riêng; B vẫn được giữ.

Replay:
  CUT-1 nhận lại nội dung giống => ghi nhận lần quan sát mới.
  Không thêm phiên bản nguồn, snapshot hay tiền hiện hành.
  Tái dùng attemptId trong mô hình => từ chối để tránh ghi nhận nhập nhằng.

Báo cáo:
  G gồm namespace, năm, ledger, vai trò, currency và scale.
  Không đổi tiền; không dùng DISTINCT theo amount.
  RULE-IDENTITY-1; bridge giữ mọi thành viên, gồm zero và negative.

Kết quả fixture:
  36 receipt rows; 24 snapshot rows; 14 source versions.
  13 K từng xuất hiện; 12 current K; 7 report groups.
  CUT-1 = 254000 VND và 200,00 USD.
  Nhóm chính = 6 dòng, 135000 VND.

Giới hạn:
  Không bằng chứng từ hệ SAP thật.
  Không cấu hình, kết nối, nạp, activation hay triển khai.
  Không chứng minh đầy đủ nguồn thật, bảo mật, đồng thời hoặc độ bền.
```

Khi chuyển sang dự án thật, mục còn thiếu cần được điền bằng bằng chứng nguồn và đặc tính mô hình thực tế, không thay nhãn `SIM-` bằng một tên trông giống SAP. Nếu không thu thập được version nguồn, cần thay hợp đồng và cách chứng minh; không đánh dấu mặc nhiên đạt.

### 11.1. Từ đầu vào đến sản phẩm bàn giao

**Bối cảnh và đầu vào:** Nhóm báo cáo cần trạng thái hiện hành sau CUT-1, đồng thời giải thích được lịch sử CUT-0 và lần nhận lại. Dùng nguyên 12 dòng CUT-0, ba thay đổi tạo CUT-1, hai manifest đầy đủ và ba attempt ở mục 5; không cộng thêm ca HOLD vào các số đếm của luồng được chấp nhận.

| Bước | Thao tác logic | Đầu ra cần bàn giao |
|---|---|---|
| 1 | Chốt SYNTHETIC-1, tám trường K và grain G | Hợp đồng nhận diện và đơn vị như quyết định mẫu |
| 2 | Kiểm tra toàn bộ CUT-0 rồi CUT-1 trước khi thay current | Hai manifest; current cuối 12 K; lịch sử 24 dòng |
| 3 | Nhận lại CUT-1 bằng ATT-1-REPLAY, nối về cut/phiên bản đã biết | 36 receipt, 14 phiên bản, 13 K từng xuất hiện; current không đổi |
| 4 | Nhóm current bằng RULE-IDENTITY-1 và nối về phiên bản logic | 7 nhóm; bridge 12 dòng; nhóm chính sáu thành viên tại mục 6.3 |
| 5 | Kiểm tra tập K, từng thuộc tính và số thành viên/tổng theo G | CUT-1 đạt 254.000 VND và 200,00 USD, không có tổng chéo tiền tệ |
| 6 | Đóng gói quyết định, oracle và ranh giới chứng minh | Hồ sơ IDENTITY-AND-PROVENANCE-DEMO-1, kết quả oracle và danh sách bằng chứng SAP thật còn phải thu thập |

**Sản phẩm hoàn chỉnh trong phạm vi học tập** gồm quyết định ở trên, mã độc lập ở mục 7, hai bảng dữ liệu/biến đổi ở mục 5, bảng đóng góp sáu thành viên và các tiêu chí dưới đây. Đó là một bộ hợp đồng có thể tái kiểm bằng dữ liệu giả lập, không phải gói triển khai BW.

**Vì sao chọn thiết kế này?**

1. **K không chứa amount, rev hoặc request:** A đổi tiền vẫn là cùng đối tượng; công ty/client/ledger khác vẫn giữ riêng. Điều này tránh đồng thời lỗi gộp chéo namespace và lỗi tạo thêm đối tượng mỗi lần cập nhật.
2. **Thay toàn scope chỉ sau kiểm tra:** CUT-1 đầy đủ mới cho phép bỏ K cũ. Upsert thuần túy để sót 3.000; thay khi chỉ nhận một trang lại làm mất các dòng chưa đến.
3. **Bridge trỏ phiên bản logic, receipt giữ riêng:** replay tạo bằng chứng nhận mà không nhân đôi 12 đóng góp hiện hành. Truy vết một nhóm vẫn liệt kê được mọi thành viên, kể cả H=0 và hai dòng 5.000.
4. **Gói gắn cut/rule và đơn vị:** số tiền, thành viên và luật biến đổi thuộc cùng thế hệ; USD không bị cộng vào VND, báo cáo cũ không âm thầm dùng luật mới.

### 11.2. Tiêu chí nghiệm thu Given–When–Then và ngoại lệ

| Mã | Given — dữ kiện đã có | When — thao tác logic | Then — điều kiện đạt |
|---|---|---|---|
| AC-1 | CUT-0 đầy đủ đã nhận; CUT-1 đầy đủ có A rev 2, thiếu K và thêm M | Chấp nhận CUT-1 | Current đúng 12 K, A=125.000, K không hiện hành, B và M vẫn là hai K riêng |
| AC-2 | Current đang ở CUT-1 và 24 dòng lịch sử đã tồn tại | Nhận lại đúng CUT-1 với attempt mới | Receipt tăng 12 thành 36; lịch sử vẫn 24, phiên bản vẫn 14, current vẫn 12 và tiền không đổi |
| AC-3 | Sáu thành viên A/B/H/I/J/M của nhóm chính thuộc CUT-1 | Tổng hợp và đối chiếu bridge | Đúng sáu liên kết, tổng 135.000 VND; H không bị lọc, I/J không bị gộp |
| AC-4 | Một cut mới dùng lại A rev 2 nhưng đổi payload thành 126.000 | Kiểm tra trước xuất bản | HOLD với SOURCE_VERSION_CONFLICT; không sửa current, lịch sử hay receipt được chấp nhận trong oracle |
| AC-5 | Current đã ở CUT-1; một cut mới chưa đầy đủ hoặc CUT-0 đến muộn | Đề nghị thay current | Từ chối theo nguyên nhân; giữ CUT-1 đã chấp nhận, không suy ra xóa từ phần thiếu và không hạ cut sequence |
| AC-6 | Người đọc chỉ có quyền C100; raw/bridge có thể chứa phạm vi khác | Yêu cầu drill-through hay bàn giao bằng chứng | Chỉ cung cấp bằng chứng được phép; chưa có kiểm thử quyền thật thì ghi chưa kiểm chứng, không kết luận PASS bảo mật từ oracle |

**Nhánh ngoại lệ:** AC-4 và AC-5 không được xử lý bằng chọn bản đến cuối hoặc sửa nhãn cut cho vừa kết quả. Người chịu trách nhiệm nguồn phải giải quyết hợp đồng/phiên bản; bằng chứng lỗi được bảo vệ riêng theo chính sách. Oracle từ chối mà không lưu payload bị từ chối, nên không thể dùng riêng output PASS làm nhật ký điều tra hoàn chỉnh.

**Điều kiện chuyển ra ngoài bài tập:** hồ sơ thật phải có người chịu trách nhiệm cho manifest, nơi giữ từng loại bằng chứng, thời hạn/điểm bắt đầu tính hạn, phạm vi được xem và quy trình xóa/giữ theo nghĩa vụ được phê duyệt. Chưa có chính sách thì không tự đặt số năm giữ dữ liệu hoặc sao chép raw vô thời hạn. Khi raw hết hạn, phải công bố khả năng truy vết còn lại là metadata hay không còn tái dựng được payload; không cam kết phục hồi ngoài thời hạn thực có.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn document/item vì không có null | Thiếu namespace; CUT-1 chỉ còn 6 khóa thay vì 12 | Dùng grain để chốt tám trường K trong fixture; kiểm tra các va chạm A/C/D/E/F/G/L |
| Đưa amount hoặc request vào K | Điều chỉnh hoặc replay thành đối tượng mới, tiền có thể bị cộng lặp | Giữ K ổn định; rev nhận diện nội dung, attempt nhận diện lần quan sát; A chỉ overwrite current |
| Cộng 125.000 after-image vào 100.000 của A | Nhầm trạng thái với delta số học, ra 225.000 | Xác nhận ngữ nghĩa nguồn/record mode; trong hợp đồng này thay A bằng 125.000 |
| Upsert FULL nhưng không loại khóa vắng, hoặc loại ngay khi chỉ nhận một trang | Ca đầu giữ thừa K=3.000; ca sau xóa nhầm dữ liệu chưa đến | Chỉ thay đúng toàn scope sau manifest đầy đủ và đối soát reject/filter; thiếu bằng chứng thì HOLD |
| Chọn bản đến cuối hoặc TSN lớn nhất làm phiên bản nguồn | Cut cũ đến muộn có thể hạ trạng thái; TSN không xác nhận thứ tự nghiệp vụ nguồn | Kiểm tra cutSeq/sourceRev có bảo đảm của hợp đồng; xung đột K/rev thì HOLD, không đoán từ giờ nhận |
| Dùng DISTINCT theo tiền hoặc bỏ zero để làm báo cáo gọn | Gộp I/J hoặc mất H; tổng có thể đúng nhưng membership sai | Đối chiếu tập K và giữ từng bridge member; nhóm chính phải sáu dòng, 135.000 VND |
| Nối bridge vào mọi receipt rồi SUM, hoặc coi DTIS là audit vĩnh viễn | Replay nhân đóng góp; bằng chứng có thể mất theo vòng đời kỹ thuật | Bridge trỏ phiên bản logic; receipt là quan sát riêng; đặc tả retention được phép độc lập với DTIS/change log |
| Cho người xem tổng tải toàn raw hoặc giữ raw không hạn | Lineage lộ phạm vi ngoài quyền; lưu trữ vượt nhu cầu/chính sách | Kiểm tra quyền theo từng bước truy vết, giảm thiểu payload và chốt thời hạn/xóa với chủ dữ liệu trước khi thu thập |

## Bài thực hành

### Bài 1. Chọn khóa không làm mất nghiệp vụ

**Đầu vào:** CUT-1 tại mục 5 và đề xuất `K'=(document,item)` vì hai cột đều không trống. **Đầu ra:** số khóa, nhóm va chạm và phản biện có lý do cho ba câu sau:

1. Còn bao nhiêu K' khác nhau?
2. Nêu ít nhất bốn dòng khác nghiệp vụ bị đưa vào cùng K'.
3. Vì sao thêm `amountMinor` vào K' vẫn không sửa đúng vấn đề?

### Bài 2. Giải thích replay bằng ba tập số

**Đầu vào:** ATT-0, ATT-1, ATT-1-REPLAY theo mục 5; đồng nghiệp suy ra current có 36 dòng từ 36 receipt. **Đầu ra:** bảng số dòng current/snapshot/phiên bản nguồn có giải thích, và phép tính tổng VND sai nếu cộng tất cả receipt.

### Bài 3. Không có K trong CUT-1 có nghĩa gì?

**Đầu vào:** hai tình huống độc lập dưới đây; **đầu ra:** quyết định có được bỏ K khỏi current cho từng tình huống và danh sách bằng chứng cần xác nhận:

- Tình huống A: CUT-1 là full snapshot hoàn chỉnh theo đúng scope đã chốt.
- Tình huống B: chỉ nhận trang đầu của CUT-1, hoặc một phần dòng đang chờ lỗi.

Có được bỏ K khỏi current không? Cần bằng chứng nào ngoài việc request đã hoàn tất một phần?

### Bài 4. Chứng minh dòng tổng 135.000

**Đầu vào:** CUT-1 và grain G tại mục 6.3, không quy đổi tiền. **Đầu ra:** bảng đầy đủ thành viên/đóng góp của nhóm chính, kết quả sai của `SUM(DISTINCT amountMinor)` và kết luận riêng về tổng, số dòng, tập K nếu xóa zero.

### Bài 5. Xung đột không được chọn theo thứ tự đến

**Đầu vào:** sau CUT-1, một cut mới có A vẫn `sourceRev=2` nhưng tiền 126.000; một ca độc lập khác nhận muộn CUT-0. **Đầu ra:** quyết định và lý do HOLD/từ chối xuất bản cho từng ca, trạng thái phải giữ nguyên và giới hạn kết luận nếu nguồn thật không bảo đảm revision/cut sequence.

### Bài 6. Truy vết đúng tiền nhưng sai quyền

**Đầu vào:** người chỉ xem C100 yêu cầu raw C200 để đối chiếu tổng toàn hệ; chưa có ủy quyền mở rộng. **Đầu ra:** phương án bàn giao bằng chứng cho C100, cách xử lý yêu cầu ngoài phạm vi và giải thích vì sao quyền drill-through cần đánh giá riêng, không tự trao thêm quyền.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Có 6 K'. A, C, D, E, F, G và L đều cùng document `0000000710`/item `001` nhưng khác ít nhất một chiều namespace/grain. B có item 002; H, I, J, M có số chứng từ khác. Thêm amount không tái tạo namespace, đồng thời biến một điều chỉnh tiền của cùng nghiệp vụ thành một danh tính khác. Khóa đúng phải đến từ grain, không đến từ mức độ khác nhau tình cờ của các số tiền.

**Bài 2.** Current=12, snapshot history=24, source versions=14. Receipt=36 phản ánh ba lần nhận. Tổng tiền VND của receipt là 257.000 + 254.000 + 254.000 = 765.000, không phải số tiền current. USD nhận ba lần có 60.000 minor nhưng current chỉ 20.000 minor, tức 200,00 USD. Không cộng hai đồng tiền.

**Bài 3.** A: K không thuộc current CUT-1, nhưng lịch sử CUT-0 vẫn giữ K theo nhu cầu đã nêu. B: không được suy ra xóa; cần hoàn tất/đối soát phạm vi nguồn và xử lý lỗi trước khi thay scope. Một gói hoặc một trang không đủ đại diện full snapshot. Dòng lỗi không được biến thành “nguồn không còn dòng đó”.

**Bài 4.** A rev 2=125.000; B=25.000; H=0; I=5.000; J=5.000; M=−25.000. Tổng=135.000, sáu thành viên. DISTINCT theo amount cho 130.000 vì chỉ giữ một 5.000. Bỏ H giữ tổng nhưng sai tập thành viên và số dòng, làm hồ sơ đóng góp thiếu.

**Bài 5.** A rev 2 có payload khác phải HOLD vì phiên bản nguồn bị dùng lại cho nội dung khác. CUT-0 đến muộn phải bị từ chối xuất bản để không hạ current từ seq 20 xuống 10. Không chọn bằng request mới nhất hay giờ nhận. Nếu revision/sequence không có bảo đảm ở nguồn thật, phải xây dựng hợp đồng khác có thể chứng minh, không tuyên bố oracle đã giải quyết thứ tự thật.

**Bài 6.** Có thể đối soát khóa/thành viên, tiền và bridge trong phạm vi C100 mà người đó được phép xem; báo rõ phạm vi kết luận. Nếu cần kiểm tra toàn hệ, người/cơ chế có quyền phù hợp thực hiện và cung cấp kết luận được phép chia sẻ. Raw và metadata lineage có thể lộ namespace hoặc thuộc tính ngoài report, nên phải kiểm tra quyền ở từng bước drill-through, không dùng quyền xem tổng để suy ra quyền xem toàn nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tập dữ liệu không có khóa trùng vẫn chưa chứng minh ứng viên khóa phản ánh đúng grain?
2. Request TSN, sourceRev và cutSeq trả lời ba câu hỏi khác nhau nào?
3. Vì sao hash payload khớp không đủ chứng minh xuất xứ hoặc tính không thể sửa của bằng chứng?
4. Sau phép phân bổ 1:n có chủ đích, vì sao chỉ so số dòng trước/sau không đủ để kết luận nhân đôi sai?
5. Có thể dùng riêng active state hoặc riêng change log để tái dựng mọi báo cáo lịch sử không? Thiếu loại bằng chứng nào?
6. Nếu current và bridge thuộc hai reportCut khác nhau nhưng tổng bằng nhau, có thể nghiệm thu truy vết không?
7. Khi raw hết thời hạn được giữ nhưng metadata còn hợp lệ, cần thay đổi lời cam kết điều tra như thế nào?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

1. Không trùng trên một mẫu chỉ chứng minh tính duy nhất của mẫu. Grain phải phân biệt đúng nghiệp vụ trên toàn namespace/vòng đời; cần phản ví dụ khác công ty, client, năm hoặc ledger và kiểm tra thay đổi thuộc tính của cùng đối tượng.
2. Request TSN định vị lần xử lý trong BW theo phạm vi thích hợp; sourceRev nhận diện nội dung của cùng K; cutSeq sắp thứ tự lát cắt toàn scope theo hợp đồng giả lập. Không lấy thứ tự tải của BW thay thứ tự nghiệp vụ nguồn.
3. Hash chỉ đối chiếu nội dung theo cách mã hóa đã chốt. Người sửa được payload và tính lại hash có thể thay cả hai; xác thực nguồn, quyền sửa và bảo vệ lưu trữ là các bảo đảm riêng chưa được oracle cung cấp.
4. Phân bổ hợp lệ cố ý tạo nhiều đầu ra, nên tăng số dòng không tự là lỗi. Cần đối chiếu cardinality đã thiết kế, quan hệ đóng góp, trọng số/quy tắc và tổng theo đơn vị thích hợp; lookup 1:n ngoài ý muốn mới là vi phạm hợp đồng.
5. Không. Active state có thể đã overwrite quá khứ; change log không thay hợp đồng nguồn, bộ lọc, lookup, tham số và quyền xem báo cáo. Cần quan hệ với lịch sử/quy tắc được giữ đúng thời điểm và thời hạn, không mặc định log tồn tại mãi.
6. Không. Hai tổng bằng nhau không chứng minh cùng tập phiên bản đóng góp; bridge phải thuộc cùng cut/rule với current và được đối chiếu thành viên. Nếu khác thế hệ thì HOLD kết luận truy vết cho đến khi khớp bằng chứng.
7. Ghi rõ chỉ điều tra được đến mức metadata còn được phép giữ, không hứa tái dựng payload đã xóa. Xác định báo cáo/ca điều tra chịu giới hạn, đồng thời tuân thủ quyết định lưu/xóa đã duyệt thay vì giữ bản sao bí mật để né chính sách.

</details>

## Checklist nghiệm thu

- [ ] Grain viết rõ một dòng đại diện gì; K có đủ namespace và không chứa amount, revision hoặc request chỉ để tránh trùng.
- [ ] Các mã giữ kiểu chuỗi/số không đầu; chuẩn hóa, null và phiên bản ánh xạ đã có hợp đồng kiểm tra.
- [ ] Nguồn phân biệt after-image/delta số học, đảo và xóa; hành vi overwrite/add không được suy từ tên trường.
- [ ] Full snapshot có scope/cut/bộ lọc và bằng chứng đầy đủ; dòng lỗi hoặc trang chưa đến không bị coi là xóa.
- [ ] K/rev khác payload, cut cũ và revision lùi đều có quyết định HOLD; không dùng giờ nhận hoặc TSN thay nguồn bảo đảm.
- [ ] Replay thêm receipt nhưng không thêm snapshot, phiên bản hay tiền current; các số 36/24/14/12 được giải thích riêng trong fixture.
- [ ] Tập K hiện hành đúng CUT-1: A rev 2, không còn K, vẫn có B/M riêng và H=0; I/J không bị gộp.
- [ ] Đối soát từng K và từng G giữ currency/scale; CUT-1 đạt 254.000 VND, 200,00 USD; nhóm chính sáu dòng, 135.000 VND.
- [ ] Bridge có 12 đóng góp thuộc cùng cut/rule, nối được đúng phiên bản/payload; receipt không làm nhân dòng tổng.
- [ ] Tọa độ BW có namespace/tầng và bằng chứng thật nếu có; trường không thu thập được được ghi rõ thay vì tạo mã giả giống SAP.
- [ ] Raw, lịch sử, manifest, bridge và log có chủ sở hữu, thời hạn/điều kiện xóa được phê duyệt; quyền drill-through không vượt quyền từng lớp bằng chứng.
- [ ] Kết quả oracle được ghi là giả lập trong bộ nhớ; tính đầy đủ nguồn, quyền thật, đồng thời, độ bền và runtime SAP chưa kiểm thử không được đánh dấu đã đạt.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ các nhận định sản phẩm đã dẫn ở đúng phần liên quan. Toàn bộ số liệu, khóa tám trường, revision, cut sequence và mã oracle là thiết kế giả lập riêng của bài. Đối chiếu tài liệu ngày 17/12/2026; trang “latest”, nhãn UI và tính năng cần được kiểm tra lại theo release/runtime thực tế trước khi áp dụng.

- [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key, các tầng dữ liệu và hành vi cập nhật.
- [Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): RSPM/Request TSN và ranh giới truy cập bảng vật lý.
- [Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): quan sát request và run khi repair.
- [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): ngữ nghĩa delta và after-image.
- [Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): Snapshot Support, yêu cầu đủ record và quan hệ change log/rollback.
- [Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ví dụ cập nhật cùng semantic key qua activation.
- [Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fa1acfcf2c1aa2e10000000a422035.html?locale=en-US&state=PRODUCTION&version=latest): lưu trung gian và error stack, không phải cam kết audit vĩnh viễn.
- [Options for Error Handling](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00): sự khác nhau giữa truy vết record, error stack và cập nhật phần dữ liệu hợp lệ.
