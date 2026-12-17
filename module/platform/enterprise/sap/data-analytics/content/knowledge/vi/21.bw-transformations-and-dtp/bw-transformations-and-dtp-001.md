# Lập ánh xạ từ DataSource hoặc aDSO nguồn sang đích

> **Trọng tâm bài học:** Lập hợp đồng Transformation từ ý nghĩa dòng nguồn tới từng trường đích, đồng thời tách nó khỏi lựa chọn và vận chuyển dữ liệu của DTP. **Nguyên tắc cốt lõi:** Chứng minh đúng grain, cardinality, khóa, dấu và tham chiếu bằng expected độc lập; tám dòng hợp lệ không thay thế việc giải trình bốn dòng còn lỗi trong cùng phạm vi.

## Mục tiêu học tập

- Phân biệt trách nhiệm nguồn, DTP selection, Transformation và cập nhật đích bằng artifact của từng biên.
- Lập bảng M01–M12 có đầu vào, điều kiện, miền, đầu ra và cách xử lý lỗi cụ thể.
- Kiểm chứng RAW magnitude+D/C và SIGNED tạo cùng payload mà không áp dấu hoặc cộng dữ liệu hai lần.
- Tính disposition, tiền theo currency và lượng theo material/unit trên bộ 14 dòng tổng hợp.
- Phát hiện lookup không duy nhất, mất zero, va chạm khóa và sai bù trừ dù tổng nhóm vẫn đúng.
- Bàn giao kết luận PASS cho tập đã đối chiếu, HOLD cho toàn phạm vi còn lỗi và nêu bằng chứng SAP chưa xác minh.

## 1. Ánh xạ cần trả lời một dòng đích có nghĩa gì

Trong một luồng BW/4HANA, việc nối trường `AMOUNT` của nguồn với trường tiền của đích chỉ là một phần nhỏ của thiết kế. Người đọc báo cáo còn cần biết số tiền ấy đã mang dấu chưa, theo đồng tiền nào, thuộc dòng chứng từ nào, được phân loại bằng bảng tham chiếu phiên bản nào và có phải trạng thái hiện tại hay một ảnh thay đổi. Một sơ đồ nối trường đẹp không trả lời thay các câu hỏi đó.

Bài thuộc chương **Biến đổi và DTP** trong module **SAP Data Analytics**. Trọng tâm là lập hợp đồng Transformation cho một biên nguồn–đích cụ thể, đặt nó cạnh hợp đồng lựa chọn và vận chuyển của DTP, rồi kiểm chứng bằng chứng từ tổng hợp. Đây không phải bài chọn lại toàn bộ hệ thống InfoObject hoặc thiết kế lại khóa aDSO từ đầu. Khóa và ý nghĩa trường được đưa vào như điều kiện để biến đổi đúng.

Trong bài, một dòng đích biểu diễn **một dòng chứng từ hiện tại trong một nguồn, client, công ty, năm tài chính và ledger xác định**. Không gộp các dòng thành doanh thu theo kênh ngay trong Transformation này. Báo cáo có thể cộng sau, nhưng cần giữ được dòng chi tiết để chứng minh số liệu.

**Ranh giới thực hành:** mọi mã nguồn, chứng từ, snapshot, bảng tra và mã lỗi dưới đây là giả lập. Không có kết nối SAP, mật khẩu, endpoint, truy vấn bảng SAP, lệnh nạp, activation, sửa Transformation/DTP, triển khai hoặc phát hành. JavaScript chỉ kiểm các object trong bộ nhớ. Kết quả PASS không xác nhận quyền, cấu hình, tải dữ liệu, tính đầy đủ của nguồn thật hoặc runtime SAP.

Đầu ra chuyên môn cần có là một hồ sơ ánh xạ mà người khác kiểm lại được: danh tính nguồn–đích, grain/mode, bảng quy tắc, quy tắc chọn dữ liệu, cách xử lý dòng không hợp lệ, kết quả kỳ vọng độc lập và phần bằng chứng còn thiếu.

## 2. Transformation và DTP: hai trách nhiệm không thay thế nhau

SAP mô tả Transformation bằng quan hệ giữa các trường nguồn và đích cùng quy tắc tạo giá trị đích; DTP xác định cách và tập dữ liệu được chuyển giữa nguồn và đích. Filter là một phần của quyết định truyền dữ liệu, không phải phép chứng minh các giá trị được biến đổi đúng. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

Một hợp đồng thiết kế nên tách bốn lớp sau:

| Lớp | Câu hỏi phải trả lời | Ví dụ trong bài | Không suy ra được |
|---|---|---|---|
| Nguồn | Đang đọc dòng gì, tại thời điểm nào? | Snapshot hiện trạng có ID `SRC-CUT-01` | Provider SAP thật hỗ trợ mọi mode |
| Lựa chọn kiểu DTP | Tập nào được đưa vào biên biến đổi? | Công ty 1000/2000, kỳ 202612 | Mọi dòng được chọn đều đúng nghiệp vụ |
| Transformation | Mỗi dòng được tạo thành gì? | Áp dấu một lần, tra kênh, giữ khóa | Dòng đích đã activation hoặc lên Query |
| Đích và báo cáo | Đích cập nhật thế nào, dữ liệu nào đã nhìn thấy? | Chỉ lập ứng viên chi tiết để đối chiếu | Đã kiểm overwrite, delta, quyền hoặc tính sẵn sàng thật |

Giả sử filter công ty bị bỏ. Transformation có thể tạo đúng từng trường nhưng nhận thêm công ty 3000, làm tổng báo cáo sai phạm vi. Ngược lại, filter đúng mà quy tắc dấu sai thì số dòng trong phạm vi vẫn đủ nhưng tiền sai. Hai lỗi cần evidence và cách sửa khác nhau.

Tên hàm `selectLikeDtp` trong oracle chỉ diễn tả phép chọn của fixture. Nó không tái tạo DTP, không tạo request, không mô phỏng delta queue hoặc trạng thái kỹ thuật. Tương tự, hàm `transformRaw` không phải mã ABAP/AMDP sẵn sàng đưa vào hệ thống.

Sơ đồ sau mô tả nhánh RAW của fixture, không phải quy trình vận hành SAP. Nhánh SIGNED là phép đối chiếu adapter riêng trên tám dòng hợp lệ, không được nhập chung vào luồng này như chứng từ mới.

```mermaid
flowchart TD
    A["S0: 14 dòng và manifest SRC-CUT-01"] --> B{"Namespace và manifest đúng?"}
    B -->|Không| C["Dừng packet và giữ lỗi hợp đồng"]
    B -->|Có| D{"S1: company và period trong scope?"}
    D -->|Không| E["2 FILTERED với lý do riêng"]
    D -->|Có| F["12 dòng được đánh giá M01-M12"]
    F --> G{"Schema, dấu và lookup 0-1-n"}
    G -->|Không đạt| H["4 REJECT: ref và mã lỗi"]
    G -->|Đạt| I["S2: 8 payload ACCEPT, cardinality 1:1"]
    I --> J["S3: so full K, multiplicity và payload"]
    J --> K["S4: 4 nhóm tiền và 3 nhóm lượng"]
    E --> L["Giải trình 14 = 8 + 2 + 4"]
    H --> L
    K --> L
    L --> M["PASS tập ACCEPT; toàn scope HOLD"]
```

### 2.1. Khi nguồn là DataSource

Hồ sơ cần nêu tên kỹ thuật và phiên bản DataSource, ý nghĩa các trường được chuyển, grain, hợp đồng dấu, mode và phạm vi trích xuất. Không mặc định một trường giống `SHKZG` hoặc `0RECORDMODE` xuất hiện hay có cùng nghĩa trên mọi DataSource. Nếu chưa có tài liệu đúng provider thì ghi chưa xác minh.

Trong nhánh RAW của bài, nguồn tổng hợp giao **độ lớn không âm cùng cờ D/C**, đã được thỏa thuận riêng. D/C ở đây là ký hiệu của hợp đồng lab: D dương, C âm. Đó không phải kết luận rằng mọi giao diện SAP biểu diễn debit/credit giống như vậy.

### 2.2. Khi nguồn là aDSO

Đường aDSO→aDSO không được sao chép quy tắc RAW chỉ vì các cột gần giống nhau. Nguồn trung gian có thể đã chuẩn hóa dấu, mã, đơn vị hoặc thời gian. Nếu dấu đã áp, áp lại cờ C sẽ biến khoản âm thành dương. Nếu trường tiền đã quy đổi, coi nó là tiền nguyên tệ sẽ làm mất ý nghĩa.

SAP có ví dụ Corporate Memory ánh xạ 1:1 để giữ dữ liệu nguồn cho các luồng sau. Thiết kế bảo toàn raw đó khác với lớp chuẩn hóa có chủ đích trong bài này. Không chèn ngầm chuẩn hóa có mất thông tin vào một tầng được giao nhiệm vụ bảo toàn nguồn. [SAP Learning: Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941)

Vì vậy bài dùng hai adapter độc lập trên cùng các dòng hợp lệ: RAW nhận magnitude+D/C, SIGNED nhận giá trị đã có dấu. Hai adapter phải tạo cùng payload đích khi hợp đồng tương đương; **không nối hai tập kết quả rồi cộng**, vì đó là hai cách nhìn cùng chứng từ.

Trong cả hai nhánh, `source` của K vẫn là namespace hệ gốc đã được bảo toàn, không phải tên aDSO trung gian. Danh tính object đang cung cấp dữ liệu và danh tính nghiệp vụ gốc cần có hai vị trí riêng trong hồ sơ. Nhánh SIGNED trong oracle chỉ nhận tám dòng đã chọn hợp lệ để đối chiếu adapter, không giả là một lần chạy DTP thứ hai.

## 3. Chốt danh tính biên và hợp đồng cardinality

Trước bảng trường, viết một phiếu biên có phiên bản. Với dữ liệu thật, các mục chưa có bằng chứng không được điền bằng tên đoán.

| Thuộc tính | Giá trị giả lập đã chốt | Ý nghĩa kiểm tra |
|---|---|---|
| Hồ sơ | `TRFN-LAB-001-v1` | Mọi phép so sánh gắn với cùng phiên bản quy tắc |
| Nguồn logic | `LAB_S4`, client `100` | Đây là namespace dữ liệu, không phải địa chỉ kết nối |
| Snapshot | `SRC-CUT-01` | Các bảng trong bài cùng điểm cắt giả lập |
| Mode nguồn | `FULL_CURRENT` | Một hiện trạng, không phải luồng before/after hoặc additive |
| Adapter RAW | `MAGNITUDE_DC_v1` | Độ lớn là chuỗi số nguyên không âm, dấu ở cờ D/C |
| Adapter SIGNED | `SIGNED_MINOR_v1` | Tiền và lượng đã có dấu; không áp dấu lần hai |
| Đích logic | `T_DETAIL_CURRENT_v1` | Đầu ra chi tiết, không tổng hợp trong biên này |
| Khóa K | `[source,client,company,year,doc,item,ledger]` | Cùng doc/item ở công ty hoặc ledger khác là dòng khác |
| Cardinality | Mỗi dòng ACCEPT tạo đúng một dòng | Không fan-out do join hoặc nhiều kết quả lookup |
| Bảng tra | `CHANNEL-L1`, hiệu lực theo posting day | Một kết quả duy nhất cho company+plant+ngày |
| Scope | company 1000/2000, period 202612 | Source/client được kiểm riêng, không coi là filter tùy ý |
| Kết luận cho fixture ban đầu | HOLD vì bốn dòng REJECT | Tám dòng ACCEPT đúng không làm bốn lỗi biến mất |

Mode `FULL_CURRENT` không có nghĩa target tự xóa mọi dòng vắng trong snapshot. Oracle không áp snapshot vào trạng thái lưu trước, không thực hiện Snapshot Support và không chứng minh nguồn hoàn chỉnh ngoài bộ 14 dòng được cấp. Nếu bài toán chuyển sang delta, phải có hợp đồng ảnh, thứ tự, xóa và cập nhật đích khác trước khi tái sử dụng bảng mapping.

Với một biên 1:1, phép tra cứu phải giữ cardinality: một dòng nguồn không được nhân thành hai dòng vì có hai dòng bảng tra trùng hiệu lực. Không sửa triệu chứng bằng `DISTINCT`, `MAX(channel)` hay lấy dòng đầu. Hành động phù hợp trong hồ sơ là báo lỗi bảng tra và chờ bằng chứng sửa đúng phiên bản.

Nếu thực sự cần split một nguồn ra nhiều dòng đích, cardinality và khóa phải đổi có chủ đích: mỗi nhánh có định danh, quy tắc phân bổ và phương trình bảo toàn riêng. Hồ sơ `TRFN-LAB-001-v1` không cho phép split, tổng hợp hoặc gộp bỏ dòng.

## 4. Lập bảng mapping như hợp đồng quy tắc

Từng quy tắc cần có nguồn, điều kiện, đầu ra, xử lý lỗi và phép thử. Tên rule kiểu SAP là lựa chọn triển khai cần xác minh theo release; không dùng tên rule làm thay định nghĩa nghiệp vụ.

| ID | Đích logic | Đầu vào | Quy tắc của bài | Khi không đạt |
|---|---|---|---|---|
| M01 | K | source/client/company/year/doc/item/ledger | Giữ chuỗi và đủ bảy thành phần, không đưa amount vào K | REJECT hoặc dừng packet nếu sai namespace |
| M02 | postingDay | `day` | Ngày Gregorian YYYYMMDD hợp lệ, giữ nguyên | `DATE` |
| M03 | period | `period`, postingDay | Kỳ lịch phải trùng YYYYMM của ngày trong lab | `PERIOD` |
| M04 | plant | `plant` | Giữ mã primitive string đã có, không trim ngầm | `PLANT` |
| M05 | channel | company+plant+postingDay, `CHANNEL-L1` | Đúng một dòng hiệu lực, không mặc định kênh | `LOOKUP_NONE` hoặc `LOOKUP_MULTI` |
| M06 | currency | `currency` | Chỉ VND/USD theo miền lab; không đổi đơn vị tiền | `CURRENCY` |
| M07 | amountMinor | RAW: magnitude+D/C | D→+, C→−, đúng một lần; giới hạn số nguyên lab | `AMOUNT_RAW` hoặc `DC` |
| M08 | amountMinor | SIGNED: signed amount | Giữ số nguyên có dấu đã chuẩn hóa, không dùng lại D/C | `AMOUNT_SIGNED` |
| M09 | material/unit | `material`, `unit` | M1/EA, M2/KG, M3/EA trong miền ví dụ | `MATERIAL_UNIT` |
| M10 | qtyMilli | RAW hoặc SIGNED quantity | RAW áp cùng dấu lab; SIGNED giữ dấu; không đổi unit | `QTY_RAW` hoặc `QTY_SIGNED` |
| M11 | rule/lookup | Hồ sơ biên | Ghi hằng `TRFN-LAB-001-v1` và `CHANNEL-L1` | Phiên bản packet khác làm dừng đối chiếu |
| M12 | sourceRef | `id` | Giữ tham chiếu dòng raw cho evidence, không biến thành K | `ID` hoặc `MANIFEST` |

`sourceRef`, viết gọn là `ref` trong oracle, giúp lần từ kết quả về dòng input nhưng không thay bảy thành phần K. Trong cơ sở dữ liệu thật, cách giữ provenance có thể nằm ở artifact hoặc lớp được phê duyệt khác; không giả rằng mọi cột logic trong oracle đều là trường vật lý của aDSO.

### 4.1. Direct Assignment chỉ đúng khi nghĩa tương đương

Một quy tắc chuyển thẳng thích hợp khi nguồn và đích có cùng nghĩa, định dạng và miền. Copy `doc="9001"` vẫn chưa đủ nếu mất `company` hoặc `ledger`. Copy một mã đã chuẩn hóa sang trường yêu cầu định dạng ngoài cũng chưa chắc đúng. Bảng mapping cần ghi rõ dữ liệu bên trái đã qua những bước nào.

Trong bài, các mã được giữ nguyên. Không dùng chuyển số cho item `001`, không tự thêm số không đầu cho mã thiếu, không uppercase vật liệu để gộp mã, không cắt chuỗi quá dài. Giá trị sai hợp đồng được thấy như lỗi thay vì bị “làm sạch” thành một giá trị hợp lệ khác.

### 4.2. Công thức và lookup phải có miền đầy đủ

Quy tắc dấu phải nói về cả zero, số âm đã có dấu và cờ ngoài miền. RAW `amount="-500", dc="D"` không được âm thầm chấp nhận vì “dấu cuối trông đúng”: đầu vào ấy vi phạm hợp đồng magnitude. SIGNED `amount="-20000"` lại hợp lệ theo hợp đồng khác.

Bảng tra của bài không phải master data SAP. Nó minh họa yêu cầu duy nhất theo khóa và thời gian. Không có kết quả và có nhiều kết quả là hai lỗi khác nhau; cả hai đều không được biến thành một `UNKNOWN` rồi gọi là đã nghiệm thu. Nếu nghiệp vụ muốn giữ UNKNOWN, phải định nghĩa trạng thái và cách báo cáo riêng, không chỉnh ngầm quy tắc M05.

### 4.3. Tiền và lượng không tách khỏi tham chiếu

`amountMinor` là số nguyên theo thang của lab: VND scale 0, USD scale 2. `qtyMilli` là một phần nghìn đơn vị được ghi trong từng dòng. Đây không phải khẳng định kiểu lưu nội bộ hoặc decimal shifting của SAP. Không chia mọi tiền cho 100, không cộng VND với USD, không cộng EA với KG, không cộng EA của các material khác nếu câu hỏi chưa cho phép.

SAP phân biệt chuyển đổi lúc báo cáo và trong Transformation; khi lưu kết quả chuyển đổi cần cân nhắc giữ cả giá trị gốc. Bài này **không chuyển đổi** tiền tệ hoặc đơn vị. Nếu cần quy đổi, hồ sơ mới phải nêu tiền/đơn vị đích, loại và ngày tỷ giá hoặc hệ số, làm tròn, dữ liệu tham chiếu và oracle độc lập. [SAP Learning: Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb)

## 5. Chọn dữ liệu và phân loại dòng phải đối soát được

Fixture có 14 dòng duy nhất theo ID. Chọn theo company và period trước khi kiểm các trường nghiệp vụ còn lại. Source/client không thuộc phép chọn này: trộn namespace khác vào packet làm dừng packet, vì nó không còn đúng phiếu biên.

Trong phạm vi đã chọn, dòng đạt tạo một ứng viên đích; dòng không đạt trả một mã REJECT theo thứ tự validator. Ngoài phạm vi trả FILTERED với lý do. Mã lỗi là mã của oracle, không phải thông báo SAP.

| Disposition | Có ứng viên đích? | Có tính vào tiền được nghiệm thu? | Evidence cần giữ |
|---|---|---|---|
| ACCEPT | Có, đúng một | Chỉ trong tập ACCEPT đã đối chiếu | ID, K, payload, phiên bản quy tắc/lookup |
| FILTERED | Không | Không, vì ngoài scope đã chốt | ID, điều kiện loại; không gọi là lỗi mapping |
| REJECT | Không | Không, nhưng vẫn là vấn đề trong scope | ID, mã lỗi, raw được bảo vệ, trách nhiệm xử lý |

Phương trình của bộ dữ liệu ban đầu là `14 = 8 ACCEPT + 2 FILTERED + 4 REJECT`. “Đã tạo đúng tám dòng” chỉ chứng minh một phần tập được cấp, không chứng minh lần chuyển đã hoàn tất yêu cầu. Hồ sơ bàn giao phải giữ kết luận HOLD cho bốn REJECT; không tự sửa nguồn hoặc giảm scope để làm báo cáo xanh.

Nếu nguồn có lỗi ở một trường không cần cho filter, dòng FILTERED trong oracle không được kiểm sâu trường đó. Vì thế kết luận hợp lệ là “ngoài phạm vi theo điều kiện đã đọc”, không phải “dòng hoàn toàn đúng”. Ngược lại, thiếu trường company hoặc period khiến không đánh giá được scope thì packet lỗi, không được xếp tùy tiện vào ngoài phạm vi.

Tùy release và cấu hình, SAP có cơ chế xử lý lỗi tại các giai đoạn khác nhau của luồng. Khả năng ghi dữ liệu hợp lệ hoặc cô lập dòng lỗi phải kiểm từ tài liệu đúng hệ thống; bảng disposition trong bài không tái hiện DTIS. [SAP BW/4HANA 2023 SPS00 Modeling User Guide, mục Handling Data Records with Errors](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=193)

## 6. Fixture TRFN-LAB-001-v1

### 6.1. Bảng tra CHANNEL-L1

Ngày hiệu lực dùng cận đóng ở cả hai đầu, không có khoảng chồng trong phiên bản này. Tất cả là dữ liệu tổng hợp.

| Company | Plant | From | To | Channel |
|---|---|---|---|---|
| 1000 | P1 | 20260101 | 20261231 | STORE |
| 1000 | P2 | 20260101 | 20261231 | ONLINE |
| 2000 | P1 | 20260101 | 20261231 | B2B |
| 2000 | P2 | 20260101 | 20261231 | EXPORT |

Không được tra plant đơn lẻ: P1 ở 1000 và P1 ở 2000 cho hai channel khác nhau. Không dùng “bảng tra mới nhất” không phiên bản trong lần chạy lại; thay lookup có thể làm phân bổ đổi dù tiền không đổi.

### 6.2. Dòng nguồn RAW

Mọi dòng có source=`LAB_S4`, client=`100`, year=`2026`. Bảng liệt kê các cột còn lại. `amount` và `qty` đều là **chuỗi số nguyên** trong adapter RAW; dấu chỉ nằm ở dc. Tên cột ngắn là tên fixture, không phải trường DataSource SAP chuẩn.

| ID | Company | Doc | Item | Ledger | Period | Day | Plant | Currency | Amount | DC | Material | Qty | Unit |
|---|---|---|---|---|---|---|---|---|---:|---|---|---:|---|
| R01 | 1000 | 9001 | 001 | 0L | 202612 | 20261201 | P1 | VND | 100000 | D | M1 | 2000 | EA |
| R02 | 1000 | 9001 | 002 | 0L | 202612 | 20261202 | P2 | VND | 20000 | C | M1 | 1000 | EA |
| R03 | 1000 | 9002 | 001 | 0L | 202612 | 20261203 | P1 | VND | 50000 | D | M2 | 3000 | KG |
| R04 | 1000 | 9003 | 001 | 0L | 202612 | 20261204 | P2 | VND | 0 | D | M1 | 0 | EA |
| R05 | 2000 | 9001 | 001 | 0L | 202612 | 20261205 | P1 | VND | 30000 | D | M1 | 500 | EA |
| R06 | 2000 | 9004 | 001 | 0L | 202612 | 20261206 | P2 | USD | 12500 | D | M3 | 2000 | EA |
| R07 | 2000 | 9004 | 002 | 0L | 202612 | 20261207 | P2 | USD | 2500 | C | M3 | 500 | EA |
| R08 | 1000 | 9001 | 001 | 2L | 202612 | 20261208 | P1 | VND | 1000 | D | M1 | 100 | EA |
| R09 | 3000 | 9005 | 001 | 0L | 202612 | 20261209 | P1 | VND | 999 | D | M1 | 100 | EA |
| R10 | 1000 | 9006 | 001 | 0L | 202611 | 20261120 | P1 | VND | 888 | D | M1 | 100 | EA |
| R11 | 1000 | 9007 | 001 | 0L | 202612 | 20261211 | PX | VND | 7000 | D | M1 | 100 | EA |
| R12 | 1000 | 9008 | 001 | 0L | 202612 | 20261212 | P1 | VND | -500 | D | M1 | 100 | EA |
| R13 | 1000 | 9009 | 001 | 0L | 202612 | 20260230 | P1 | VND | 6000 | D | M1 | 100 | EA |
| R14 | 1000 | 9010 | 001 | 0L | 202612 | 20261214 | P1 | ZZZ | 7000 | D | M1 | 100 | EA |

R09 không thuộc company scope; R10 không thuộc kỳ được chọn. R11 ở trong scope nhưng thiếu lookup. R12 vi phạm magnitude. R13 có ngày không tồn tại, không phải chỉ là ngày khác kỳ. R14 vi phạm miền tiền tệ. Các khoản ở bốn dòng lỗi không được “cộng ước” vào tổng đầu ra: chưa có payload đích hợp lệ để nghiệm thu.

### 6.3. Đầu ra kỳ vọng độc lập của tám dòng ACCEPT

K của mỗi dòng được chép đủ bảy thành phần từ bảng nguồn; các cột day/period/plant/material/unit giữ nguyên. Bảng sau chỉ nêu phần suy ra hoặc có dấu. Oracle bên dưới chứa cả payload đầy đủ dưới dạng literal, không gọi hàm biến đổi để tạo expected.

| Ref | K khác biệt cần chú ý | Channel | Currency | amountMinor | qtyMilli | Material/Unit |
|---|---|---|---|---:|---:|---|
| R01 | 1000/9001/001/0L | STORE | VND | 100000 | 2000 | M1/EA |
| R02 | 1000/9001/002/0L | ONLINE | VND | -20000 | -1000 | M1/EA |
| R03 | 1000/9002/001/0L | STORE | VND | 50000 | 3000 | M2/KG |
| R04 | 1000/9003/001/0L | ONLINE | VND | 0 | 0 | M1/EA |
| R05 | 2000/9001/001/0L | B2B | VND | 30000 | 500 | M1/EA |
| R06 | 2000/9004/001/0L | EXPORT | USD | 12500 | 2000 | M3/EA |
| R07 | 2000/9004/002/0L | EXPORT | USD | -2500 | -500 | M3/EA |
| R08 | 1000/9001/001/2L | STORE | VND | 1000 | 100 | M1/EA |

R01/R05 chứng minh cần company; R01/R08 chứng minh cần ledger; R01/R02 chứng minh cần item. R04 bằng không vẫn là một dòng hiện hữu. Không được bỏ R04 để giảm dữ liệu rồi viện dẫn tổng không đổi.

## 7. Tính tay các kiểm soát trước khi chạy mã

### 7.1. Tiền theo currency

VND = `100000 − 20000 + 50000 + 0 + 30000 + 1000 = 161000`, trên sáu dòng. USD = `12500 − 2500 = 10000` cent, trên hai dòng, tương đương 100,00 USD theo quy ước lab. Không có tổng tiền chung VND+USD.

| Company | Channel | Currency | Dòng | Tổng minor |
|---|---|---|---:|---:|
| 1000 | STORE | VND | 3 | 151000 |
| 1000 | ONLINE | VND | 2 | -20000 |
| 2000 | B2B | VND | 1 | 30000 |
| 2000 | EXPORT | USD | 2 | 10000 |

Nhóm STORE có R01/R03/R08, còn ONLINE có R02/R04. Nếu R01 giảm 1000 và R03 tăng 1000, cả tổng VND lẫn mọi tổng nhóm trong bảng đều không đổi. Chỉ so đầy đủ từng K/payload mới bắt được hai giá trị sai đó.

### 7.2. Lượng theo material và unit

| Material | Unit | Dòng | Tổng milli | Diễn giải trong lab |
|---|---|---:|---:|---|
| M1 | EA | 5 | 1600 | 1,600 EA, bao gồm lượng âm và zero |
| M2 | KG | 1 | 3000 | 3,000 KG |
| M3 | EA | 2 | 1500 | 1,500 EA |

Các ký hiệu thập phân trong diễn giải dùng dấu phẩy. `qtyMilli=1600` không phải 1600 EA. M1 và M3 cùng EA vẫn được giữ thành hai nhóm vì chúng đo hai vật liệu. Bài không quy đổi hoặc tổng hợp lượng thành một chỉ tiêu khác.

### 7.3. Phản chứng có con số cụ thể

| Ứng viên sai | Số dòng | Tiền vẫn đúng? | Kiểm tra quyết định |
|---|---:|---|---|
| Bỏ R04 zero | 7 | Vẫn 161000 VND/10000 USD-cent | Thiếu K; count ONLINE từ 2 xuống 1 |
| R01−1000, R03+1000 | 8 | Đúng cả bốn tổng nhóm | Hai payload changed |
| Đổi channel R01 từ STORE sang ONLINE | 8 | Tổng currency đúng | Hai bucket sai và một payload sai |
| Thay K R08 bằng ledger mới nhưng giữ tiền | 8 | Tổng currency và channel đúng | Một missing, một extra |
| Lặp R04 | 9 | Tiền và lượng không đổi | Duplicate K, multiplicity sai |
| Nguồn SIGNED bị áp C lần hai | 8 | Không: VND201000/USD15000-cent | R02/R07 đổi dấu; so adapter và expected |

Những phản chứng này không phải lời khuyên làm lỗi dữ liệu thật. Chúng là các bản sao trong bộ nhớ để đánh giá bộ kiểm tra có quá yếu hay không.

## 8. Oracle JavaScript tự chứa, chỉ trong bộ nhớ

Đoạn mã không đọc/ghi file, không dùng mạng và không có thư viện SAP. Có thể đọc như một đặc tả thực thi nhỏ. Phần `expectedTuples` được kê độc lập từ bảng đáp án; không gọi `transformRaw` hoặc `transformSigned` để sinh số chuẩn. Các giới hạn 10^12 và miền mã là của bài, không phải giới hạn vật lý SAP.

```javascript
"use strict";
let checks = 0;
function ok(x, label) { checks++; if (!x) throw Error("ASSERT:" + label); }
function fail(code) { throw Error(code); }
function canon(x) {
  if (Array.isArray(x)) return "[" + x.map(canon).join(",") + "]";
  if (x && typeof x === "object") return "{" + Object.keys(x).sort()
    .map(k => JSON.stringify(k) + ":" + canon(x[k])).join(",") + "}";
  return JSON.stringify(x);
}
const same = (a,b) => canon(a) === canon(b);
const clone = x => structuredClone(x);
function dense(a) {
  return Array.isArray(a) && Array.from({length:a.length}, (_,i) => i)
    .every(i => Object.prototype.hasOwnProperty.call(a,i));
}
function primitive(x, re, code) {
  if (typeof x !== "string" || !re.test(x)) fail(code);
}
function exactObject(o, fields, code) {
  if (!o || typeof o !== "object" || Array.isArray(o) ||
      !same(Object.keys(o).sort(), fields.slice().sort())) fail(code);
}
function integer(x, signed, code) {
  primitive(x, signed ? /^(0|-?[1-9][0-9]*)$/ : /^(0|[1-9][0-9]*)$/,code);
  const n=BigInt(x);
  if (n < -1000000000000n || n > 1000000000000n) fail(code);
  return n;
}
function validDay(s) {
  primitive(s,/^[0-9]{8}$/,"DATE");
  const y=Number(s.slice(0,4)), m=Number(s.slice(4,6)), d=Number(s.slice(6));
  const leap=y%4===0 && (y%100!==0 || y%400===0);
  const days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];
  if (y<1900 || y>2099 || m<1 || m>12 || d<1 || d>days[m-1]) fail("DATE");
}
const RULE="TRFN-LAB-001-v1", LOOKUP="CHANNEL-L1";
const baseFields="id source client company year doc item ledger period day plant currency amount qty material unit".split(" ");
const rawFields=[...baseFields,"dc"];
const keyFields="source client company year doc item ledger".split(" ");
const lookup=[
  ["1000","P1","20260101","20261231","STORE"],
  ["1000","P2","20260101","20261231","ONLINE"],
  ["2000","P1","20260101","20261231","B2B"],
  ["2000","P2","20260101","20261231","EXPORT"]
];
const sourceTuples=[
 ["R01","1000","9001","001","0L","202612","20261201","P1","VND","100000","D","M1","2000","EA"],
 ["R02","1000","9001","002","0L","202612","20261202","P2","VND","20000","C","M1","1000","EA"],
 ["R03","1000","9002","001","0L","202612","20261203","P1","VND","50000","D","M2","3000","KG"],
 ["R04","1000","9003","001","0L","202612","20261204","P2","VND","0","D","M1","0","EA"],
 ["R05","2000","9001","001","0L","202612","20261205","P1","VND","30000","D","M1","500","EA"],
 ["R06","2000","9004","001","0L","202612","20261206","P2","USD","12500","D","M3","2000","EA"],
 ["R07","2000","9004","002","0L","202612","20261207","P2","USD","2500","C","M3","500","EA"],
 ["R08","1000","9001","001","2L","202612","20261208","P1","VND","1000","D","M1","100","EA"],
 ["R09","3000","9005","001","0L","202612","20261209","P1","VND","999","D","M1","100","EA"],
 ["R10","1000","9006","001","0L","202611","20261120","P1","VND","888","D","M1","100","EA"],
 ["R11","1000","9007","001","0L","202612","20261211","PX","VND","7000","D","M1","100","EA"],
 ["R12","1000","9008","001","0L","202612","20261212","P1","VND","-500","D","M1","100","EA"],
 ["R13","1000","9009","001","0L","202612","20260230","P1","VND","6000","D","M1","100","EA"],
 ["R14","1000","9010","001","0L","202612","20261214","P1","ZZZ","7000","D","M1","100","EA"]
];
const tupleFields="id company doc item ledger period day plant currency amount dc material qty unit".split(" ");
const raw=sourceTuples.map(t=>Object.assign({source:"LAB_S4",client:"100",year:"2026"},
  Object.fromEntries(tupleFields.map((k,i)=>[k,t[i]]))));
const header={source:"LAB_S4",client:"100",snapshot:"SRC-CUT-01",mode:"FULL_CURRENT",
  rule:RULE,lookup:LOOKUP,complete:true,
  ids:["R01","R02","R03","R04","R05","R06","R07","R08","R09","R10","R11","R12","R13","R14"]};
const contractFingerprint=canon(header);

function common(r, table) {
  primitive(r.id,/^R[0-9]{2}$/,"ID");
  if (r.source!=="LAB_S4" || r.client!=="100") fail("SOURCE_SCOPE");
  primitive(r.company,/^[0-9]{4}$/,"KEY");
  primitive(r.period,/^[0-9]{6}$/,"PERIOD");
  primitive(r.year,/^[0-9]{4}$/,"KEY");
  primitive(r.doc,/^[0-9]{4}$/,"KEY");
  primitive(r.item,/^[0-9]{3}$/,"KEY");
  primitive(r.ledger,/^(0L|2L)$/,"KEY");
  validDay(r.day);
  if (r.year!==r.day.slice(0,4) || r.period!==r.day.slice(0,6)) fail("PERIOD");
  primitive(r.plant,/^P[A-Z0-9]$/,"PLANT");
  primitive(r.currency,/^(VND|USD)$/,"CURRENCY");
  primitive(r.material,/^M[123]$/,"MATERIAL_UNIT");
  if (typeof r.unit!=="string" || r.unit!==({M1:"EA",M2:"KG",M3:"EA"})[r.material]) fail("MATERIAL_UNIT");
  const matches=table.filter(x=>x[0]===r.company && x[1]===r.plant &&
    x[2]<=r.day && r.day<=x[3]);
  if (matches.length===0) fail("LOOKUP_NONE");
  if (matches.length!==1) fail("LOOKUP_MULTI");
  return {ref:r.id,key:keyFields.map(k=>r[k]),postingDay:r.day,period:r.period,
    plant:r.plant,channel:matches[0][4],currency:r.currency,
    material:r.material,unit:r.unit,rule:RULE,lookup:LOOKUP};
}
function transformRaw(r, table=lookup) {
  exactObject(r,rawFields,"RAW_SCHEMA");
  const t=common(r,table);
  const amount=integer(r.amount,false,"AMOUNT_RAW"), qty=integer(r.qty,false,"QTY_RAW");
  primitive(r.dc,/^(D|C)$/,"DC");
  const sign=r.dc==="D"?1n:-1n;
  return {...t,amountMinor:String(sign*amount),qtyMilli:String(sign*qty)};
}
function transformSigned(r, table=lookup) {
  exactObject(r,baseFields,"SIGNED_SCHEMA");
  const t=common(r,table);
  return {...t,amountMinor:String(integer(r.amount,true,"AMOUNT_SIGNED")),
    qtyMilli:String(integer(r.qty,true,"QTY_SIGNED"))};
}
function checkLookup(table) {
  if (!dense(table)) fail("LOOKUP_SCHEMA");
  for (const x of table) {
    if (!dense(x) || x.length!==5) fail("LOOKUP_SCHEMA");
    primitive(x[0],/^[0-9]{4}$/,"LOOKUP_SCHEMA");
    primitive(x[1],/^P[A-Z0-9]$/,"LOOKUP_SCHEMA");
    validDay(x[2]); validDay(x[3]);
    primitive(x[4],/^(STORE|ONLINE|B2B|EXPORT)$/,"LOOKUP_SCHEMA");
    if (x[2]>x[3]) fail("LOOKUP_SCHEMA");
  }
}
function selectLikeDtp(r) {
  primitive(r.company,/^[0-9]{4}$/,"SCOPE_FIELD");
  primitive(r.period,/^[0-9]{6}$/,"SCOPE_FIELD");
  if (!["1000","2000"].includes(r.company)) return "FILTER_COMPANY";
  if (r.period!=="202612") return "FILTER_PERIOD";
  return null;
}
function evaluate(rows, h=header, table=lookup) {
  if (canon(h)!==contractFingerprint || h.complete!==true) fail("CONTRACT");
  if (!dense(rows) || !dense(h.ids) || rows.length!==h.ids.length) fail("MANIFEST");
  checkLookup(table);
  const ids=[];
  for (const r of rows) {
    if (!r || typeof r!=="object" || Array.isArray(r)) fail("ROW_SCHEMA");
    primitive(r.id,/^R[0-9]{2}$/,"ID");
    if (r.source!==h.source || r.client!==h.client) fail("SOURCE_SCOPE");
    ids.push(r.id);
  }
  if (new Set(ids).size!==ids.length || !same(ids.slice().sort(),h.ids.slice().sort())) fail("MANIFEST");
  const result={accepted:[],filtered:[],rejected:[]};
  for (const r of rows) {
    const reason=selectLikeDtp(r);
    if (reason) { result.filtered.push({ref:r.id,reason}); continue; }
    try { result.accepted.push(transformRaw(r,table)); }
    catch (e) { result.rejected.push({ref:r.id,reason:e.message}); }
  }
  const keys=result.accepted.map(r=>canon(r.key));
  if (new Set(keys).size!==keys.length) fail("DUPLICATE_TARGET_KEY");
  for (const k of Object.keys(result)) result[k].sort((a,b)=>a.ref.localeCompare(b.ref));
  return result;
}
// Independent literal specification; no call to either adapter here.
const expectedTuples=[
 ["R01","1000","9001","001","0L","20261201","P1","STORE","VND","100000","M1","2000","EA"],
 ["R02","1000","9001","002","0L","20261202","P2","ONLINE","VND","-20000","M1","-1000","EA"],
 ["R03","1000","9002","001","0L","20261203","P1","STORE","VND","50000","M2","3000","KG"],
 ["R04","1000","9003","001","0L","20261204","P2","ONLINE","VND","0","M1","0","EA"],
 ["R05","2000","9001","001","0L","20261205","P1","B2B","VND","30000","M1","500","EA"],
 ["R06","2000","9004","001","0L","20261206","P2","EXPORT","USD","12500","M3","2000","EA"],
 ["R07","2000","9004","002","0L","20261207","P2","EXPORT","USD","-2500","M3","-500","EA"],
 ["R08","1000","9001","001","2L","20261208","P1","STORE","VND","1000","M1","100","EA"]
];
const expected=expectedTuples.map(t=>({ref:t[0],key:["LAB_S4","100",t[1],"2026",t[2],t[3],t[4]],
  postingDay:t[5],period:"202612",plant:t[6],channel:t[7],currency:t[8],amountMinor:t[9],
  material:t[10],qtyMilli:t[11],unit:t[12],rule:RULE,lookup:LOOKUP}));
const expectedDisposition={
  filtered:[{ref:"R09",reason:"FILTER_COMPANY"},{ref:"R10",reason:"FILTER_PERIOD"}],
  rejected:[{ref:"R11",reason:"LOOKUP_NONE"},{ref:"R12",reason:"AMOUNT_RAW"},
    {ref:"R13",reason:"DATE"},{ref:"R14",reason:"CURRENCY"}]
};
function buckets(rows,dimensions,value) {
  const b={};
  for (const r of rows) {
    const k=canon(dimensions.map(d=>d==="company"?r.key[2]:r[d]));
    if (!b[k]) b[k]={count:0,sum:0n};
    b[k].count++; b[k].sum+=BigInt(r[value]);
  }
  return Object.fromEntries(Object.entries(b).map(([k,v])=>[k,{count:v.count,sum:String(v.sum)}]));
}
function diff(actual, expectedRows=expected) {
  const a=new Map(), e=new Map();
  let duplicate=0;
  for (const r of actual) { const k=canon(r.key);if(a.has(k)) duplicate++;a.set(k,r); }
  for (const r of expectedRows) e.set(canon(r.key),r);
  return {duplicate,missing:[...e.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!e.has(k)).length,
    changed:[...e.keys()].filter(k=>a.has(k)&&!same(a.get(k),e.get(k))).length};
}
const initial=canon({raw,lookup,header});
const result=evaluate(raw);
ok(same(result.accepted,expected),"all eight literal payloads");
ok(same(result.filtered,expectedDisposition.filtered),"filtered IDs/reasons");
ok(same(result.rejected,expectedDisposition.rejected),"rejected IDs/reasons");
ok(raw.length===result.accepted.length+result.filtered.length+result.rejected.length,"14=8+2+4");
ok(same(diff(result.accepted),{duplicate:0,missing:0,extra:0,changed:0}),"full row diff");
const money={
 '["VND"]':{count:6,sum:"161000"},'["USD"]':{count:2,sum:"10000"}
};
const groups={
 '["1000","STORE","VND"]':{count:3,sum:"151000"},
 '["1000","ONLINE","VND"]':{count:2,sum:"-20000"},
 '["2000","B2B","VND"]':{count:1,sum:"30000"},
 '["2000","EXPORT","USD"]':{count:2,sum:"10000"}
};
const quantities={
 '["M1","EA"]':{count:5,sum:"1600"},'["M2","KG"]':{count:1,sum:"3000"},
 '["M3","EA"]':{count:2,sum:"1500"}
};
ok(same(buckets(expected,["currency"],"amountMinor"),money),"currency literal totals");
ok(same(buckets(expected,["company","channel","currency"],"amountMinor"),groups),"group literal totals");
ok(same(buckets(expected,["material","unit"],"qtyMilli"),quantities),"quantity literal totals");
// Same eight logical inputs in an already signed staging contract.
const signedTuples=[
 ["R01","100000","2000"],["R02","-20000","-1000"],["R03","50000","3000"],
 ["R04","0","0"],["R05","30000","500"],["R06","12500","2000"],
 ["R07","-2500","-500"],["R08","1000","100"]
];
const signed=signedTuples.map(([id,amount,qty])=>{
  const {dc,...r}=clone(raw.find(x=>x.id===id)); return {...r,amount,qty};
});
ok(same(signed.map(r=>transformSigned(r)),expected),"RAW and SIGNED equivalent payloads");
const doubleSign=clone(expected);
for (const r of doubleSign.filter(x=>["R02","R07"].includes(x.ref))) {
  r.amountMinor=String(-BigInt(r.amountMinor));r.qtyMilli=String(-BigInt(r.qtyMilli));
}
ok(same(buckets(doubleSign,["currency"],"amountMinor"),{
 '["VND"]':{count:6,sum:"201000"},'["USD"]':{count:2,sum:"15000"}}),"double sign counterexample");
ok(diff(doubleSign).changed===2,"double sign detected");
const zeroMissing=expected.filter(r=>r.ref!=="R04");
ok(same(buckets(zeroMissing,["currency"],"amountMinor")['["VND"]'].sum,"161000"),"zero omission keeps sum");
ok(diff(zeroMissing).missing===1,"zero omission detected");
const offset=clone(expected);offset[0].amountMinor="99000";offset[2].amountMinor="51000";
ok(same(buckets(offset,["company","channel","currency"],"amountMinor"),groups),"offset keeps every money group");
ok(diff(offset).changed===2,"offset payload detected");
const wrongChannel=clone(expected);wrongChannel[0].channel="ONLINE";
ok(same(buckets(wrongChannel,["currency"],"amountMinor"),money),"channel error keeps currency totals");
ok(!same(buckets(wrongChannel,["company","channel","currency"],"amountMinor"),groups),"channel group detects error");
const replaced=clone(expected);replaced[7].key[6]="3L";
ok(same(diff(replaced),{duplicate:0,missing:1,extra:1,changed:0}),"key substitution detected");
ok(diff([...expected,clone(expected[3])]).duplicate===1,"duplicate zero detected");
function throwsCode(fn,code,label) {
  let found="NO_ERROR";try{fn();}catch(e){found=e.message;}
  ok(found===code,label+":"+found);
}
function rejectVariant(change,code,label) {
  const rows=clone(raw);change(rows);const before=canon(rows);
  const r=evaluate(rows);
  ok(r.rejected.some(x=>x.ref==="R01"&&x.reason===code),label);
  ok(canon(rows)===before,label+" input unchanged");
}
rejectVariant(r=>r[0].amount=100000,"AMOUNT_RAW","number is not string");
rejectVariant(r=>r[0].currency=["VND"],"CURRENCY","currency array");
rejectVariant(r=>r[0].item=1,"KEY","numeric key");
rejectVariant(r=>r[0].amount="1.5","AMOUNT_RAW","decimal magnitude");
rejectVariant(r=>r[0].amount="1000000000001","AMOUNT_RAW","lab overflow");
rejectVariant(r=>r[0].dc="X","DC","unknown sign");
rejectVariant(r=>r[0].unit="KG","MATERIAL_UNIT","wrong material unit");
rejectVariant(r=>r[0].day="20261130","PERIOD","day period mismatch");
rejectVariant(r=>{delete r[0].qty;},"RAW_SCHEMA","missing required field");
rejectVariant(r=>r[0].currency=new String("VND"),"CURRENCY","boxed currency");
const duplicatedLookup=[...clone(lookup),clone(lookup[0])];
const multi=evaluate(raw,header,duplicatedLookup);
ok(same(multi.rejected.filter(r=>r.reason==="LOOKUP_MULTI").map(r=>r.ref),
  ["R01","R03","R08","R12"]),"ambiguous lookup IDs, with validation order");
throwsCode(()=>evaluate(raw,{...header,complete:false}),"CONTRACT","incomplete manifest");
throwsCode(()=>evaluate(raw,{...header,mode:"DELTA"}),"CONTRACT","mode changed");
throwsCode(()=>evaluate(raw.slice(1)),"MANIFEST","missing source ID");
const sparse=clone(raw);delete sparse[0];
throwsCode(()=>evaluate(sparse),"MANIFEST","sparse packet");
const cross=clone(raw);cross[0].client="200";
throwsCode(()=>evaluate(cross),"SOURCE_SCOPE","cross namespace");
const duplicateKey=clone(raw);duplicateKey[7].ledger="0L";
throwsCode(()=>evaluate(duplicateKey),"DUPLICATE_TARGET_KEY","target key collision");
const wrongLookup=clone(lookup);wrongLookup[0][2]="20261301";
throwsCode(()=>evaluate(raw,header,wrongLookup),"DATE","invalid lookup date");
const signedWithDc={...clone(signed[1]),dc:"C"};
throwsCode(()=>transformSigned(signedWithDc),"SIGNED_SCHEMA","raw indicator cannot leak into signed adapter");
const signedBad={...clone(signed[0]),amount:"-0"};
throwsCode(()=>transformSigned(signedBad),"AMOUNT_SIGNED","noncanonical signed zero");
throwsCode(()=>transformSigned({...clone(signed[0]),source:undefined}),"SOURCE_SCOPE","signed namespace required");
throwsCode(()=>transformSigned({...clone(signed[0]),id:1}),"ID","signed provenance type");
ok(canon({raw,lookup,header})===initial,"all supplied fixtures unchanged");
console.log("PASS",checks,"checks; 14=8+2+4; VND161000 / USD10000 cent; HOLD four rejects");
```

### 8.1. Hiểu thứ tự kiểm tra trước khi suy mã lỗi

Một dòng có nhiều lỗi chỉ trả lỗi đầu tiên của validator. Trong mã trên, kiểm ngày và miền diễn ra trước lookup, lookup diễn ra trước magnitude. Ví dụ R13 đã sai ngày nên không bao giờ tới bước tra kênh. Thứ tự đó là hợp đồng oracle, không phải bảo đảm về thứ tự thông báo của runtime SAP.

Hàm `evaluate` tạo object kết quả mới, không cập nhật dữ liệu đầu vào hoặc một đích lưu bền. Các lỗi cấp packet như thiếu manifest, namespace không khớp hoặc trùng K làm lời gọi thất bại. Các lỗi cấp dòng tạo REJECT theo chính sách lab. Không suy rằng SAP sẽ thực hiện cùng chính sách nguyên tử hoặc tiếp tục xử lý giống hàm này.

### 8.2. Điều chưa được chứng minh

Oracle không xác nhận source fields thật, kiểu DDIC, conversion exit, decimal shifting, quyền đọc bảng tra, hiệu năng lookup, package ordering, concurrency, durability hoặc behavior activation. Nó cũng không chứng minh tính đầy đủ của nguồn ngoài manifest giả lập, không tái hiện request/run/package, DTP error handling, delta mode hoặc change log.

`complete=true` trong header là dữ kiện giả lập được cấp, không phải phép tự chứng nhận nguồn hoàn chỉnh. Với dữ liệu thật, cần bằng chứng phạm vi và snapshot từ quy trình được phép. Một manifest đúng số ID nhưng kê từ tập đã thiếu cũng không chứng minh rằng toàn bộ giao dịch nghiệp vụ đã có mặt.

## 9. Đối chiếu qua từng biên, không bỏ qua disposition

Một bản bàn giao đúng phải chỉ ra lỗi nằm trước hay trong hay sau Transformation. Có thể dùng năm artifact logic:

| Artifact | Nội dung phải giữ | Kiểm tra độc lập |
|---|---|---|
| S0 | 14 dòng nguồn, tuple nguồn, snapshot | ID duy nhất, tập ID khớp manifest, namespace đúng |
| S1 | 12 dòng trong scope và hai lý do filter | R09/R10 ra đúng lý do, không tự mở company/kỳ |
| S2 | Tám payload hợp lệ, bốn REJECT | Đúng ref, mã lỗi, quy tắc liên quan |
| S3 | Tập ứng viên chi tiết đích | Tám K duy nhất, từng trường khớp expected |
| S4 | Bốn bucket tiền và ba bucket lượng | Count cùng sum, không cộng chéo đơn vị |

S1 có 12 dòng vì `14−2=12`; S2 chỉ có tám payload vì còn bốn REJECT. Không được so trực tiếp “14 nguồn phải bằng tám đích” rồi kết luận mất sáu dòng, cũng không được coi sáu dòng không ra đích là cùng một loại “bị lọc”.

Nếu mọi payload S2 đúng mà S3 trong một hệ thống thật sai, cần evidence về cập nhật đích, cấu hình khóa và trạng thái request/activation. Nếu S1 đã sai, không sửa công thức amount để bù. Nếu S4 đúng mà S3 sai, bộ tổng kiểm soát đang quá yếu. Bài chỉ xác định loại evidence cần bổ sung; không tự thao tác hệ thống thật.

Giữ raw với quyền và vòng đời phù hợp, không mặc định lưu vô thời hạn. Evidence cho người rà soát chỉ chứa dòng cần thiết; không đưa credentials hoặc nội dung bị hạn chế vào log. Người xem báo cáo tổng hợp không tự được quyền xem mọi dòng raw chỉ vì có liên kết truy vết.

## 10. Runtime, package và lỗi: phần của thiết kế cần xác minh riêng

Một quy tắc logic đúng trên JavaScript không bảo đảm cùng kết quả khi chuyển runtime. SAP chỉ ra khác biệt giữa ABAP và SAP HANA runtime, như chuyển kiểu và xử lý phép tính. Vì vậy phiên bản Transformation, kiểu trường, công thức, rounding/truncation và dữ liệu biên phải có bộ đối chiếu riêng trước khi nhận một triển khai là tương đương. [SAP Learning: Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731)

Không dùng `Number` cho chuỗi tiền lớn rồi đổi lại BigInt, vì đã có thể mất chính xác trước khi kiểm. Oracle đọc chuỗi nguyên trực tiếp vào BigInt trong miền lab. Cách đó không thay cho kiểm precision/scale của trường nguồn–đích trong SAP.

Lookup của bài là một mảng nhỏ, bất biến. Nếu triển khai lookup ở mỗi package mà bảng tham chiếu đổi giữa chừng, cùng một rule revision vẫn có thể cho phân bổ không đồng nhất. Hồ sơ cần nói rõ phiên bản/điểm cắt tham chiếu và quy tắc chạy lại, thay vì mặc định “đọc được” là “đọc đúng phiên bản”.

Không viết công thức phụ thuộc tổng cả ngày trên một package tùy ý rồi giả định chia package không đổi kết quả. Hợp đồng hiện tại chỉ xử lý từng dòng và kiểm K trên toàn tập lab. Các phép phân bổ, xếp hạng, cộng dồn hoặc xử lý theo nhóm cần hợp đồng nhóm và kiểm chứng khi chia/gộp package riêng. Trong mô hình thật, cơ chế grouping được chọn phải đúng release và mode, không tự suy từ tên semantic key.

Tài liệu về tùy chọn rule và conversion cần đối chiếu đúng phiên bản BW/4HANA. Trang Help có đường dẫn `latest` không đóng băng một release; không lấy ví dụ cũ để khẳng định mọi runtime hiện tại hỗ trợ cùng một tổ hợp. Bản PDF được kiểm tra mang nhãn 2023 SPS00, mục 4.15.5 mô tả rule type và các trường ánh xạ của lookup; nó là tham chiếu theo phiên bản, không phải chứng nhận landscape hiện tại. [SAP BW/4HANA 2023 SPS00 Modeling User Guide: Editing Rule Details, trang 503](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=503)

## 11. Sản phẩm mẫu: hồ sơ ánh xạ đầu-cuối TRFN-LAB-001-v1

Một hồ sơ không chỉ là bảng source→target. Dùng mẫu sau để người nhận hiểu điều gì đã chốt và điều gì còn chờ:

1. **Danh tính:** tuple nguồn–đích, revision, snapshot, ngày lập hồ sơ và người chịu trách nhiệm theo vai trò.
2. **Grain/mode:** ý nghĩa một dòng, K, RAW hay SIGNED, FULL hiện trạng hay delta có hợp đồng riêng.
3. **Selection:** điều kiện chọn và thứ tự phân loại, các trường bắt buộc để đánh giá scope.
4. **Rules:** ID M01–M12, nguồn dữ kiện, định nghĩa target, miền, null/zero, lỗi, ví dụ biên.
5. **Reference:** lookup version, khóa đầy đủ, khoảng hiệu lực, cách xử lý 0/1/n kết quả.
6. **Cardinality:** 1:1 trong biên này, duplicate K không được âm thầm gộp; nếu split thì lập hồ sơ mới.
7. **Controls:** tập K/payload expected độc lập, disposition, tiền/đơn vị và các phản chứng.
8. **Evidence boundary:** PASS logic fixture; chưa kiểm metadata, runtime, quyền và persistence thật.

Với fixture ban đầu, kết luận ngắn có thể viết:

> TRFN-LAB-001-v1 trên SRC-CUT-01 phân loại đủ 14 ID thành 8 ACCEPT, 2 FILTERED, 4 REJECT. Tám ứng viên có K/payload khớp bảng chuẩn, VND161000 và USD10000 cent được đối chiếu riêng, bốn bucket tiền và ba bucket lượng khớp. Adapter SIGNED và RAW tương đương trên tám dòng hợp lệ. Kết luận toàn phạm vi vẫn HOLD do R11–R14 chưa có payload hợp lệ; chưa xác nhận bất kỳ metadata, quyền, tải hoặc runtime SAP nào.

Không đổi lookup hoặc amount của dòng lỗi ngay trong hồ sơ này. Nếu nhận được bản sửa hợp lệ, cần giữ liên hệ raw gốc, revision bản sửa, bằng chứng phê duyệt và expected mới. Không ghi đè mất lý do vì sao lần trước HOLD, cũng không chép kết quả chạy sai thành số chuẩn mới.

### 11.1. Hồ sơ đã điền cho bộ dữ liệu ban đầu

Người rà soát giả lập nhận S0, bảng CHANNEL-L1 và hợp đồng M01–M12, nhưng không nhận metadata hoặc kết quả chạy SAP thật. Sản phẩm bàn giao dưới đây nối được đầu vào, phép chọn, biến đổi, đối chiếu và kết luận; không phải một đề nghị tự tạo Transformation trên tenant.

| Trường bàn giao | Giá trị đã chốt cho case | Bằng chứng hoặc điều còn chờ |
|---|---|---|
| Danh tính biên | TRFN-LAB-001-v1; SRC-CUT-01; LAB_S4/client100 → T_DETAIL_CURRENT_v1 | Tên logic giả lập; metadata nguồn/đích thật CHƯA XÁC MINH |
| Grain và K | Một current item; K=source/client/company/year/doc/item/ledger | Tám K ACCEPT duy nhất; R01/R05, R01/R08 và R01/R02 không bị gộp |
| Nguồn và mode | FULL_CURRENT; RAW=MAGNITUDE_DC_v1; SIGNED_MINOR_v1 là đối chiếu tương đương | Không nối hai adapter; không suy thành delta hoặc Snapshot Support |
| Trách nhiệm lựa chọn | company1000/2000 và period202612; kiểm namespace trước phép chọn | R09 FILTER_COMPANY; R10 FILTER_PERIOD; không tuyên bố hai dòng này đã qua mọi rule |
| Trách nhiệm biến đổi | M01–M12; giữ mã, áp dấu một lần, không conversion, cardinality1:1 | M05 tra company+plant+postingDay trên CHANNEL-L1; 0/n kết quả là lỗi |
| Phân hoạch toàn tập | 14=8 ACCEPT+2 FILTERED+4 REJECT; trong scope12=8+4 | R11 LOOKUP_NONE; R12 AMOUNT_RAW; R13 DATE; R14 CURRENCY |
| Nghiệm thu chi tiết | S3 có 8 K; duplicate/missing/extra/changed đều0 so với literal | Giữ ref và mọi payload; R04 zero vẫn có mặt |
| Tiền và lượng | VND6 dòng/161000; USD2 dòng/10000 cent; bốn nhóm ở mục7.1 | M1/EA5 dòng/1600, M2/KG1/3000, M3/EA2/1500 milli; không có tổng chéo đơn vị |
| Phản chứng | Double-sign, offset, thiếu zero, thay K, trùng zero và sai channel bị bắt | PASS của oracle chỉ dành cho các kiểm logic trong bộ nhớ |
| Quyết định và trách nhiệm | PASS_LOGIC_ACCEPTED_ONLY; toàn scope HOLD R11–R14 | Vai trò giả lập Mapping Reviewer giữ hồ sơ; chủ dữ liệu cần cung cấp bản sửa/evidence trước revision mới |
| Giới hạn bàn giao | Metadata/runtime/persistence/activation/quyền/hiệu năng SAP CHƯA XÁC MINH | Không có thao tác kết nối, nạp, sửa, triển khai hoặc phát hành thật |

### 11.2. Vì sao chọn thiết kế này?

1. **Tách selection khỏi tạo giá trị.** Nếu R09 vào tập chọn, lỗi ở S0→S1; sửa dấu tại M07 không khôi phục phạm vi đúng. Các biên có artifact riêng nên không cần đoán từ một tổng sai.
2. **Tách hai hợp đồng dấu thay vì dùng công thức chung.** RAW R02 cần C×20000 thành−20000; SIGNED R02 cần giữ−20000. Adapter riêng và expected chung chứng minh tương đương mà không đếm chứng từ hai lần.
3. **Giữ chi tiết 1:1 và K đủ namespace.** R01/R05 trùng doc/item nhưng khác company, nên không phải cùng dòng; không tổng hợp sớm giúp người rà soát còn thấy rõ va chạm company/item/ledger.
4. **Chốt lookup version và cardinality.** Lấy dòng đầu khi có nhiều kết quả làm kết quả phụ thuộc thứ tự. LOOKUP_MULTI buộc hồ sơ bộc lộ bất định thay vì tạo một channel có vẻ hợp lệ.
5. **Giữ hai tầng phán quyết.** Tám ACCEPT có thể đúng hoàn toàn nhưng bốn REJECT trong scope vẫn chưa giải quyết. Tách PASS phần đã chứng minh khỏi HOLD toàn tập ngăn một bản đồ trường đúng bị báo thành luồng đã hoàn tất.

### 11.3. Ngoại lệ và tiêu chí nghiệm thu

Nếu CHANNEL-L1 có hai dòng 1000/P1 cùng hiệu lực, giữ LOOKUP_MULTI cho R01/R03/R08/R12 theo thứ tự validator; không dùng DISTINCT hoặc lấy dòng đầu. Nếu thiếu trường company/period hoặc namespace không khớp, không phân loại dòng thành FILTERED để tiếp tục: packet đã thiếu cơ sở đánh giá. Nếu có bản sửa R11–R14, hồ sơ v1 vẫn ghi HOLD; phải lập revision và expected mới với provenance/phê duyệt thích hợp thay vì viết đè lịch sử.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ14 ID và header SRC-CUT-01 đúng phiên bản | Đánh giá nhánh RAW theo scope và M01–M12 | Đúng8 ACCEPT/2 FILTERED/4 REJECT và từng ref/reason đã kê |
| AC2 | Tám ACCEPT và expected literal độc lập | So K, multiplicity và toàn payload trước cộng nhóm | Đủ8 K; duplicate/missing/extra/changed đều0; R04 zero còn |
| AC3 | S3 đã khớp từng dòng | Tính các kiểm soát theo đúng dimensions | VND161000/USD10000 cent, bốn nhóm tiền và ba nhóm lượng đúng mục7; không cộng chéo |
| AC4 | Tám dòng SIGNED biểu diễn cùng chứng từ hợp lệ | Áp adapter SIGNED độc lập với RAW | Payload bằng expected; R02/R07 giữ âm; không nối hai output thành16 chứng từ |
| AC5 | Lookup trùng hiệu lực hoặc packet thiếu basis scope | Đánh giá lại các bản sao fixture độc lập | LOOKUP_MULTI đúng dòng, hoặc packet lỗi; không mặc định/che lỗi và không sửa input gốc |
| AC6 | R11–R14 chưa có bản sửa/evidence mới | Lập phiếu bàn giao sau khi các kiểm logic PASS | PASS_LOGIC_ACCEPTED_ONLY và HOLD toàn scope cùng xuất hiện; SAP/quyền/runtime vẫn CHƯA XÁC MINH |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả có thể thấy | Cách chỉnh hồ sơ |
|---|---|---|
| Coi DTP filter là Transformation rule tạo giá trị | Không phân biệt sai phạm vi với sai payload | Tách điều kiện chọn, rule và evidence từng biên |
| Sao chép RAW mapping sang nguồn đã SIGNED | Cờ C áp lần hai làm tiền âm thành dương | Ghi hợp đồng nguồn và adapter cụ thể |
| Tra plant nhưng quên company | P1 của hai công ty bị gán chung kênh | Đưa đầy đủ lookup key vào M05 |
| Lấy dòng lookup đầu tiên khi có nhiều kết quả | Sai phân bổ tùy thứ tự dữ liệu | Báo LOOKUP_MULTI, kiểm hiệu lực và version |
| Biến mọi lỗi thành zero | Tổng giảm nhưng không biết dòng nào hỏng | Giữ disposition và lỗi, không ngầm sửa nghĩa |
| Bỏ dòng zero để “tối ưu” | R04 biến mất dù tổng tiền không đổi | Nghiệm thu tập K và multiplicity |
| Chỉ so bốn tổng nhóm | Sai bù R01/R03 không bị phát hiện | So từng K/payload với expected độc lập |
| Gộp hoặc DISTINCT khi trùng đích | Che mất khóa hoặc cardinality sai | Dừng tại duplicate K, xác minh grain |
| Áp cùng decimal scale cho mọi currency | VND có thể bị chia sai 100 lần | Giữ reference và quy ước scale đã xác minh |
| Ghi “DTP thành công nên dữ liệu đầy đủ” | Bốn REJECT có thể bị quên | Giữ HOLD và toàn phương trình disposition |

## Bài thực hành

### Bài 1. Phân trách nhiệm theo biên

Đầu vào là ba thay đổi độc lập: bỏ filter company; đổi dấu R02 thành dương; giữ tám payload đúng nhưng một hệ thống đích hiển thị dữ liệu cũ. Hãy chỉ ra biên cần evidence trước, artifact S0–S4 liên quan và điều không được sửa để bù lỗi.

Đầu ra: bảng ba hàng, mỗi hàng có biên, evidence và một hành động không được tự làm. Không yêu cầu chạy SAP.

### Bài 2. Viết lại M05 đầy đủ

Đầu vào: bảng CHANNEL-L1 và đề xuất “channel=lookup(plant), không thấy thì STORE”. Hãy dùng R01/R05/R11 để phản bác. Sau đó thêm bản sao dòng 1000/P1 vào bảng tra và nêu những dòng nào bị LOOKUP_MULTI trước khi tới kiểm magnitude.

Đầu ra: quy tắc lookup có khóa/thời gian/cardinality/ngoại lệ và danh sách ID dự đoán. Phải xét thứ tự validator, không chỉ đếm plant P1.

### Bài 3. Tự tính đầu ra và disposition

Đầu vào: 14 dòng RAW, scope và M01–M12. Tự viết disposition từng ID, tính tiền theo currency và bốn nhóm company/channel/currency; tính lượng theo material/unit.

Đầu ra: phương trình số dòng, hai bucket tiền, bốn bucket báo cáo, ba bucket lượng và quyết định toàn phạm vi. Không cộng tiền của bốn REJECT thành một “tổng dự kiến”.

### Bài 4. Hai nguồn, một ý nghĩa

Đầu vào: RAW R02/R07 và SIGNED R02 amount=-20000/qty=-1000, R07 amount=-2500/qty=-500. Hãy nêu đầu ra đúng của từng adapter. Nếu áp C lần hai trên nguồn SIGNED của cả tám dòng, tính VND/USD và số payload changed.

Đầu ra: bảng hai dòng âm, số kiểm soát double-sign và giải thích tại sao không concatenate hai adapter như hai tập giao dịch riêng.

### Bài 5. Phát hiện lỗi mà tổng không bắt được

Đầu vào là sáu ứng viên sai độc lập ở mục 7.3. Hãy xác định bộ kiểm tối thiểu để bắt từng ứng viên. Với ca bù R01−1000/R03+1000, phải chỉ rõ những tổng nào vẫn khớp.

Đầu ra: bảng count/currency-bucket/group-bucket/full-row-diff và kết luận; không tự chỉnh expected theo ứng viên.

### Bài 6. Sửa hợp đồng thay vì che lỗi

Đầu vào: người gửi đề nghị đổi `LOOKUP_NONE` thành channel UNKNOWN, chấp nhận RAW amount âm và dùng ngày 19000101 khi ngày sai. Bạn chưa có phê duyệt nghiệp vụ cho ba thay đổi.

Đầu ra: ba quyết định HOLD hoặc REJECT theo hồ sơ v1, phần cần người phụ trách làm rõ, cùng ít nhất hai phép thử sẽ cần cho một revision mới nếu chính sách thật sự đổi.

### Bài 7. Đánh giá oracle

Đầu vào: mã kiểm thử và thông báo PASS. Hãy giải thích vì sao PASS vẫn không chứng minh: đầy đủ nguồn SAP thật, adapter delta đúng, activation đúng, quyền người xem báo cáo hoặc kết quả tương đương giữa ABAP/HANA runtime.

Đầu ra: ít nhất năm dòng evidence còn thiếu, mỗi dòng gắn một kết luận không được nói. Phân biệt failed-batch trong hàm thuần với transaction SAP.

### Bài 8. Soạn phiếu bàn giao

Đầu vào: kết quả fixture ban đầu, không có bản sửa R11–R14 và không có metadata thật. Viết phiếu tối đa 15 dòng nêu scope/snapshot/rule/lookup, source contract, cardinality, disposition, K/payload, tiền/lượng, phản chứng và blockers.

Đầu ra không được có câu “đã nạp SAP”, “đã activation”, “đã đo hiệu năng” hoặc “đã được phép phát hành”. Dùng PASS cho phần đã chứng minh và HOLD cho phần chưa xong trong cùng phiếu.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho tám bài thực hành</summary>

### Bài 1

| Thay đổi độc lập | Biên và evidence cần kiểm trước | Không tự làm để bù |
|---|---|---|
| Bỏ filter company | S0→S1; điều kiện chọn, danh sách ID và R09 ngoài scope | Không đổi công thức tiền để bù dòng công ty3000 |
| R02 thành tiền dương | S1→S2; hợp đồng RAW, M07 và payload R02 | Không bỏ R02 hoặc đổi scope để che số tăng |
| Đích hiển thị cut cũ dù ứng viên đúng | S2/S3→đích/reporting; request lineage, trạng thái đích và cut có bằng chứng thật | Không tự chạy lại load, activation hoặc sửa raw |

Ba trường hợp có nguyên nhân ở ba biên khác nhau; oracle không cung cấp evidence vận hành thật cho trường hợp thứ ba.

### Bài 2

Khóa tra là company+plant+postingDay nằm trong khoảng hiệu lực của CHANNEL-L1; phải có đúng một kết quả. R01 1000/P1→STORE, R05 2000/P1→B2B, R11 1000/PX→LOOKUP_NONE. Không mặc định STORE. Nếu thêm bản sao 1000/P1, các dòng qua kiểm ngày/miền tới lookup với tổ hợp đó là R01, R03, R08, R12; chúng bị LOOKUP_MULTI. R13 bị DATE trước lookup; R14 bị CURRENCY trước lookup. R10 đã FILTER_PERIOD, R09 FILTER_COMPANY. Vì vậy có bốn LOOKUP_MULTI, không phải tất cả dòng có P1.

### Bài 3

R01–R08 ACCEPT; R09 FILTER_COMPANY, R10 FILTER_PERIOD; R11 LOOKUP_NONE, R12 AMOUNT_RAW, R13 DATE, R14 CURRENCY. `14=8+2+4`, trong scope 12=8+4. Tiền: VND sáu dòng/161000, USD hai dòng/10000 cent. Bốn bucket lần lượt STORE3/151000 VND, ONLINE2/−20000 VND, B2B1/30000 VND, EXPORT2/10000 USD-cent, theo company như mục 7.1. Lượng M1/EA5 dòng/1600 milli, M2/KG1/3000, M3/EA2/1500. Phần ACCEPT khớp; toàn phạm vi HOLD bốn REJECT.

### Bài 4

| Ref | RAW magnitude+D/C → amountMinor / qtyMilli | SIGNED → amountMinor / qtyMilli |
|---|---|---|
| R02 | C×20000 / C×1000 → −20000 / −1000 | Giữ −20000 / −1000 |
| R07 | C×2500 / C×500 → −2500 / −500 | Giữ −2500 / −500 |

RAW áp C lên magnitude; SIGNED giữ giá trị âm. Double-sign đổi R02 thành +20000, R07 thành +2500; VND tăng40000 thành201000, USD tăng5000 thành15000 cent, changed=2. Hai adapter mô tả hai cách biểu diễn cùng chứng từ; nối cả hai gây đếm đôi, không tạo thêm bằng chứng nghiệp vụ.

### Bài 5

| Ứng viên độc lập | Count | Currency sum | Sum từng nhóm tiền | Full-row/multiplicity và kết luận |
|---|---:|---|---|---|
| Bỏ R04 | 7, sai | Đúng | Đúng tiền, sai count ONLINE | missing1 → FAIL; kiểm tập K/count bắt được |
| Offset R01/R03 | 8, đúng | Đúng | Đúng cả count/sum bốn nhóm | changed2 → FAIL; phải kiểm payload |
| Đổi channel R01 | 8, đúng | Đúng | STORE/ONLINE sai | changed1 → FAIL; kiểm nhóm hoặc payload bắt được |
| Thay K R08 | 8, đúng | Đúng | Đúng cả count/sum | missing1/extra1/changed0 trên giao K → FAIL |
| Lặp R04 | 9, sai | Đúng | Đúng tiền, sai count ONLINE | duplicate1 → FAIL; kiểm multiplicity bắt được |
| Double-sign | 8, đúng | VND201000/USD15000 cent, sai | ONLINE/EXPORT sai | changed2 → FAIL; tiền hoặc payload bắt được |

Vì vậy cần cả multiplicity, tập K và full payload, không chọn một tổng làm bằng chứng duy nhất. Với ca offset, ngay cả số dòng và mọi count/sum nhóm tiền đều khớp nhưng hai đóng góp chi tiết vẫn sai.

### Bài 6

V1 giữ LOOKUP_NONE, AMOUNT_RAW và DATE tương ứng; không tự tạo UNKNOWN, diễn giải lại magnitude hoặc bịa ngày. Muốn đổi phải chốt cách người xem phân biệt UNKNOWN với một kênh thật, cách nguồn báo đã-signed và quy tắc ngày thiếu so với ngày không hợp lệ. Revision mới cần ca lookup0/1/n, ngày null/invalid/boundary, magnitude so với signed và phản chứng không vô tình áp dấu hai lần. Cần expected và các bucket mới được phê duyệt độc lập, không lấy kết quả hàm sửa làm chuẩn.

### Bài 7

| Evidence còn thiếu | Kết luận không được nói chỉ từ PASS |
|---|---|
| Tập nguồn tham chiếu đáng tin, scope/snapshot và hợp đồng provider thật | Không nói nguồn SAP đã giao đủ; manifest lab không tự chứng nhận nguồn |
| Delta mode/record modes/order/delete của provider và cập nhật đích | Không nói adapter FULL_CURRENT đã kiểm chứng DELTA |
| Request lineage, persistence và trạng thái activation/đích thật | Không nói tám object ứng viên đã được nạp hoặc activation trong SAP |
| Danh tính người xem, quyền dữ liệu và bằng chứng kiểm quyền được phép | Không nói người xem báo cáo đã được phân quyền đúng |
| Kiểu, conversion, rounding và test đúng runtime/release | Không nói BigInt/lookup mảng chứng minh ABAP/HANA cho cùng kết quả |
| Bằng chứng transaction, đồng thời, lưu bền và phục hồi của triển khai thật | Không nói hàm tạo object kết quả mới đã chứng minh failed-batch atomicity hoặc crash recovery SAP |

### Bài 8

Một phiếu đủ có thể ghi như sau:

```text
Case: TRFN-LAB-001-v1; owner giả lập: Data Mapping Reviewer.
Source: LAB_S4/client100; cut SRC-CUT-01; FULL_CURRENT.
RAW=MAGNITUDE_DC_v1; SIGNED_MINOR_v1 là nhánh tương đương độc lập.
Scope: company1000/2000, period202612; nguồn/kỳ tài chính thật chưa xác minh.
Target logic: T_DETAIL_CURRENT_v1; cardinality1:1, không aggregation/fan-out.
K: source/client/company/year/doc/item/ledger, giữ primitive strings.
Lookup: CHANNEL-L1, company+plant+postingDay; đúng một kết quả.
Disposition:14=8ACCEPT+2FILTERED+4REJECT; ref/reason khớp literal.
ACCEPT:8K duy nhất, từng payload khớp expected độc lập.
Money:6VND/161000 và2USD/10000cent, bốn company/channel buckets đúng.
Quantity:M1/EA1600,M2/KG3000,M3/EA1500milli, count5/1/2.
Counterexamples:offset/zero/changedK/duplicate/channel/double-sign bị bắt.
PASS_LOGIC_ACCEPTED_ONLY; toàn scope HOLD R11–R14 chưa được xử lý.
SAP metadata/runtime/activation/quyền/performance:CHƯA XÁC MINH.
Không thực hiện kết nối, tải, đổi cấu hình, triển khai hoặc phát hành.
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một tên trường amount chưa đủ để tái sử dụng mapping từ DataSource sang một aDSO trung gian?
2. Một dòng FILTERED có được coi là đã đạt toàn bộ kiểm tra nghiệp vụ không? Vì sao?
3. Lookup trả hai kết quả cùng channel có được lấy một kết quả bất kỳ vì “giá trị giống nhau” không?
4. Vì sao sourceRef không thể thay K và vì sao K đúng vẫn chưa chứng minh cardinality1:1?
5. Nếu số dòng, tiền theo currency và mọi tổng channel đều khớp, còn lớp sai nào có thể tồn tại?
6. `complete=true` và 52 kiểm logic PASS có đủ để kết luận một lần DTP đã hoàn tất đúng scope SAP thật không?
7. Thay runtime hoặc chia package khác có phải chỉ là thay cách chạy, nên không cần đối chiếu lại kết quả không?

<details>
<summary>Mở đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Tên không mô tả trạng thái dữ liệu: DataSource có thể giao magnitude+D/C, còn aDSO đã có dấu hoặc đã quy đổi. Phải xác minh hợp đồng nguồn; nếu áp C lần nữa lên−20000, đầu ra đổi thành+20000 và sai nghiệp vụ.
2. Không. Oracle chọn company/period trước kiểm các trường nghiệp vụ khác, nên FILTERED chỉ chứng minh dòng nằm ngoài scope theo điều kiện đã đọc. Ví dụ R09 có amount sai vẫn bị loại theo company, không được cấp kết luận payload hợp lệ.
3. Không theo v1. Cardinality yêu cầu đúng một dòng tra cứu, không chỉ một giá trị channel phân biệt; hai dòng cùng channel vẫn là bằng chứng reference trùng hiệu lực. Giữ LOOKUP_MULTI, xác minh bảng tra và revision thay vì để thứ tự quyết định.
4. sourceRef là tham chiếu raw, có thể đổi theo cách đóng gói; K biểu diễn danh tính nghiệp vụ đủ namespace. K đúng trong một dòng không ngăn lookup/join tạo nhiều occurrence cùng K, nên vẫn phải kiểm multiplicity và duplicate target key.
5. Hai payload có thể sai bù trong cùng nhóm: R01−1000/R03+1000 giữ count, tổng currency và cả bốn nhóm tiền. So từng K và mọi trường với expected độc lập mới chỉ ra changed=2; tổng đúng không chứng minh đóng góp đúng.
6. Không. complete là giả định của header lab, không phải chứng nhận nguồn thật; 52 kiểm chỉ đánh giá object bộ nhớ. Còn thiếu metadata/provider/release, snapshot đầy đủ cùng scope, request/activation/đích, quyền và runtime; bốn REJECT lab cũng vẫn khiến toàn phạm vi HOLD.
7. Không. Kiểu, chuyển đổi và tính toán có thể khác giữa runtime; các phép nhóm/phân bổ phụ thuộc package có thể cần hợp đồng riêng. Phải có expected và bộ đối chiếu đúng release/phân hoạch; BigInt cùng lookup mảng không chứng minh ABAP/HANA hoặc cơ chế xử lý lỗi thật tương đương.

</details>

## Checklist nghiệm thu

- [ ] Phiếu biên ghi nguồn–đích logic, revision, snapshot và FULL_CURRENT; metadata/provider thật chưa có được giữ CHƯA XÁC MINH.
- [ ] Grain current item và K đủ source/client/company/year/doc/item/ledger; mã giữ primitive string, item001 không bị ép số.
- [ ] DTP selection và Transformation M01–M12 có trách nhiệm/evidence riêng; thiếu trường scope hoặc sai namespace không bị xếp ngầm vào FILTERED.
- [ ] Cardinality1:1 và lookup company+plant+postingDay trên CHANNEL-L1 đã chốt; 0/n kết quả không nhận default hoặc lấy dòng đầu.
- [ ] RAW magnitude+D/C và SIGNED có adapter riêng; tám payload tương đương, không áp dấu hai lần và không ghép hai output để cộng.
- [ ] 14ID được giải trình đủ8 ACCEPT/2 FILTERED/4 REJECT; R09/R10 và R11–R14 đúng từng ref/reason theo thứ tự validator.
- [ ] S3 đủ8 K duy nhất, toàn payload khớp expected độc lập; R04 zero còn, duplicate/missing/extra/changed đều0.
- [ ] Tiền đạt6 dòng VND/161000 và2 dòng USD/10000 cent; bốn company/channel/currency bucket đúng cả count và sum.
- [ ] Lượng đạt M1/EA5 dòng/1600, M2/KG1/3000, M3/EA2/1500 milli; không cộng khác vật liệu hoặc đơn vị thành tổng vô nghĩa.
- [ ] Phản chứng offset cùng nhóm, double-sign, sai channel, mất/lặp zero và thay K đều bị kiểm thích hợp phát hiện; không sửa expected theo candidate.
- [ ] Kết luận giữ PASS_LOGIC_ACCEPTED_ONLY và HOLD toàn scope bốn REJECT; bản sửa sau cần provenance/revision/evidence, không ghi đè lịch sử.
- [ ] Bàn giao tách logic fixture khỏi metadata/runtime/package/persistence/activation/quyền chưa kiểm; raw và evidence có phạm vi xem/vòng đời phù hợp, không có thao tác SAP thật.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ khái niệm sản phẩm; fixture, miền mã, cờ D/C lab, bảng tra, công thức và oracle là thiết kế tổng hợp của bài. Tài liệu khóa học không thay hồ sơ hỗ trợ đúng provider/release. Help `latest` có thể đổi; tài liệu PDF được dẫn theo nhãn **BW/4HANA 2023 SPS00**, không được gán nguyên trạng cho mọi hệ thống.

1. [SAP Learning — Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): phân biệt mapping/rule với cách và tập dữ liệu truyền.
2. [SAP Learning — Loading Data into the Corporate Memory Layer](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/loading-data-into-the-corporate-memory-layer_e31b1a1c-9aa1-4a93-9258-0b79d4178941): ví dụ giữ raw 1:1 và vai trò nguồn–đích.
3. [SAP Learning — Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb): nơi chuyển đổi, tham chiếu và cân nhắc bảo toàn giá trị gốc.
4. [SAP Learning — Optimizing Data Loading](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/optimizing-data-loading_aa63ce39-4338-4a10-94a9-e1244efd9731): runtime và các khác biệt cần đối chiếu khi triển khai Transformation.
5. [SAP BW/4HANA 2023 SPS00 Modeling User Guide — Editing Rule Details, trang 503](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=503): mục4.15.5 về loại rule và ánh xạ trường lookup; dùng bản PDF đã kiểm nhãn phiên bản, không suy hỗ trợ mọi runtime.
6. [SAP BW/4HANA 2023 SPS00 Modeling User Guide, trang 193](https://help.sap.com/doc/4327e89115414b2f94358aa52005408b/latest/en-US/SAP_BW_Modeling_User_Guide_en.pdf#page=193): vị trí các kiểm tra lỗi và DTIS; không phải mô tả chính sách dòng của oracle lab.
