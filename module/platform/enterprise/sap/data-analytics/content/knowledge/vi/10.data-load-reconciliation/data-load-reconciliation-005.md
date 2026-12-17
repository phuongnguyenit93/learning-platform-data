# Kiểm tra khóa trùng, khóa rỗng và chứng từ bị bỏ sót

> **Trọng tâm bài học:** kiểm chứng từng dòng chứng từ từ nguồn SAP tới đích bằng khóa đầy đủ, tính duy nhất và tập chênh hai phía. **Nguyên tắc cốt lõi:** số dòng bằng nhau hoặc tổng tiền khớp không chứng minh đúng dữ liệu; một dòng không định danh được, một khóa lặp và một chứng từ thiếu cần ba cách điều tra khác nhau, không phải một nút “xóa trùng”.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chốt hạt dữ liệu và khóa dòng phù hợp nguồn, phân biệt khóa nghiệp vụ với mã giao nhận, phiên dữ liệu và tham chiếu bản đảo.
2. Phát hiện thành phần khóa null, rỗng hoặc không hợp lệ mà không làm mất số 0 đầu hay tự gán giá trị thay thế.
3. Đếm dòng vật lý, khóa phân biệt, nhóm trùng và dòng dư; phân biệt giao nhận lặp hợp lệ với hiện trạng bị nhân bản.
4. Đối chiếu tập khóa thiếu/thừa và giá trị từng khóa trên cùng phạm vi nguồn–đích, kể cả khi tổng và số dòng không đổi.
5. Lập bằng chứng sửa lỗi, nạp bù và chạy lại cho DT-06, giữ đúng phạm vi quyền và điều kiện công bố.

## 1. Định danh đúng trước khi đếm đúng

### 1.1. Ba câu hỏi khác nhau

Một báo cáo có bốn dòng không cho biết đó là bốn dòng nào. Trước khi viết truy vấn, phải trả lời riêng:

- **Đủ danh tính chưa?** Mỗi dòng có các thành phần khóa bắt buộc và giá trị hợp lệ không?
- **Có một biểu diễn hiện hành chưa?** Với sản phẩm hiện trạng, một khóa có đúng một dòng ở phiên đang xét không?
- **Đủ tập nghiệp vụ chưa?** Mọi khóa thuộc phạm vi nguồn phải có ở đích, không kèm khóa ngoài phạm vi, và các trường của dòng phải đúng.

Bài tập trung vào các cổng này trong chuỗi trích xuất CDS/nguồn SAP được phép dùng, lưu tại Datasphere hoặc BW/4HANA và tiêu thụ qua báo cáo hay SAP Analytics Cloud. Không coi mọi công cụ có cùng cơ chế khóa, delta hoặc quyền. Trước khi áp dụng phải ghi đúng source object, edition/release, connection, consumer, chế độ tải và sản phẩm đích.

### 1.2. Hạt dữ liệu quyết định khóa

**Hạt** mô tả một dòng đại diện cho điều gì. Ví dụ “một dòng chứng từ doanh thu đã ghi sổ” khác “một lần giao nhận dòng đó”, “một bản ảnh sau sửa” hoặc “tổng doanh thu công ty trong tháng”. Một khóa chỉ có ý nghĩa trong hạt và phạm vi đã chốt.

Trong DT-06, khóa nghiệp vụ được cung cấp là bộ năm thành phần:

```text
K = (SourceSystem, CompanyCode, FiscalYear, AccountingDocument, LineItem)
```

Sổ `0L` là điều kiện cố định của ca. Không tự thêm/bớt hạt từ tên trường. Nếu mô hình thật chứa nhiều ledger, client hoặc loại khoản mục làm xuất hiện nhiều dòng dưới bộ khóa trên, phải xét lại hợp đồng hạt và bổ sung thành phần phù hợp theo metadata nguồn. Không gắn nhãn “trùng” rồi xóa một dòng chỉ vì đã dùng khóa ngắn hơn hạt nguồn.

| Định danh | Đại diện cho | Có thay khóa dòng của DT-06 không? |
|---|---|---|
| Khóa nghiệp vụ K | Một dòng chứng từ cụ thể tại nguồn | Là khóa đối chiếu hiện trạng trong ca này |
| Native request, run hoặc package | Một đơn vị thực thi/giao nhận của công cụ | Không; một request có nhiều K, một K có thể được giao nhiều lần |
| AttemptId | Một lần thử của cùng công việc logic | Không; retry không tạo chứng từ mới |
| Snapshot/PublicationId | Tập dữ liệu hoặc phiên số được chọn | Không tạo tiền mới; dùng để chọn đúng phiên trước khi kiểm K |
| ReferenceDocument | Quan hệ giải thích gốc–đảo | Không; gốc và đảo có K khác nhau |
| Amount | Số đo gắn với dòng | Tuyệt đối không phải khóa |

Đánh dấu primary key hoặc semantic key là mô tả/thiết kế của một đối tượng, không tự thay thế bằng chứng về dữ liệu thật. Cơ chế cưỡng chế, phép nối và hành vi của flow phải kiểm riêng theo loại bảng/view và tuyến đang dùng.

### 1.3. Không lấy cách hiển thị làm cách lưu khóa

Giữ nguyên kiểu và độ dài của mã nguồn theo mapping đã được xác minh. Không chuyển số chứng từ hoặc dòng sang số nguyên chỉ để bỏ số 0 đầu. Không mặc định `000010` và `10` là hai khóa khác nhau, cũng không mặc định là một: phải có quy tắc biểu diễn từ nguồn để kết luận.

Phân biệt ba bước:

1. Giữ giá trị raw để truy vết.
2. Chuẩn hóa có căn cứ sang dạng so sánh đã công bố.
3. Kiểm xung đột do chuẩn hóa trước khi dùng kết quả làm khóa.

Ví dụ bỏ khoảng trắng có thể là sửa padding đã biết, nhưng cũng có thể gộp hai mã mà hệ nguồn phân biệt. `TRIM` trong câu SQL phía dưới chỉ giúp **phát hiện** khóa toàn khoảng trắng, không cấp phép tự sửa mọi mã.

Không ghép các thành phần bằng chuỗi không có quy tắc rồi `COUNT(DISTINCT ...)`. Nối `A` với `BC` và `AB` với `C` đều có thể cho `ABC`; ngay cả dấu phân cách cũng không an toàn nếu giá trị được phép chứa dấu ấy mà không escape. Dùng các cột riêng trong `GROUP BY` và điều kiện nối.

## 2. Hợp đồng kiểm khóa và điều kiện so sánh

### 2.1. Chốt phạm vi trước khi chốt kết quả

Một bộ đối chiếu cần giữ ít nhất:

| Thành phần | Nội dung cần ghi | Lỗi nếu bỏ qua |
|---|---|---|
| Nguồn | Hệ thống, object được phép dùng, phiên metadata và hạt | So hai lớp dữ liệu có ý nghĩa khác nhau |
| Đích | Raw, staging, bảng hiện trạng, model hay export nào | Gắn lỗi duplicate cho nhật ký giao nhận hợp lệ |
| Biên | Snapshot/mốc nguồn hoặc cơ sở nhất quán được hỗ trợ; phiên đích đã áp dụng | So số đang đổi với phiên cũ |
| Phạm vi nghiệp vụ | Kỳ, vai trò ngày, ledger, trạng thái, công ty, mã tiền | Khóa “thiếu” thực ra nằm ngoài filter khác nhau |
| Khóa | Từng thành phần, kiểu, quy tắc mã và tính bắt buộc | Mất số 0, đè khóa giữa công ty/năm/hệ thống |
| Quyền | Danh tính và tập công ty được phép cho từng đường đọc | Dùng số rộng quyền làm oracle cho người hẹp quyền |
| Semantics đích | Hiện trạng hay log, after-image hay additive delta | Cộng lại các bản ảnh như giao dịch mới |
| Bằng chứng | Request/run, rule version, số đọc–loại–ghi–đối soát, người xác nhận | Không biết dòng mất tại tầng nào |

Giờ bắt đầu/kết thúc job không tự là biên nhất quán của nguồn. Tên “lượt L2” trong tình huống chỉ là nhật ký học tập; không phải hướng dẫn tạo watermark theo giờ ghi sổ cho mọi nguồn SAP.

### 2.2. Nguồn kiểm soát cũng phải hợp lệ

Không giả định nguồn luôn sạch. Với nguồn kỳ vọng đã chốt:

- Nếu có khóa null/rỗng, chưa có oracle định danh đầy đủ để chứng nhận đích.
- Nếu một K có nhiều dòng vì thật sự có nhiều loại dòng/phiên bản, cần sửa hạt hoặc chọn phiên bằng cơ chế có căn cứ.
- Nếu cùng K, cùng phiên có hai payload khác nhau, đó là xung đột cần điều tra, không tự chọn dòng đến cuối.
- Nếu hai lần đọc nguồn cho tập khác nhau do nguồn đang thay đổi, phải căn chỉnh snapshot/biên, không sửa đích theo số nhìn thấy gần nhất.

Một tập kết quả sau `DISTINCT` có thể rất đẹp vì đã xóa mất bằng chứng trùng. Giữ số raw trước phép loại trùng. Khi cần một tập khóa để so membership, có thể dùng nhóm khóa phân biệt, nhưng báo cáo duplicate vẫn phải tồn tại và chặn cổng hiện trạng.

### 2.3. Thứ tự cổng kiểm

```mermaid
flowchart TD
    A["Chốt contract, phiên và danh tính"] --> B["Đọc nguồn và đích trong phạm vi được phép"]
    B --> C["Kiểm tính đầy đủ của từng thành phần khóa"]
    C -->|"Có khóa lỗi"| D["Cách ly dòng lỗi, giữ raw và nguồn gốc"]
    C -->|"Khóa hợp lệ"| E["Đếm dòng vật lý và nhóm khóa"]
    E -->|"Trùng hoặc xung đột"| F["Xác minh hạt, replay và cardinality"]
    E -->|"Một dòng mỗi K"| G["So tập khóa nguồn trừ đích và đích trừ nguồn"]
    G --> H["So amount, currency và trường hợp đồng theo K"]
    H --> I["So nhóm công ty, dấu và tổng kiểm soát"]
    I --> J["Thử nạp bù, replay và quyền"]
    J --> K["Quyết định công bố trong phạm vi đã chứng minh"]
    D --> L["Sửa nguyên nhân và retest phiên mới"]
    F --> L
    L --> C
```

Các cổng không phải lý do bỏ qua bằng chứng ở phần sau. Ví dụ có khóa lỗi vẫn có thể tính một số tổng chẩn đoán trên raw, nhưng không được dùng tổng ấy để ký dữ liệu đầy đủ. Một cổng FAIL phải được lưu, không bị xóa bởi một tổng khác đang PASS.

## 3. Ví dụ hoàn chỉnh: bốn chứng từ DT-06

### 3.1. Dữ kiện để tự tính lại

Kỳ báo cáo 06/2026, sổ `0L`, múi giờ Việt Nam, đơn vị **triệu VND**. Tất cả các dòng đã ghi sổ, không có thuế hoặc quy đổi tỷ giá. Dấu âm đã có trong amount, không nhân dấu đảo thêm lần nữa. Chỉ tiêu là tổng giá trị có dấu theo ngày hạch toán; không lọc bỏ hóa đơn gốc khi đã cộng cả gốc và đảo.

| Nhãn trong bài | Hệ | Công ty | Năm tài chính | Chứng từ | Dòng | Giờ ghi sổ 30/06 | Tham chiếu | Amount, triệu VND | Lượt |
|---|---|---|---|---|---|---|---|---:|---|
| K1 | S1 | A | 2026 | 61001 | 10 | 16:20 | INV-A | 120 | L1 |
| K2 | S1 | A | 2026 | 61002 | 10 | 17:15 | Đảo INV-A | -120 | L2 |
| K3 | S1 | B | 2026 | 62001 | 10 | 17:40 | INV-B | 75 | L3 |
| K4 | S1 | B | 2026 | 62002 | 10 | 17:50 | INV-B2 | 45 | L3 |

K1–K4 là nhãn rút gọn để đọc bảng, không phải khóa nguồn một cột. `LineItem=10` chỉ theo dữ kiện hiển thị của fixture; khi đưa vào hệ thật phải giữ biểu diễn từ metadata. Không tự suy mã loại chứng từ SAP, kỳ tài chính số `006`, quantity hoặc đơn vị lượng vì tình huống chưa cho những dữ kiện đó.

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng loại nhầm dòng âm. L3 đọc sau 17:30 đến hết 18:00 bị bỏ qua khi tác vụ dừng. Mốc đối chiếu là 18:00. Trước sửa, đích chỉ có K1. Giữ nhật ký từng lượt, phiên bản quy tắc và số dòng thực nạp.

### 3.2. Oracle C18 và lỗi tổng bù trừ

Nguồn kiểm soát tại C18 có đúng bốn khóa, mỗi khóa một dòng. Đích hiện trạng trước sửa chỉ một dòng K1, cũng có tổng 120.

| Phạm vi | Số dòng nguồn | Tổng nguồn | Số dòng đích trước sửa | Tổng đích trước sửa | Đích trừ nguồn |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 1 | 120 | 120 |
| B | 2 | 120 | 0 | 0 trong phép tính chênh chẩn đoán | -120 |
| Toàn phạm vi | 4 | 120 | 1 | 120 | 0 |

Số 0 dùng để tính chênh cho B không biến “không có dòng B” thành hai dòng hợp lệ có tổng 0. Giao diện và hồ sơ phải giữ count cùng trạng thái dữ liệu. Với U-B trước sửa, tập kết quả rỗng là dấu hiệu thiếu theo oracle C18; với U-A sau sửa, hai dòng bù trừ là dữ liệu đầy đủ của công ty A.

Các số kiểm soát chuẩn:

```text
Nguồn C18:
  physical rows = 4
  valid distinct keys = 4
  invalid key rows = 0
  duplicate key groups = 0
  positive amount = 120 + 75 + 45 = 240
  negative amount = -120
  net amount = 120
  A: 2 khóa, net 0
  B: 2 khóa, net 120

Đích trước sửa:
  physical rows = 1
  valid distinct keys = 1
  invalid key rows = 0
  duplicate key groups = 0
  missing keys = {K2, K3, K4}
  unexpected keys = {}
  positive amount = 120
  negative amount = 0
  net amount = 120
```

Không có khóa trùng không có nghĩa là đủ dữ liệu. Đích trước sửa hoàn toàn có thể vượt qua kiểm null và kiểm uniqueness, nhưng vẫn FAIL completeness.

Nếu biểu diễn chênh theo khóa bằng `amount đích − amount nguồn`, phần thiếu là K2 `+120`, K3 `−75`, K4 `−45`; cộng lại bằng 0. Quy ước “amount vắng mặt = 0” chỉ dùng ở **bảng giải thích chênh**, sau khi đã gắn nhãn MISSING. Không điền ba bản ghi 0 vào hiện trạng để giả đủ khóa.

### 3.3. Hai bước sửa không thể gộp thành một nhãn thành công

Sửa điều kiện loại số âm và khôi phục L2, L3 theo cơ chế được nguồn hỗ trợ. Chỉ nạp đúng phần thiếu, áp dụng theo khóa và semantics của tuyến.

| Giai đoạn | Khóa ở hiện trạng | Dòng vật lý | Tổng A | Tổng B | Tổng ròng | Quyết định |
|---|---|---:|---:|---:|---:|---|
| Trước sửa | K1 | 1 | 120 | Không có dòng | 120 | FAIL C18, thiếu ba khóa |
| Sau khôi phục L2 | K1, K2 | 2 | 0 | Không có dòng | 0 | Chưa được phát hành; L3 còn thiếu |
| Sau khôi phục L3 | K1–K4 | 4 | 0 | 120 | 120 | Có thể xét các cổng còn lại |
| Giao lại cùng phạm vi đã xử lý | Vẫn K1–K4 | 4 | 0 | 120 | 120 | PASS replay của phạm vi đã thử nếu field không đổi |

Sau L3 phải có dương 240, âm −120, bốn khóa riêng biệt và đúng từng amount. Không xóa K1 vì đã thấy K2; không ghép gốc–đảo thành một dòng 0 rồi tuyên bố còn đủ chứng từ. Nếu sản phẩm khác cần số liệu ở hạt tổng hợp, phải giữ được lineage tới cả hai khóa và đối soát ở hạt dòng trước.

### 3.4. Quyết định thiết kế và lý do

1. **Dùng đủ bộ năm thành phần K.** Số chứng từ có thể cần ngữ cảnh công ty, năm và hệ thống. Chính fixture này chưa có số chứng từ trùng giữa công ty; không dùng việc mẫu chưa va chạm để chứng minh có thể bỏ cột khóa.
2. **Tách log giao nhận khỏi hiện trạng.** Một dòng được đọc lại nhiều lần có thể hợp lệ trong raw có AttemptId. Báo cáo hiện trạng vẫn cần một bản hợp lệ mỗi K; không dùng count raw làm count chứng từ.
3. **Kiểm cả hai chiều tập khóa.** Chỉ tìm thiếu không bắt được bản ghi ngoài phạm vi; chỉ tìm trùng không bắt được dòng mất. Cổng membership phải giữ MISSING và UNEXPECTED riêng.
4. **Kiểm amount và field sau uniqueness.** Hai bản cùng K làm phép join đối chiếu thành nhiều cặp. Gom tiền theo K để so tổng có thể che payload xung đột, nên kiểm trùng trước rồi mới làm đối chiếu một–một.
5. **Không dùng net làm cổng duy nhất.** Lỗi hiện tại có net120 đúng nhưng A/B lệch ngược nhau. Ngay cả A0/B120 sau sửa cũng chưa đủ nếu có thêm bản sao của cả K1 và K2.
6. **Chặn công bố khi còn khóa bắt buộc chưa rõ.** Tự gán `UNKNOWN` cho khóa không phục hồi danh tính. Dòng lỗi được cách ly có nghĩa đích chưa đầy đủ, không phải đã được phép bỏ khỏi oracle.

### 3.5. Hồ sơ nghiệm thu đầu-cuối có thể bàn giao

Gọi bộ hồ sơ học tập là `KEY-CHECK-DT06/C18`. Đây là mã logic do bài đặt, không phải định danh SAP chuẩn. Gói gồm contract kỳ/0L/đơn vị, bảng bốn khóa nguồn, manifest phiên nguồn/đích, nhật ký L1–L3, các bảng lỗi và retest theo khóa.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| G1 | Oracle C18, U-AB, đủ metadata hạt | Kiểm chất lượng khóa ở nguồn | Bốn K hợp lệ, một dòng mỗi K; nếu nguồn lỗi thì HOLD oracle |
| G2 | Đích trước sửa chỉ K1 | Chạy ba cổng khóa và đối chiếu hai phía | Khóa rỗng0, trùng0 nhưng thiếu K2/K3/K4; FAIL dù net120 |
| G3 | Rule âm đã sửa, mới khôi phục L2 | Kiểm phiên ứng viên | Hai K, A0, net0; HOLD vì L3 chưa được xác nhận đầy đủ |
| G4 | Đã khôi phục đủ L2/L3 tới C18 | Kiểm membership và field | Bốn K, thiếu/thừa0; amount120/−120/75/45; A0/B120 |
| G5 | Ứng viên G4 và cùng dữ liệu giao lại | Thực hiện replay theo tuyến đã duyệt | Vẫn physical4/distinct4, dương240/âm−120, không đổi field |
| G6 | Ca lỗi riêng nhân K1/K2 | Kiểm lại dù net và A/B khớp | Physical6/distinct4, hai nhóm trùng; FAIL, không ký từ tổng |
| G7 | Các danh tính U-A/U-B/U-AB/U-0 | Thử report, truy ngược, filter và export trên đường dự kiến | Mỗi người chỉ có tập được phép; không dùng U-AB ký thay U-A/U-B |
| G8 | G1–G7 có bằng chứng phù hợp | Xem xét manifest và công bố | Chỉ mốc đã kiểm chứng đủ mới được ghi hoàn tất; giữ attempt lỗi và retest |

**Ngoại lệ cụ thể:** nếu sau nạp bù K4 có amount45 nhưng LineItem bị null, không đoán đó là dòng10 chỉ vì tổng B là120. Giữ payload gốc và lineage của lượt L3, xác minh mapping/nguồn có thẩm quyền rồi nạp lại ứng viên. Cổng khóa vẫn FAIL trong lúc chờ. Một dòng lỗi không được biến mất khỏi count chỉ vì view báo cáo lọc `LineItem IS NOT NULL`.

### 3.6. Mẫu biên bản lỗi và retest liên kết

Bảng sau tính tay trên **một nhánh thử độc lập của DT-06**: đã có K1/K2, L3 ghi bền K3 rồi mất kết nối trước K4. Các nhãn R0–R3 là phiên ứng viên học tập, không phải request SAP. Oracle vẫn là C18 gồm K1–K4; không thay expected theo số dòng đã tới.

| Phiên và quan hệ retest | Hiện trạng quan sát mô phỏng | Các cổng và quyết định | Bằng chứng phải nối vào hồ sơ |
|---|---|---|---|
| R0 — trước retry | K1/K2/K3; physical3/distinct3; A0/B75/net75 | Khóa hợp lệ, trùng0 nhưng thiếu K4; HOLD | Điểm dừng L3 và bằng chứng K3 đã ghi bền; không đánh dấu L3 hoàn tất |
| R1 — retry append sai từ R0 | K1/K2/K3/K3/K4; physical5/distinct4; dương315/âm−120, A0/B195/net195 | Một nhóm trùng K3, một dòng dư; FAIL, dù tập thiếu/thừa đã rỗng | Giữ attempt lỗi và mapping/chế độ ghi gây nhân K3; không xóa nhật ký R0/R1 |
| R2 — sửa nguyên nhân của R1 | K1–K4, mỗi K một lần; physical4/distinct4; dương240/âm−120, A0/B120/net120 | Khóa lỗi0, nhóm trùng0, thiếu/thừa0; amount120/−120/75/45 và field hợp đồng đúng; PASS dữ liệu fixture | Cách phục hồi được duyệt, rule trước/sau, diff từng K và liên kết R1→R2; không đưa ra lệnh xóa dòng hiện trạng tùy ý |
| R3 — replay R2 cùng phạm vi | Vẫn đúng bốn K và từng field; mọi số kiểm soát giữ như R2 | PASS replay hữu hạn đã thử; chưa thay thế thử quyền runtime | Định danh phạm vi giao lại, kết quả trước/sau, thử quyền còn thiếu và người xác nhận phần đã kiểm |

Người bàn giao ghi cả nhãn FAIL và PASS cùng quan hệ retest, không sửa R1 thành thành công. Chỉ ký “đạt bộ dữ liệu fixture và replay đã nêu” ở R3; continuity tuyến SAP, lịch kế tiếp, thời gian truy vấn và report/truy ngược/filter/export bằng danh tính thực vẫn phải có bằng chứng riêng trước công bố thật.

Các con số và kết quả trong bài là oracle/quan sát mô phỏng, không phải bằng chứng đã thực thi SAP. Khi triển khai thật, người phụ trách nghiệp vụ ký công thức và số đúng theo công ty; phát triển bàn giao hạt/khóa/quy ước bản đảo; phân tích giữ đối soát và thử quyền; vận hành giữ điểm dừng, chạy bù, kiểm lịch kế tiếp và thời điểm công bố lại. Phần chưa chạy ghi NOT_TESTED, không sao chép nhãn PASS từ bảng học tập.

## 4. Phát hiện khóa rỗng, trùng và thiếu bằng SQL chỉ đọc

### 4.1. Quy ước cho các truy vấn

Các tên `EDU_SRC_C18` và `EDU_TGT_C18` dưới đây là **đầu vào logic của bộ thử**, không phải CDS hay bảng SAP chuẩn. Chúng đã được căn chỉnh cùng contract, nguồn C18 và phiên đích đang nghiệm thu. Chỉ đọc qua đối tượng được phép; không truy bảng SAP tùy ý, không dùng tài khoản quản trị để thay oracle quyền runtime.

Mỗi đầu vào có `SourceSystem`, `CompanyCode`, `FiscalYear`, `AccountingDocument`, `LineItem` kiểu ký tự đã mapping đúng; thêm `AmountM` kiểu decimal, `Currency`, `ReferenceDocument` và lineage cần thiết. `AmountM` là triệu VND trong fixture. Không áp thêm filter loại null hoặc âm trước các phép kiểm. Hồ sơ nạp phải giải thích được cả dòng bị từ chối/cách ly, không chỉ các dòng được view hiện trạng giữ lại.

Các câu SQL minh họa cách đọc trên SAP HANA. Phải đối chiếu phiên bản/dialect và triển khai vào môi trường thử được phép trước khi chạy. Bài không thực thi các câu này trên hệ SAP thật. Không có câu lệnh sửa/xóa dữ liệu.

### 4.2. Đếm lỗi ở từng thành phần khóa

```sql
SELECT
    COUNT(*) AS PhysicalRows,
    COUNT(CASE WHEN SourceSystem IS NULL
                    OR TRIM(SourceSystem) = '' THEN 1 END) AS BadSystem,
    COUNT(CASE WHEN CompanyCode IS NULL
                    OR TRIM(CompanyCode) = '' THEN 1 END) AS BadCompany,
    COUNT(CASE WHEN FiscalYear IS NULL
                    OR TRIM(FiscalYear) = '' THEN 1 END) AS BadYear,
    COUNT(CASE WHEN AccountingDocument IS NULL
                    OR TRIM(AccountingDocument) = '' THEN 1 END) AS BadDocument,
    COUNT(CASE WHEN LineItem IS NULL
                    OR TRIM(LineItem) = '' THEN 1 END) AS BadItem
FROM EDU_TGT_C18;
```

`COUNT(*)` đếm dòng vật lý; `COUNT(expression)` không đếm các giá trị null của biểu thức. Vì vậy `COUNT(AccountingDocument)` có thể bằng3 trong một bảng bốn dòng nếu một số chứng từ null. Nó không phải số bản ghi thật và cũng không bắt đủ lỗi ở các cột khóa khác.

Tổng `BadSystem+BadCompany+...` là số **lỗi thành phần**, không nhất thiết là số dòng lỗi: một dòng có thể sai hai cột. Câu tiếp theo chọn trực tiếp tập dòng lỗi để giữ đầy đủ lineage.

```sql
SELECT SourceSystem, CompanyCode, FiscalYear,
       AccountingDocument, LineItem, AmountM, Currency,
       ReferenceDocument
FROM EDU_TGT_C18
WHERE SourceSystem IS NULL OR TRIM(SourceSystem) = ''
   OR CompanyCode IS NULL OR TRIM(CompanyCode) = ''
   OR FiscalYear IS NULL OR TRIM(FiscalYear) = ''
   OR AccountingDocument IS NULL OR TRIM(AccountingDocument) = ''
   OR LineItem IS NULL OR TRIM(LineItem) = '';
```

Chạy cùng loại kiểm ở nguồn. Nếu field mã có các dạng không hợp lệ khác như ký tự ngoài miền, độ dài sai hoặc padding chưa xác định, bổ sung rule dựa trên metadata thật. `TRIM` mặc định chỉ xử lý khoảng trắng theo chức năng được tài liệu hóa, không phải bộ kiểm mọi ký tự Unicode vô hình. Không thay khóa null bằng chuỗi rỗng để làm điều kiện nối “khớp”.

### 4.3. Đếm nhóm trùng trên khóa hợp lệ

Để nhìn rõ nhóm trùng mà không trộn null vào một nhóm giả, kiểm cổng chất lượng trước. CTE dưới đây chỉ giới hạn vào các khóa hợp lệ cho mục đích thống kê; số dòng lỗi đã được báo và vẫn chặn công bố.

```sql
WITH ValidRows AS (
    SELECT *
    FROM EDU_TGT_C18
    WHERE SourceSystem IS NOT NULL AND TRIM(SourceSystem) <> ''
      AND CompanyCode IS NOT NULL AND TRIM(CompanyCode) <> ''
      AND FiscalYear IS NOT NULL AND TRIM(FiscalYear) <> ''
      AND AccountingDocument IS NOT NULL AND TRIM(AccountingDocument) <> ''
      AND LineItem IS NOT NULL AND TRIM(LineItem) <> ''
)
SELECT SourceSystem, CompanyCode, FiscalYear,
       AccountingDocument, LineItem, COUNT(*) AS Copies,
       MIN(AmountM) AS MinAmount, MAX(AmountM) AS MaxAmount,
       COUNT(AmountM) AS NonNullAmounts
FROM ValidRows
GROUP BY SourceSystem, CompanyCode, FiscalYear,
         AccountingDocument, LineItem
HAVING COUNT(*) > 1;
```

`MinAmount=MaxAmount` chỉ chứng minh các amount không-null nhìn thấy bằng nhau, chưa chứng minh mọi field bằng nhau. Nếu hai bản một amount null/một amount75, `MIN` và `MAX` vẫn có thể cùng75. Vì thế giữ `NonNullAmounts`, kiểm null amount và xem payload đầy đủ của các bản sao, không rút còn một dòng vì hai chỉ số cực trị khớp.

Với một nhóm có `Copies=n`, số dòng dư là `n−1`. Báo riêng:

- Số nhóm trùng: đếm bao nhiêu K có n>1.
- Số dòng thuộc các nhóm trùng: tổng n.
- Số dòng dư: tổng n−1.

Ví dụ thêm một bản K1 và một bản K2 vào bộ chuẩn: hai nhóm trùng, bốn dòng thuộc nhóm trùng, hai dòng dư, sáu dòng vật lý nhưng bốn K phân biệt. Các số này không thay thế nhau.

Đếm khóa phân biệt nhiều cột bằng `GROUP BY` giữ nguyên cấu trúc bộ khóa:

```sql
SELECT COUNT(*) AS ValidDistinctKeys
FROM (
    SELECT SourceSystem, CompanyCode, FiscalYear,
           AccountingDocument, LineItem
    FROM EDU_TGT_C18
    WHERE SourceSystem IS NOT NULL AND TRIM(SourceSystem) <> ''
      AND CompanyCode IS NOT NULL AND TRIM(CompanyCode) <> ''
      AND FiscalYear IS NOT NULL AND TRIM(FiscalYear) <> ''
      AND AccountingDocument IS NOT NULL AND TRIM(AccountingDocument) <> ''
      AND LineItem IS NOT NULL AND TRIM(LineItem) <> ''
    GROUP BY SourceSystem, CompanyCode, FiscalYear,
             AccountingDocument, LineItem
) K;
```

Nhật ký raw chứa K1 ở hai attempt có thể có hai dòng hợp lệ ở hạt giao nhận. Không chạy cổng “một K một dòng” lên raw rồi xóa attempt cũ. Chọn đúng sản phẩm hiện trạng/phiên trước; nếu dùng log thay đổi thì khóa và oracle phải bao gồm định danh/thứ tự sự kiện theo contract riêng.

### 4.4. So khóa thiếu và thừa bằng hai phép anti-join

Chỉ chạy đối chiếu một–một sau khi nguồn/đích không còn khóa lỗi, trùng hoặc xung đột chưa giải quyết. Nếu vẫn cần chẩn đoán membership trước đó, dùng tập khóa riêng và ghi rõ duplicate chưa được xử lý, không xem đó là PASS hiện trạng.

```sql
SELECT 'MISSING' AS Issue,
       S.SourceSystem, S.CompanyCode, S.FiscalYear,
       S.AccountingDocument, S.LineItem
FROM EDU_SRC_C18 S
WHERE NOT EXISTS (
    SELECT 1
    FROM EDU_TGT_C18 T
    WHERE T.SourceSystem = S.SourceSystem
      AND T.CompanyCode = S.CompanyCode
      AND T.FiscalYear = S.FiscalYear
      AND T.AccountingDocument = S.AccountingDocument
      AND T.LineItem = S.LineItem
)
UNION ALL
SELECT 'UNEXPECTED' AS Issue,
       T.SourceSystem, T.CompanyCode, T.FiscalYear,
       T.AccountingDocument, T.LineItem
FROM EDU_TGT_C18 T
WHERE NOT EXISTS (
    SELECT 1
    FROM EDU_SRC_C18 S
    WHERE S.SourceSystem = T.SourceSystem
      AND S.CompanyCode = T.CompanyCode
      AND S.FiscalYear = T.FiscalYear
      AND S.AccountingDocument = T.AccountingDocument
      AND S.LineItem = T.LineItem
);
```

Nguồn trừ đích trả các khóa thiếu. Đích trừ nguồn trả các khóa thừa so với contract, có thể do scope sai, thế hệ cũ, dòng không còn hợp lệ hoặc dữ liệu ngoài quyền. “Thừa” không tự cho phép xóa: cần biết sản phẩm là log hay hiện trạng, biên nguồn và semantics xóa/retention của tuyến.

Dùng `NOT EXISTS` tránh cách so `NOT IN` một danh sách có null khiến điều kiện không còn cho kết quả như người viết mong muốn. Tuy nhiên nó không miễn cổng null; nếu bỏ cổng ấy, các bản ghi null vẫn không được định danh an toàn bằng phép so bằng.

### 4.5. So trường trên mỗi khóa đã duy nhất

Ví dụ source K3=75 và K4=45, target K3=65/K4=55: tập khóa và mọi tổng theo công ty/tiền vẫn khớp. Chỉ phép so amount theo K mới nêu được hai lỗi bù trừ.

```sql
SELECT S.SourceSystem, S.CompanyCode, S.FiscalYear,
       S.AccountingDocument, S.LineItem,
       S.AmountM AS SourceAmountM, T.AmountM AS TargetAmountM,
       T.AmountM - S.AmountM AS DeltaM,
       S.Currency AS SourceCurrency, T.Currency AS TargetCurrency,
       S.ReferenceDocument AS SourceReference,
       T.ReferenceDocument AS TargetReference
FROM EDU_SRC_C18 S
JOIN EDU_TGT_C18 T
  ON T.SourceSystem = S.SourceSystem
 AND T.CompanyCode = S.CompanyCode
 AND T.FiscalYear = S.FiscalYear
 AND T.AccountingDocument = S.AccountingDocument
 AND T.LineItem = S.LineItem
WHERE S.AmountM IS NULL OR T.AmountM IS NULL
   OR S.AmountM <> T.AmountM
   OR S.Currency IS NULL OR T.Currency IS NULL
   OR S.Currency <> T.Currency
   OR S.ReferenceDocument <> T.ReferenceDocument
   OR (S.ReferenceDocument IS NULL AND T.ReferenceDocument IS NOT NULL)
   OR (S.ReferenceDocument IS NOT NULL AND T.ReferenceDocument IS NULL);
```

Đây là phần so **các khóa có ở cả hai phía**, không bắt dòng thiếu/thừa; phải đọc cùng kết quả mục 4.4. Amount/currency bắt buộc được kiểm null riêng. Tham chiếu có thể cho phép null theo hợp đồng; phép so thể hiện khác biệt null–có giá trị, không tự đổi null thành chuỗi rỗng.

Thêm các trường nghiệp vụ khác đã yêu cầu và quy tắc chuẩn hóa được phép. Không dùng tổng delta=0 để bỏ hai hàng chênh. Nếu làm hash payload để tăng tốc, phải chốt thứ tự/kiểu/độ chính xác/null/encoding và phạm vi field; hash khớp chỉ có ý nghĩa theo hợp đồng đó, không thay khả năng xuất dòng để điều tra.

### 4.6. Kiểm số kiểm soát sau cùng, không cộng lẫn mã tiền

```sql
SELECT CompanyCode, Currency,
       COUNT(*) AS PhysicalRows,
       COUNT(AmountM) AS NonNullAmounts,
       SUM(CASE WHEN AmountM > 0 THEN AmountM ELSE 0 END) AS PositiveM,
       SUM(CASE WHEN AmountM < 0 THEN AmountM ELSE 0 END) AS NegativeM,
       SUM(AmountM) AS NetM
FROM EDU_TGT_C18
GROUP BY CompanyCode, Currency;
```

Nếu AmountM null, `SUM` không biến dòng ấy thành amount hợp lệ; giữ `NonNullAmounts` và cổng lỗi. Tập rỗng không phải một tập có hai dòng bù trừ. Nếu giao diện muốn hiện 0 cho phạm vi không có phát sinh hợp lệ, cần contract và count đi kèm, khác với không có quyền hoặc tải thiếu.

Với DT-06 chỉ có VND, không có chuyển đổi tỷ giá. Với dữ liệu thật nhiều tiền, giữ amount–currency cùng vai trò tiền; không lấy `SUM(Amount)` tất cả mã tiền rồi gọi là một số kiểm soát. Bài này không có số lượng, nên không tạo lượng từ số tiền hay count dòng.

## 5. Chẩn đoán nguyên nhân và ánh xạ vào chuỗi SAP

### 5.1. Tìm tầng đầu tiên tạo sai lệch

So cùng K và field tại các điểm đã được phép đọc: oracle nguồn → kết quả thu nhận → staging hợp lệ/lỗi → hiện trạng → mô hình tiêu thụ → export. Chọn điểm đầu tiên mà kiểm soát đổi để khoanh vùng.

| Quan sát | Câu hỏi cần trả lời trước khi sửa | Bằng chứng cần giữ |
|---|---|---|
| Nguồn bốn K, raw chỉ K1 | L2 có được nguồn biểu diễn/consumer nhận không, L3 có chạy không? | Metadata, request/run, điểm nhận và đoạn chưa xử lý |
| Raw có K2 nhưng staging bỏ | Rule loại âm hoặc validation nào đã tác động? | Payload, rule version và lý do reject/filter |
| Staging đúng, current có hai K3 | Replay/after-image bị append hay khóa target sai? | Attempt, trạng thái durable và mapping khóa |
| Current bốn K, model có năm dòng | Join text/master có nhiều match không? | Count/khóa trước–sau join, ngôn ngữ/hiệu lực/quan hệ |
| Model đúng, export thiếu | Có phân trang, filter, quyền hoặc giới hạn xuất khác? | Người dùng, filter hiệu lực, continuation và đủ trang |
| Hai phía khác biên | Có snapshot/manifest để căn chỉnh không? | Biên nguồn, phiên đích đã applied/published, thời điểm query |

Không dùng preview vài dòng để kết luận nguồn không có K4. Phải biết phạm vi và giới hạn của preview, đường đọc, quyền và cơ chế phân trang. Tương tự, task xanh chỉ xác nhận một trạng thái kỹ thuật, không ký thay bốn khóa và field.

### 5.2. CDS và nguồn ABAP

Khóa source object được consumer nhìn thấy, annotation extraction/CDC và cấu trúc truy vấn phải được xác minh theo đúng tuyến. Có khóa không tự chứng minh có delta; extraction-enabled không tự chứng minh mọi thay đổi của view ghép đều được phản ánh. Trường khóa kỹ thuật của source artifact có thể khác hạt dòng báo cáo cần đối soát.

Tài liệu SAP cho ABAP sources nêu các giới hạn theo container và nguồn; một số trường hợp nguồn không có primary key được phép cấu hình cột khóa thủ công, theo đúng tổ hợp loại nguồn, load type và loại space được tài liệu hiện hành hỗ trợ. Các cột chọn làm khóa phải duy nhất và không-null; cần kiểm metadata cùng cấu hình có hiệu lực thay vì mặc định mọi ODP luôn tự cung cấp khóa. Không kéo một cột ngẫu nhiên thành khóa ở đích để che dòng lặp mà bỏ qua định nghĩa nguồn. Kiểm luôn trường cần cho phạm vi, amount–currency và quy tắc gốc–đảo, không chỉ các cột đánh dấu key.

Chỉ dùng giao diện/consumer được hỗ trợ. Không tự gọi giao diện không được phát hành hoặc vượt kiểm soát để tìm bản ghi thiếu. Nếu đường đã chọn không đáp ứng, ghi giới hạn và đánh giá phương án được hỗ trợ khác.

### 5.3. Datasphere: khóa, flow và phép nối là các cổng khác nhau

Với **data flow**, tùy chọn cập nhật theo primary key tại target có ngữ nghĩa riêng được tài liệu SAP mô tả. Nó không phải bảo đảm chung rằng mọi replication flow, source hoặc target sẽ xử lý mọi bản tin giống nhau. Một nguồn chứa hai payload xung đột cùng K vẫn cần giải quyết trước khi đưa qua một bước cập nhật theo khóa.

Với **replication flow**, đọc tài liệu đúng source–target–load mode; không sửa primary key hoặc thao tác Restart chỉ để làm count nhìn đẹp. Các thao tác phục hồi phải giữ continuity và bằng chứng, có thể cần thử lại từ biên/phiên phù hợp theo khả năng được hỗ trợ. Không xóa mù hiện trạng hoặc queue.

Ở lớp model, một quan hệ khai báo một–một không thay thế phép kiểm cardinality. Nếu current có bốn dòng, sau join text thành năm vì K3 khớp hai bản ngôn ngữ, hãy sửa tiêu chí join/language/hiệu lực hoặc nguồn dimension đúng mục đích. `DISTINCT` ở cuối không chứng minh quan hệ đã đúng, nhất là khi hai bản có text khác nhau.

### 5.4. BW/4HANA và SAC

Trong BW, phân biệt dữ liệu request/change log với active/current của đối tượng. Hai record cùng business key có thể là các bản ảnh/record mode khác nhau cần diễn giải theo loại nguồn và đối tượng, không mặc định là bản sao vật lý cần xóa. Nếu có lớp lưu lỗi, việc request tiếp tục không đồng nghĩa mọi chứng từ đã được cập nhật; count reject và tập khóa chưa vào đích vẫn phải nằm trong hồ sơ.

Trong SAC, một số đường import dựa trên query/key và phân trang. Tài liệu Import Data Source Reference lưu ý vai trò của primary key trong tính nhất quán phân trang của các nguồn được mô tả. Không suy ra việc thêm key sẽ biến mọi lần import thành snapshot nhất quán hoặc tự sửa lịch sử đã thiếu. Kiểm cùng phiên model/import, filter, measure và quyền; so full tập đã xuất chứ không chỉ số dòng đang hiển thị.

Quyền theo công ty ở nguồn không tự đi theo bản sao tới mọi đường đọc đích. Với U-A cần hai K của A và net0; U-B hai K của B và net120; U-AB bốn K/net120; U-0 không được xem chi tiết hoặc tổng hợp. Dữ liệu raw/log rộng quyền chỉ chia sẻ cho vai trò được phép, không gửi payload hoặc danh sách khóa của A cho U-B để “chứng minh quyền”.

## 6. Các ca kiểm thử độc lập và cách xử lý

Mỗi ca dưới đây bắt đầu lại từ bộ chuẩn K1–K4 trừ khi cột đầu vào ghi rõ. Không cộng các kết quả của các ca lỗi thành một biến thể lớn.

| Ca | Thay đổi duy nhất/đầu vào | Kết quả phát hiện | Kết luận |
|---|---|---|---|
| T01 | Đích ban đầu chỉ K1 | Physical1/distinct1, thiếu K2/K3/K4; net120 | FAIL dù net khớp |
| T02 | Bộ chuẩn | Physical4/distinct4, lỗi khóa0, thiếu/thừa0, field đúng | PASS dữ liệu fixture |
| T03 | Thêm bản K1 và K2 vào chuẩn | Physical6/distinct4, hai nhóm trùng, dương360/âm−240, net120 | FAIL dù A0/B120 |
| T04 | Thêm một K3 vào chuẩn | Physical5/distinct4, B195, net195 | FAIL replay/current |
| T05 | Bỏ cả K1/K2 | Physical2/distinct2, net120 nhưng mất A | FAIL completeness |
| T06 | Thay K4 bằng bản K3 thứ hai | Physical4/distinct3, thiếu K4, net150 | Count4 không cứu được khóa sai |
| T07 | Thay K4 bằng khóa X khác, cùng B/amount45 | Physical4/distinct4, tổng/dấu/công ty đúng; thiếu K4 và thừa X | FAIL membership hai phía |
| T08 | K3=65, K4=55 | Count/khóa/công ty/dấu/net đều khớp; delta K3−10/K4+10 | FAIL field dù tổng delta0 |
| T09 | K4 có LineItem null, amount45 giữ nguyên | Physical4, valid distinct3, một dòng khóa lỗi; chưa định danh K4 ở đích | FAIL key quality |
| T10 | K4 có LineItem toàn khoảng trắng | Một dòng khóa lỗi, không dùng TRIM để tự đoán10 | HOLD sửa mapping có bằng chứng |
| T11 | Nguồn oracle có một khóa bắt buộc null | Không có oracle đủ định danh cho cả phạm vi | HOLD nguồn, không giảm expected xuống3 |
| T12 | Raw có hai attempt của K3 nhưng current chỉ một | Count raw theo hạt giao nhận khác current4/distinct4 | Có thể hợp lệ; không xóa log |
| T13 | K3 join hai text thay một | Current4, sau join5; K3 nhân và net195 | FAIL cardinality lớp model |
| T14 | Chỉ khôi phục L2 | Hai K của A, net0; K3/K4 thiếu | HOLD công bố C18 |
| T15 | L3 dừng sau K3 đã commit rồi retry append K3/K4 | Physical5/distinct4, net195 | FAIL; xác minh durable state và retest |
| T16 | Replay đã xử lý đúng cả L2/L3 | Vẫn K1–K4 một lần, amount/dấu/công ty không đổi | PASS replay hữu hạn đã thử |
| T17 | U-A đọc trạng thái chuẩn | Hai K A/net0, không có K B | PASS quyền fixture nếu đủ các đường thử |
| T18 | U-B đọc trước sửa rồi sau sửa | Trước rỗng; sau hai K B/net120 | Không đánh đồng rỗng với tổng0 hợp lệ |
| T19 | U-0 bị từ chối trên đường truy cập được phép thử | Không trả detail hay aggregate | Phân biệt deny thực với lỗi mạng |
| T20 | So nguồn C18 với đích phiên C17 | Tập khác vì biên; chưa kết luận lỗi hiện trạng C17 | Căn chỉnh contract/biên trước |

### Quy trình sửa và retest

1. Giữ quan sát thất bại, nguyên payload phù hợp quyền, rule version và định danh request/attempt.
2. Khoanh tầng đầu tiên làm mất/nhân/đổi khóa. Với DT-06, tách L2 bị rule âm khỏi L3 chưa được hoàn thành.
3. Sửa nguyên nhân theo quy trình được duyệt; không sửa amount, bỏ dấu âm hoặc tạo dòng giả để cân tổng.
4. Chọn cách nạp bù/chạy lại được tuyến hỗ trợ, kiểm trạng thái đã ghi trước khi retry.
5. Đối chiếu cùng oracle/biên: khóa lỗi0, nhóm trùng0, tập thiếu/thừa rỗng, từng field đúng; sau đó mới so tổng/dấu/công ty.
6. Thử lại cùng đoạn, kiểm không nhân chứng từ; giữ quan sát cũ và kết quả mới nối đúng baseline/version.
7. Kiểm report, truy ngược và export theo từng người dùng. Cập nhật mốc hoàn tất/công bố chỉ sau các cổng liên quan đạt.

Một retest của T15 phải cho bốn dòng, bốn khóa, K3=75 và K4=45, không phải năm dòng/net195. Nếu query khớp nhưng chưa chứng minh continuity hoặc một đường export còn rộng quyền, hồ sơ chỉ ký phần đã chứng minh, không tuyên bố xong toàn bộ pipeline.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả có thể quan sát | Cách sửa có bằng chứng |
|---|---|---|
| Lấy số chứng từ đơn lẻ làm key | Đè hoặc ghép dữ liệu giữa hệ/công ty/năm/dòng | Đọc hạt/metadata, lập bộ key đầy đủ, thử va chạm ngoài mẫu |
| Ghép chuỗi khóa tùy ý | Hai bộ giá trị khác nhau ra một chuỗi | GROUP BY/join từng thành phần hoặc dùng encoding có hợp đồng |
| COUNT(Document) là count dòng | Null document bị bỏ khỏi count | COUNT(*) và đếm lỗi từng cột bắt buộc riêng |
| Thay key null bằng UNKNOWN | Gộp nhiều dòng không biết danh tính | Giữ raw, cách ly và xác minh nguồn; HOLD completeness |
| Bỏ số 0 đầu để hai phía khớp | Có thể ghép sai mã hoặc mất khả năng truy về nguồn | Kiểm mapping/kiểu/độ dài và xung đột chuẩn hóa |
| DISTINCT ở cuối báo cáo để xóa trùng | Che replay/join lỗi; không giải quyết payload khác | Đo count/khóa trước–sau từng tầng, sửa nguyên nhân |
| SUM(DISTINCT Amount) để chống nhân | Hai chứng từ hợp lệ cùng tiền bị tính một | Chống nhân theo key/hạt, không theo giá trị tiền |
| ROW_NUMBER chọn mới nhất không có thứ tự có thẩm quyền | Ảnh cũ tới muộn có thể thắng, mất field đúng | Xác minh version/order/source semantics; xung đột phải xử lý |
| Chỉ so nguồn trừ đích | Bỏ sót bản ghi thừa hoặc ngoài phạm vi | Giữ cả MISSING và UNEXPECTED |
| Join hai phía khi còn duplicate | Tạo thêm cặp so và delta khó giải thích | Chặn/giải quyết uniqueness trước đối chiếu một–một |
| Tổng120 đúng thì ký | Che ba K thiếu của DT-06 | Đối chiếu company/dấu/count/tập khóa/field |
| Xóa gốc khi đã thấy đảo | Mất chứng từ và làm sai chỉ tiêu có dấu | Giữ K gốc/đảo riêng theo đúng công thức đã chốt |
| L3 chưa chạy được ghi ReadRows=0 | Hợp thức hóa đoạn chưa xử lý | Giữ NOT_RUN/UNKNOWN theo nhật ký, không coi là đọc rỗng |
| Dùng kết quả admin để ký U-B | Có thể che dữ liệu ngoài quyền hoặc phạm vi khác | Oracle theo từng danh tính và thử đúng đường consumption/export |
| Bù amount tay để hết delta | Mất lineage, có thể nhân khi dữ liệu thật tới | Sửa rule/đường tải, nạp bù theo cơ chế và retest khóa |
| Đạt một replay thì tuyên bố exactly-once toàn hệ | Vượt phạm vi bằng chứng của bộ thử | Ghi rõ lô/biên/gián đoạn đã thử và phần NOT_TESTED |

## Bài thực hành

Các bài độc lập. Với DT-06 dùng nguồn C18 có bốn khóa K1–K4, amount120/−120/75/45 triệu VND; đủ quyền U-AB nếu đề không nói khác. Đề không cho thêm dữ kiện nguồn thì không tự tạo mã loại, số lượng hoặc kỳ tài chính số.

### Bài 1 — Tổng đúng, ba khóa thiếu

Đích chỉ có K1. Hãy tính physical rows, valid distinct keys, tập thiếu/thừa, tổng dương/âm/net và delta theo A/B. Viết điều kiện nghiệm thu bác bỏ câu “không có duplicate và net120 nên đạt”.

### Bài 2 — Hai ca cùng net120 nhưng khác nguyên nhân

Ca A thêm một bản K1 và một bản K2 vào bộ chuẩn. Ca B thay K4 bằng một khóa X khác có cùng CompanyCode B và amount45, mọi field ngoài key giữ như K4. Tính các kiểm soát bị lệch ở mỗi ca và chọn phép kiểm bắt lỗi. Có thể dùng `COUNT(DISTINCT key)` hoặc chỉ so A/B để bắt cả hai không?

### Bài 3 — Null không biến mất theo phép COUNT

Một ứng viên giữ bốn dòng và mọi amount chuẩn nhưng LineItem của K4 là null. Hãy nêu count vật lý, count LineItem không-null, số dòng khóa lỗi và số K hợp lệ có thể chứng minh. Có được điền10 vì số tiền45 giống nguồn hay bỏ dòng này để expected=3 không? Nêu dữ kiện cần thu trước retest.

### Bài 4 — Mọi tổng đều khớp

Ứng viên đủ bốn K, nhưng K3 là65 và K4 là55. Tính delta từng khóa và các tổng của B. Viết cổng nghiệm thu bắt được lỗi. Nếu cùng K có hai payload75 và65, vì sao không chạy luôn phép join diff một–một hoặc chọn dòng cuối theo LoadTime?

### Bài 5 — Khóa ngắn và amount không phải khóa

Dùng **fixture độc lập**, không cộng vào DT-06:

| Dòng | Hệ | Công ty | Năm | Chứng từ | Item | Amount |
|---|---|---|---|---|---|---:|
| X1 | S1 | A | 2026 | 70001 | 10 | 20 |
| X2 | S1 | B | 2026 | 70001 | 10 | 30 |
| X3 | S1 | A | 2027 | 70001 | 10 | 40 |
| X4 | S2 | A | 2026 | 70001 | 10 | 50 |

Đếm khóa đầy đủ và khóa chỉ Document/Item. Bộ này chứng minh rủi ro gì khi bỏ system/company/year? Một fixture độc lập khác có hai chứng từ hợp lệ mỗi chứng từ75: `SUM(DISTINCT Amount)` cho bao nhiêu và mất bao nhiêu so với tổng đúng?

### Bài 6 — Nạp bù, retry và quyền

Trong DT-06 đã khôi phục L2, L3 ghi được K3 rồi mất kết nối trước K4. Lần tiếp tục sai append lại K3 và thêm K4. Hãy tính kết quả sai, viết retest đúng và một tiêu chí cho U-B/U-0. Nêu gói bằng chứng cần bàn giao để người vận hành không sửa lịch sử attempt lỗi thành thành công giả.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Physical1/distinct1; thiếu K2/K3/K4, thừa rỗng; dương120, âm0, net120. Delta A=+120, B=−120, toàn bộ0. GWT: Given oracle C18 đúng bốn K; When kiểm đích trước sửa; Then phải FAIL completeness với ba K thiếu, dù null0/trùng0/net120. Sau nạp bù cần đúng bốn K, dương240/âm−120, A0/B120 và từng amount đúng.

**Bài 2.** Ca A: physical6/distinct4; hai nhóm trùng, hai dòng dư, dương360/âm−240/net120, A0/B120. Count distinct riêng không bắt lỗi; cần physical/multiplicity theo K. Ca B: physical4/distinct4, mọi tổng/dấu/A/B khớp, nhưng thiếu K4 và thừa X; cần membership hai phía. Hai ca cho thấy không có một tổng count hoặc tiền duy nhất thay được cả bộ cổng.

**Bài 3.** Physical4, count LineItem3, một dòng khóa lỗi, ba K hợp lệ có thể so; K4 chưa có biểu diễn định danh hợp lệ ở đích. Không điền10 theo amount và không giảm expected. Thu raw/lineage L3, metadata và rule mapping LineItem, bằng chứng nguồn K4, phiên dữ liệu và tình trạng ghi/cách ly. Sửa ở tầng gây lỗi rồi retest bốn K/khóa lỗi0, không chỉ net120.

**Bài 4.** K3:65−75=−10; K4:55−45=+10; B vẫn120, toàn bộ120, số dương/âm giữ nguyên. Cổng: chênh field theo K phải rỗng sau khi hai phía cùng biên và duy nhất. Nếu K3 có hai payload thì uniqueness/conflict FAIL; join tạo nhiều cặp và LoadTime không tự là thứ tự nghiệp vụ có thẩm quyền. Cần xác minh source version/order/semantics và mapping trước khi tạo một biểu diễn hợp lệ.

**Bài 5.** Bốn khóa đầy đủ, một khóa Document/Item, net140. Bỏ company gộp X1/X2; bỏ year gộp X1/X3; bỏ system gộp X1/X4. Cách rút gọn không thể định danh đúng hạt. Hai chứng từ75 có tổng150 nhưng SUM(DISTINCT Amount)=75, mất75; bằng amount không có nghĩa là giao nhận lặp cùng chứng từ.

**Bài 6.** Trước timeout current có K1/K2/K3: ba dòng, A0/B75/net75. Append sai tạo K1/K2/K3/K3/K4: năm dòng/bốn K, dương315/âm−120, B195/net195. Retest theo cơ chế đã duyệt giữ một K3 và có K4, bốn dòng/bốn K, A0/B120, dương240/âm−120/net120; replay không đổi field. U-B chỉ K3/K4 amount75/45, không K A hoặc tổng ngoài phạm vi; U-0 không detail/aggregate kể cả export, lỗi mạng không thay deny. Giữ contract, mapping key, oracle, raw/attempt, bằng chứng durable K3, rule trước/sau, lineage nạp bù, diff field/khóa, thử quyền, manifest và người xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao unique key không đồng nghĩa tập dữ liệu đầy đủ?
2. Khi nào hai dòng có cùng K trong raw là hợp lệ, nhưng trong current là lỗi?
3. Khác nhau giữa duplicate key groups, rows in duplicate groups và excess rows là gì?
4. Vì sao kiểm null phải làm trên từng thành phần, không chỉ `COUNT(Document)`?
5. Nguồn trừ đích và đích trừ nguồn phát hiện hai vấn đề nào?
6. Tổng dương/âm và tập khóa đều khớp có loại được lỗi K3=65/K4=55 không?
7. Được phép xóa hóa đơn gốc khi đã nhận bản đảo có amount đối nhau không?
8. Vì sao không dùng oracle U-AB hoặc log raw rộng quyền để ký quyền U-B?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. Đích chỉ K1 đã unique nhưng thiếu K2/K3/K4 ở C18. Uniqueness kiểm số bản cho K đã xuất hiện, completeness kiểm K đáng lẽ phải xuất hiện.
2. Raw theo hạt delivery/attempt có thể ghi mọi lần giao nhận. Current của cùng phiên cần một trạng thái hợp lệ theo semantics đã chốt; không cộng các attempt thành tiền mới.
3. Với hai K mỗi K có hai bản: groups2, rows in groups4, excess2. Tổng physical có thể còn các K không trùng khác.
4. Có thể Document đầy đủ nhưng Company/Item null. COUNT biểu thức bỏ null, không đo physical; một dòng lỗi nhiều thành phần cũng không được đếm thành nhiều dòng lỗi.
5. Nguồn trừ đích là MISSING; đích trừ nguồn là UNEXPECTED so với cùng contract/biên/quyền. Cả hai rỗng vẫn cần kiểm multiplicity và field.
6. Không. Hai amount bù nhau trong cùng B, cùng dấu dương, giữ mọi tổng. Phải so từng amount theo K.
7. Không trong chỉ tiêu DT-06: giữ cả hai khóa riêng và amount đã có dấu. Chỉ thay công thức nếu có quyết định nghiệp vụ khác được phê duyệt, không sửa ngầm lúc đối soát.
8. Quyền và phạm vi khác nhau. U-B cần đúng hai K B/net120 và không có A; bằng chứng chi tiết A không được chia sẻ cho người chỉ có B. Kiểm qua các đường consumption/export thực tế phù hợp quyền.

</details>

## Checklist nghiệm thu khóa và tập chứng từ

- [ ] Đã ghi đúng source object, edition/release, consumer, chế độ tải và đối tượng đích.
- [ ] Hạt và từng thành phần khóa được chứng minh từ contract/metadata, không suy từ amount hoặc tên folder.
- [ ] Nguồn/đích cùng kỳ, vai trò ngày, ledger, trạng thái, currency và biên/phiên xác định.
- [ ] Quy tắc biểu diễn mã giữ số 0 đầu và không gộp khóa do chuẩn hóa chưa được duyệt.
- [ ] Đếm physical rows trước mọi DISTINCT và mọi filter che khóa lỗi.
- [ ] Kiểm null/rỗng/miền giá trị của mọi thành phần khóa ở cả nguồn lẫn đích.
- [ ] Nguồn kiểm soát có oracle duy nhất hoặc có quy tắc phiên/hạt được xác minh.
- [ ] Báo riêng nhóm trùng, dòng thuộc nhóm trùng và dòng dư của hiện trạng.
- [ ] Phân biệt raw delivery log, active/current và phiên công bố.
- [ ] So cả MISSING lẫn UNEXPECTED trên đầy đủ K, không chỉ một phía.
- [ ] So amount, currency và các field hợp đồng theo K sau khi vượt cổng uniqueness.
- [ ] Tổng theo công ty/mã tiền/dấu không che được cặp bù hoặc sai field cùng nhóm.
- [ ] Nạp bù L2 và L3 giữ đúng bốn chứng từ DT-06 và không công bố ở giai đoạn chỉ net0.
- [ ] Replay không làm tăng dòng hiện trạng hoặc đổi amount/field; không tuyên bố rộng hơn ca đã thử.
- [ ] U-A/U-B/U-AB/U-0 được kiểm theo đúng đường đọc, truy ngược, filter và export.
- [ ] Giữ lỗi, nguyên nhân, attempt/rule version và retest liên kết; mốc hoàn tất chỉ sau bằng chứng đủ.
- [ ] Phân biệt PASS fixture với hỗ trợ/continuity/hiệu năng/quyền runtime còn NOT_TESTED.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ khái niệm/cú pháp và hành vi sản phẩm được chỉ rõ. Fixture, khóa rút gọn K1–K4, các biến thể lỗi, SQL đối chiếu và mã hồ sơ là thiết kế học tập; không phải bảng, role hay giao diện SAP chuẩn. Đối chiếu đúng phiên bản, source và target trước khi triển khai.

1. [SAP HANA SQL Reference — COUNT Function (Aggregate), 2.0 SPS08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?version=2.0.08): phân biệt count dòng, biểu thức và distinct khi có null.
2. [SAP HANA SQL Reference — TRIM Function (String)](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20f266137519101480abfc0aeb6c9dc3.html): xử lý khoảng trắng theo cú pháp và giới hạn null; không thay hợp đồng chuẩn hóa khóa.
3. [SAP HANA Cloud SQL Reference — SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): GROUP BY/HAVING, joins, set operations và yêu cầu quyền đọc; kiểm cardinality bằng kết quả kỳ vọng.
4. [SAP Datasphere — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html): prerequisites và khóa theo loại nguồn/container, không áp một quy tắc cho mọi đường extraction.
5. [SAP Datasphere — Add or Create a Target Table in a Data Flow](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/0fa780568975458dbd90d11d1d81f2d9.html): tùy chọn cập nhật theo primary key ở data flow; không đồng nhất với mọi replication flow.
6. [SAP Datasphere, SAP BW bridge — Handling Data Records with Errors](https://help.sap.com/docs/SAP_BW_BRIDGE/107a6e8a38b74ede94c833ca3b7b6f51/42fbd598481e1a61e10000000a422035.html): ví dụ lỗi dữ liệu/khóa và lớp xử lý lỗi trong đúng phạm vi BW bridge; không coi đó là bảo đảm của mọi đối tượng BW/4HANA.
7. [SAP Analytics Cloud — Import Data Source Reference](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/4c002a6b954d43f18f3712cb10ac3cdc.html): vai trò primary key đối với tính nhất quán phân trang trong các tuyến import được tài liệu mô tả.
8. [SAP Datasphere — Column Properties and Profiling](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/32654ada324643b6a39690f673b92459.html): profiling, thuộc tính cột và khai báo key trong bối cảnh công cụ; dữ liệu mẫu/preview không thay phép đối soát toàn phạm vi.
