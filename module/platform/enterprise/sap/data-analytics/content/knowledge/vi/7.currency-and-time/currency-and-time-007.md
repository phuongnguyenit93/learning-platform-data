# Kiểm tra quy đổi thùng sang chiếc theo từng vật tư

> **Trọng tâm bài học:** kiểm chứng lượng thùng sang chiếc theo đúng vật tư, đơn vị và phiên quy cách từ từng dòng chứng từ tới báo cáo. **Nguyên tắc cốt lõi:** chỉ chứng nhận kết quả khi giữ đúng tập khóa, dấu và quan hệ tử/mẫu; tổng 82 EA khớp không đủ nếu còn dòng sai, thiếu hệ số hoặc dữ liệu ngoài quyền.

## Mục tiêu học tập

1. Diễn giải và tính hai chiều của quan hệ đơn vị thay thế với đơn vị cơ sở theo từng vật tư.
2. Thiết kế khóa tìm quy cách, đường identity và kiểm soát không mất hoặc nhân dòng.
3. Đối chiếu số cơ sở nguồn với số tính lại bằng từng delta, tổng dương/âm và nhóm vật tư.
4. Phân biệt lượng lịch sử đã ghi nhận với lượng tương đương theo quy cách hiện tại.
5. Lập tiêu chí nghiệm thu cho thiếu hệ số, quy cách trùng, nguyên chiếc, chạy lại và phạm vi quyền.

Một báo cáo giao hàng hiển thị 5 thùng và 13 chiếc. Nếu nhân 5 với một hệ số đóng gói chung rồi cộng 13, nhóm phân tích có thể đưa ra một con số rất gọn nhưng sai. Cùng tên đơn vị “thùng”, vật tư A có 12 chiếc, vật tư B có 24 chiếc, còn vật tư C chỉ có 10 chiếc. Khi có hàng trả lại, giao lẻ hoặc thay đổi quy cách đóng gói, kiểm tra mỗi tổng cuối càng không đủ.

Bài học xây dựng một phép kiểm chứng từ dòng chứng từ SAP tới số lượng báo cáo, tập trung vào quan hệ **vật tư — đơn vị nhập — đơn vị cơ sở — hệ số quy đổi**. Số liệu, tên vật tư, tên cột logic và mã trạng thái trong ví dụ đều do bài học thiết kế; không phải dữ liệu thật, tên CDS chuẩn hay tuyên bố đã chạy trên một hệ thống SAP.

Sau bài này, người học có thể giải thích chiều nhân/chia của hệ số, lập tập đối chiếu theo vật tư, phát hiện join nhân dòng và phân biệt số cơ sở đã ghi nhận với số tính lại theo quy cách hiện tại. Phạm vi chính là hàng đếm chiếc với quy cách đóng gói cố định cho từng vật tư trong một phiên dữ liệu đã chốt; trường hợp tỷ lệ theo lô cần một hợp đồng nguồn khác, không được lặng lẽ dùng công thức đơn giản của bài.

## 1. Chốt đúng câu hỏi trước khi quy đổi

### 1.1. Ba câu hỏi nhìn giống nhau nhưng không cùng chỉ tiêu

| Câu hỏi nghiệp vụ | Số nên dùng | Bằng chứng cần giữ |
|---|---|---|
| Bao nhiêu chiếc đã được ghi nhận trên các dòng giao dịch thuộc kỳ? | Số cơ sở được nguồn ghi nhận, cùng định nghĩa dấu và phạm vi | Khóa dòng, số nhập/đơn vị nhập, số cơ sở/đơn vị cơ sở và mốc đọc nguồn |
| Nếu đóng gói theo quy cách đang có hôm nay, số thùng ấy tương đương bao nhiêu chiếc? | Số tính lại với phiên quy cách hiện tại, có nhãn riêng | Tập dòng đầu vào, phiên master, tử/mẫu và ngày chính sách |
| Còn bao nhiêu thùng nguyên và chiếc lẻ để bố trí đóng gói? | Một bài toán tách thương/số dư theo từng vật tư và quy cách | Số chiếc hợp lệ, số chiếc/thùng, chính sách thùng lẻ và dấu |

Bài thực hành chính trả lời câu hỏi thứ nhất, đồng thời tính lại bằng bộ hệ số đã chốt để kiểm chứng. Không đổi định nghĩa thành “quy cách hiện tại” khi thấy lệch với số nguồn. Bài cũng không dùng lượng phát sinh có dấu thay cho số tồn kho cuối kỳ: số tồn còn cần đầu kỳ và toàn bộ loại biến động thuộc phạm vi.

### 1.2. Đơn vị giống nhau không có nghĩa là hàng hóa thay thế được cho nhau

Sau quy đổi, có thể trình bày tổng 82 chiếc cho tập hàng đóng gói trong ví dụ nếu đó là chỉ tiêu đếm đơn vị hàng đã được nghiệp vụ chấp thuận. Tuy nhiên 36 chiếc A không thay thế cho 36 chiếc B trong quyết định đáp ứng đơn hàng. Báo cáo phải giữ phân tích theo vật tư; nhãn “82 chiếc, tổng các mã hàng trong phạm vi” không được biến thành “82 chiếc của một mặt hàng”.

Cùng lý do đó, “tổng số thùng” có thể là một chỉ tiêu đếm bao kiện riêng nếu doanh nghiệp định nghĩa như vậy, nhưng không thể dùng tổng thùng ấy với một hệ số duy nhất để suy số chiếc. Một thùng A và một thùng B đều là một bao kiện, song chứa số chiếc khác nhau.

### 1.3. Chỉ tiêu kiểm chứng của ví dụ

Hợp đồng `PACK-QTY-V1` quy định:

- Đọc các dòng phát sinh đã được chọn cho kỳ kiểm thử, không đọc tồn kho chụp tại cuối ngày.
- Giữ số lượng có dấu đã chuẩn hóa từ nguồn; dấu âm biểu thị chiều ngược lại trong bộ dữ liệu này.
- Đơn vị đích là chiếc của chính vật tư đó. Trong fixture, mã logic `EA` biểu thị chiếc, `BOX` biểu thị thùng.
- Chỉ chuyển đổi bằng bộ quy cách `PACK-2026-12-V1`, đã đối chiếu với bằng chứng đóng gói cho từng vật tư.
- Số nguồn đã ghi nhận và số tính lại là hai cột độc lập; chênh lệch không được tự sửa bằng ghi đè.
- Lỗi thiếu hệ số, hệ số không duy nhất hoặc đơn vị chưa nhận diện làm kết quả chưa đủ điều kiện công bố là tổng đầy đủ.

Không suy dấu từ dấu của tử/mẫu. Hệ số đóng gói phải dương; chiều nhập/xuất/trả lại thuộc ngữ nghĩa dòng giao dịch. Khi kết nối SAP thật, phải xác định nguồn đã trả số có dấu hay cần ánh xạ từ thông tin nghiệp vụ, tránh đổi dấu lần thứ hai.

## 2. Đọc quan hệ đơn vị và chiều quy đổi

### 2.1. Đơn vị cơ sở và đơn vị thay thế

Trong bối cảnh quản lý vật tư, đơn vị cơ sở là đơn vị làm mốc cho vật tư; đơn vị thay thế có quan hệ quy đổi về mốc đó. “Thùng” không phải một hằng số vật lý có số chiếc cố định cho mọi hàng hóa. Quan hệ phụ thuộc đúng sản phẩm, đúng không gian mã và dữ liệu quy cách được sử dụng.

SAP mô tả các thuộc tính `QuantityNumerator`, `QuantityDenominator` trong dữ liệu Product Units Of Measure để thể hiện quan hệ đơn vị thay thế với đơn vị cơ sở. Không chỉ lấy `AlternativeUnit` mà bỏ sản phẩm. Khi triển khai, kiểm tra schema, khóa và khả năng sử dụng của API/CDS tương ứng edition và release, thay vì đoán tên nguồn từ bài học. [Product Units Of Measure](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/2a8025c4ef00489381f29f5c8d30d227.html?locale=en-US&version=2602.500)

Trong fixture, quy ước được viết thành phương trình để không phải đoán ý nghĩa tên cột:

```text
Denominator × AlternativeUnit = Numerator × BaseUnit

q_base = q_alternative × Numerator / Denominator
q_alternative = q_base × Denominator / Numerator
```

Ví dụ vật tư A có tử số 24, mẫu số 2:

```text
2 BOX của A = 24 EA của A
1 BOX của A = 12 EA của A
3 BOX của A = 3 × 24 / 2 = 36 EA của A
36 EA của A = 36 × 2 / 24 = 3 BOX của A
```

Phải đọc cả hai số. Lấy riêng tử 24 sẽ biến 3 thùng A thành 72 chiếc. Đảo tử và mẫu sẽ cho 0,25 chiếc. Hai kết quả đều chạy được về mặt số học nhưng sai quan hệ nghiệp vụ.

SAP IBP giải thích cách đọc tử/mẫu theo lượng ở đơn vị cơ sở tương ứng với lượng ở đơn vị thay thế; đó là một nguồn để kiểm chứng chiều quan hệ, không phải chỉ thị sử dụng cấu hình IBP cho mọi báo cáo S/4HANA. [Mapping Master Data Attributes to Application Models](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/c1fb60cb1e9c49d99ada277ae57e9e6c/5f9077fdb58f4dfc8ef51f4066714721.html)

### 2.2. Tên hiển thị không phải khóa quy đổi

`EA`, `BOX`, “chiếc”, “thùng” trong ví dụ là mã và nhãn logic. Hệ thống thật có thể trả mã SAP nội bộ, mã ISO hoặc mô tả theo ngôn ngữ. Không giả định `PC`, `ST`, `EA` luôn là những chuỗi có thể thay thế trực tiếp trong mọi giao diện.

Bảng mapping đơn vị phải nêu loại mã đầu vào, nguồn mapping, loại mã đích và cách xử lý mã chưa biết. Chỉ đổi chữ “BOX” thành “EA” trên nhãn không chuyển đổi giá trị. Ngược lại, nhân hệ số xong mà vẫn để đơn vị nguồn khiến người đọc tưởng 36 chiếc là 36 thùng.

### 2.3. Không dùng quy đổi vật lý chung thay quy cách sản phẩm

Đổi mét sang centimét khác với đổi thùng của vật tư A sang chiếc của A. Khả năng conversion measure cho đơn vị trong SAP Datasphere không tự tạo ra dữ liệu “mỗi thùng của từng mã chứa bao nhiêu chiếc”. Tài liệu Datasphere giới hạn chuyển đổi đơn vị theo loại đo được hỗ trợ; nếu quan hệ cần vật tư thì thiết kế phải đưa đủ vật tư và hệ số tương ứng vào đường xử lý. [Create a Conversion Measure for Units](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html)

Tài liệu BW phân biệt nguồn hệ số từ đơn vị trung tâm với nguồn gắn reference InfoObject, bao gồm trường hợp theo vật tư. Đây là mô hình tham khảo có phiên bản, không phải cam kết mọi tùy chọn giao diện cũ đều xuất hiện trong BW/4HANA đang dùng. [Quantity Conversion Types](https://help.sap.com/saphelp_em92/helpdata/en/4a/27a96781661d10e10000000a42189b/content.htm?no_cache=true)

## 3. Hợp đồng dữ liệu đủ để kiểm tra

### 3.1. Hạt của chứng từ và hạt của hệ số

Một dòng phát sinh phải có khóa duy nhất được chứng minh từ nguồn. Fixture dùng khóa `(SourceSystem, Client, DocumentYear, Document, Item)`. Đó là khóa của bộ học tập, không phải tuyên bố rằng mọi chứng từ SAP dùng đúng năm trường này. Nguồn thật có thể cần thêm cấp phân chia, dòng con hoặc định danh khác.

Một quan hệ quy đổi trong fixture có khóa `(SourceSystem, Client, Material, AlternativeUnit, PackSnapshot)`. Bộ dữ liệu đảm bảo mỗi vật tư chỉ có một đơn vị cơ sở trong snapshot. Nếu nguồn có thêm chiều xác định hệ số thì phải bổ sung chiều đó; không thêm `Plant` vào khóa chỉ vì giao dịch có nhà máy, cũng không bỏ nó nếu hợp đồng nguồn thực sự dùng hệ số theo một cấp khác.

| Cột logic | Vai trò kiểm chứng | Kiểm tra bắt buộc |
|---|---|---|
| SourceSystem, Client | Phân biệt không gian mã nguồn | Không ghép hai mã vật tư giống nhau từ nguồn/tenant khác |
| Material | Chọn đúng quy cách | Giữ mã đầy đủ, kể cả số 0 đầu nếu thuộc định danh |
| EntryQuantity, EntryUnit | Số và đơn vị tại đầu vào | Không làm mất dấu; không gán đơn vị bằng suy đoán từ nhãn báo cáo |
| PostedBaseQuantity, PostedBaseUnit | Số cơ sở nguồn đã ghi nhận cho cùng dòng | Cùng loại số lượng, cùng dòng và ngữ nghĩa dấu với cột nhập |
| AlternativeUnit, BaseUnit | Hai đầu của quan hệ | Đơn vị nhập phải khớp đầu nguồn; đơn vị đích phải đúng chiếc |
| Numerator, Denominator | Quan hệ số học | Không thiếu; đều lớn hơn 0; không chia số nguyên ngoài ý muốn |
| PackSnapshot | Phiên dữ liệu quy cách đã dùng | Truy được lô trích xuất và bằng chứng quy cách |
| SourceSnapshot | Mốc đọc giao dịch | Dùng cùng tập dòng khi so nguồn và đích |
| ConversionStatus | Kết quả kiểm tra một dòng | Tách hợp lệ, identity, thiếu hệ số và nhiều hệ số |

`PackSnapshot` là phiên do thiết kế dữ liệu học tập đặt ra. Không giả định bảng quy cách chuẩn của SAP tự có lịch hiệu lực đủ để chọn đúng quy cách lịch sử của mọi chứng từ. Muốn tái hiện quá khứ, cần nguồn và chính sách lịch sử đã xác minh.

### 3.2. Nguyên tắc không làm rơi hoặc nhân dòng

Trước join, có 8 khóa dòng giao dịch. Sau tìm hệ số, vẫn phải có 8 dòng kết quả kiểm tra, bao gồm dòng lỗi nếu có. Đừng dùng inner join rồi chỉ kiểm tra tổng phần còn lại; dòng thiếu quy cách có thể biến mất mà không để lại dấu vết.

Mỗi dòng cần một trong hai đường hợp lệ:

1. Đơn vị nhập đã là đơn vị cơ sở của đúng vật tư: giữ số, ghi `IDENTITY`.
2. Đơn vị nhập khác đơn vị cơ sở: tìm đúng một quan hệ có đủ khóa, kiểm tra tử/mẫu rồi tính.

Đường identity vẫn cần xác minh vật tư và đơn vị cơ sở. Nó không phải cơ chế cho mọi mã đơn vị lạ đi qua với hệ số 1. Nếu số nhập thiếu, đơn vị nhập trống hoặc loại đại lượng sai thì dù giá trị bằng 0 cũng chưa phải dòng hợp lệ.

### 3.3. Số lượng dòng và số lượng hàng là hai kiểm soát khác nhau

Cần giữ đồng thời số dòng đầu vào, số dòng kết quả, số khóa duy nhất, tập khóa và số lượng theo vật tư. Hai dòng ngoài phạm vi có thể triệt tiêu số lượng; kết quả vẫn đúng tổng nhưng sai dữ liệu. Join với bảng mô tả nhiều ngôn ngữ hoặc nhiều snapshot cũng có thể nhân giao dịch dù công thức quy đổi hoàn toàn đúng.

## 4. Ví dụ hoàn chỉnh: 8 dòng, 3 vật tư và tổng 82 chiếc

### 4.1. Phạm vi và dữ liệu quy cách

Tất cả dòng thuộc nguồn `SYS1`, client `100`, kỳ `2026-12`, source snapshot `MOV-2026-12-T0`. Các vật tư là hàng đóng gói cố định, đơn vị cơ sở `EA`. Đã được nghiệp vụ cho phép nhập thùng lẻ trong fixture khi kết quả là số chiếc nguyên; không suy quy định này cho hệ thống khác.

Bộ quy cách `PACK-2026-12-V1`:

| Material | Mô tả học tập | AlternativeUnit | Numerator | Denominator | BaseUnit | Diễn giải kiểm chứng |
|---|---|---|---:|---:|---|---|
| P-A | Bộ lọc A | BOX | 24 | 2 | EA | 2 thùng = 24 chiếc, tức 12 chiếc/thùng |
| P-B | Van B | BOX | 24 | 1 | EA | 1 thùng = 24 chiếc |
| P-C | Cảm biến C | BOX | 10 | 1 | EA | 1 thùng = 10 chiếc |

Bảng chỉ liệt kê quan hệ thùng cần dùng. Danh mục vật tư của fixture cũng xác nhận P-A, P-B, P-C đều có BaseUnit=EA. Vì vậy dòng nhập EA có thể đi đường identity, không phụ thuộc việc bảng quan hệ trên có một dòng EA/EA riêng hay không. Đây là lựa chọn của mô hình học tập; khi dùng một API cụ thể phải tôn trọng schema và dữ liệu nguồn của API đó.

### 4.2. Chứng từ học tập

DocumentYear=2026. Các tài liệu D001–D008 đều có Item=10 và số lượng nguồn đã được chuẩn hóa dấu đúng một lần. Cột số cơ sở nguồn được cung cấp để người học đối chiếu, không phải giá trị được suy từ đáp án sau khi chạy.

| ID | Document | Material | EntryQuantity | EntryUnit | PostedBaseQuantity | PostedBaseUnit | Diễn giải |
|---|---|---|---:|---|---:|---|---|
| R01 | D001 | P-A | 3 | BOX | 36 | EA | Phát sinh tăng theo thùng |
| R02 | D002 | P-A | 6 | EA | 6 | EA | Phát sinh tăng theo chiếc |
| R03 | D003 | P-A | -0.5 | BOX | -6 | EA | Dòng chiều ngược theo nửa thùng |
| R04 | D004 | P-B | 2 | BOX | 48 | EA | Thùng của B khác A |
| R05 | D005 | P-B | 12 | EA | 12 | EA | Phát sinh tăng theo chiếc |
| R06 | D006 | P-B | -1 | BOX | -24 | EA | Dòng chiều ngược một thùng B |
| R07 | D007 | P-C | 1.5 | BOX | 15 | EA | Một thùng rưỡi C |
| R08 | D008 | P-C | -5 | EA | -5 | EA | Dòng chiều ngược theo chiếc |

Trong các khối tính và mã logic, dấu chấm là dấu thập phân. Các dòng này chỉ minh họa một tập phát sinh có dấu; không gọi R03 hay R06 là một loại movement type SAP cụ thể, và không mặc định chúng tự liên kết hủy với một dòng khác nếu dữ liệu không cung cấp liên kết đó.

### 4.3. Đối chiếu từng dòng

```text
R01:  3.0 × 24 / 2 =  36 EA
R02:  6.0            =   6 EA  [IDENTITY]
R03: -0.5 × 24 / 2 =  -6 EA
R04:  2.0 × 24 / 1 =  48 EA
R05: 12.0            =  12 EA  [IDENTITY]
R06: -1.0 × 24 / 1 = -24 EA
R07:  1.5 × 10 / 1 =  15 EA
R08: -5.0            =  -5 EA  [IDENTITY]
```

Mỗi dòng có `Delta = RecalculatedBaseQuantity - PostedBaseQuantity`. Tám delta đều bằng 0. Chỉ ghi “tổng delta = 0” chưa đủ: cần cả số dòng delta khác 0 và tổng trị tuyệt đối delta, tránh sai tăng ở dòng này bù sai giảm ở dòng khác.

| Material | Số dòng | Tổng dương EA | Tổng âm EA | Tổng có dấu EA | Tổng nguồn EA | Chênh |
|---|---:|---:|---:|---:|---:|---:|
| P-A | 3 | 42 | -6 | 36 | 36 | 0 |
| P-B | 3 | 60 | -24 | 36 | 36 | 0 |
| P-C | 2 | 15 | -5 | 10 | 10 | 0 |
| Tổng phạm vi | 8 | 117 | -35 | 82 | 82 | 0 |

Bằng chứng tối thiểu của lần đối chiếu:

```text
Contract: PACK-QTY-V1
SourceSnapshot: MOV-2026-12-T0
PackSnapshot: PACK-2026-12-V1
InputRows = OutputAuditRows = DistinctSourceKeys = 8
ConvertedRows = 5; IdentityRows = 3; ErrorRows = 0
PositiveEA = 117; NegativeEA = -35; NetEA = 82
MismatchRows = 0; SumAbsoluteDeltaEA = 0
ProductBreakdown = {P-A: 36, P-B: 36, P-C: 10}
ScopeStatus = CERTIFIED_FOR_FIXTURE
```

Tên trạng thái cuối có nghĩa bộ mẫu học tập đạt kiểm chứng, không phải đã nghiệm thu kết nối hay runtime SAP thật.

### 4.4. Vì sao quy đổi sau tổng bị sai?

Gộp các dòng BOX sẽ được:

```text
3 - 0.5 + 2 - 1 + 1.5 = 5 BOX
Các dòng EA: 6 + 12 - 5 = 13 EA
```

Nếu tự dùng 12 chiếc/thùng cho toàn bộ: `5 × 12 + 13 = 73 EA`, thấp hơn đúng 9 chiếc. Cầu nối lỗi cho thấy P-A không lệch, P-B bị tính `1 BOX × 12 + 12 = 24` thay vì 36, còn P-C bị tính `1.5 × 12 - 5 = 13` thay vì 10. Hai phần chênh `-12 + 3 = -9` giải thích chính xác 73 − 82.

Nếu lấy 24 cho toàn bộ sẽ ra 133 EA, lệch +51. Không được chọn hệ số nào làm tổng “gần báo cáo cũ nhất”. Hệ số phải có căn cứ độc lập cho từng vật tư.

Có thể tối ưu bằng gộp các dòng **cùng vật tư, cùng đơn vị, cùng phiên hệ số và cùng quy tắc xử lý** rồi nhân, nếu phép tính tuyến tính và không có làm tròn dòng thay đổi kết quả. Tuy nhiên đường bằng chứng vẫn phải truy về dòng. Điều không được làm là bỏ các chiều quyết định hệ số trước khi quy đổi; bài dùng tính từng dòng để quan sát rõ sai lệch.

### 4.5. Luồng xử lý và các điểm chặn

```mermaid
flowchart TD
    A["Chốt tập khóa và snapshot giao dịch"] --> B["Kiểm tra số lượng và mã đơn vị"]
    B --> C{"Đơn vị nhập là đơn vị cơ sở?"}
    C -->|Đúng và vật tư hợp lệ| D["Giữ số và ghi IDENTITY"]
    C -->|Không| E["Tìm quy cách theo nguồn vật tư đơn vị phiên"]
    E --> F{"Đúng một hệ số dương?"}
    F -->|Có| G["Tính số chiếc bằng tử chia mẫu"]
    F -->|Không| H["Giữ dòng lỗi và chặn chứng nhận tổng"]
    D --> I["So số cơ sở nguồn và tập khóa"]
    G --> I
    I --> J["Tổng hợp theo vật tư và đơn vị đích"]
    H --> K["Hồ sơ sửa dữ liệu và chạy lại"]
    J --> L["Công bố số kèm phạm vi và mốc dữ liệu"]
```

Một thiết kế chỉ xuất bảng tổng cuối sẽ khó chỉ ra R04 dùng nhầm hệ số của A. Thiết kế giữ cột quy cách trên bảng kiểm tra giúp người nghiệp vụ đọc được “2 thùng B nhân 24” mà không phải suy từ truy vấn kỹ thuật.

### 4.6. Hồ sơ nghiệm thu đầu-cuối đã điền cho fixture

Sản phẩm bàn giao `PACK-CHECK-01` dùng hợp đồng `PACK-QTY-V1`, giao dịch `MOV-2026-12-T0` và quy cách `PACK-2026-12-V1`. Hồ sơ gồm bảng tám khóa với cặp lượng/đơn vị nguồn, quan hệ được chọn, lượng tính lại và delta; bảng tổng theo vật tư ở mục 4.3; cùng ma trận quyết định dưới đây. Người phụ trách dữ liệu xác nhận mapping và quyền đọc, người phụ trách quy cách xác nhận ba phương trình đóng gói, người kiểm thử tính số kỳ vọng độc lập rồi đối chiếu kết quả. Các vai trò này là phân công của tình huống học tập, không phải tên role SAP chuẩn.

Bốn quyết định thiết kế có lý do cụ thể:

1. **Chọn quan hệ trước khi bỏ chiều vật tư.** Giữ nguồn, client, vật tư, đơn vị và phiên hệ số vì tổng 5 BOX không còn đủ để phân biệt 12/24/10 EA mỗi thùng. Chỉ tối ưu tổng hợp khi đã chứng minh các chiều quyết định hệ số giống nhau.
2. **Giữ hai cột nguồn và tái tính.** `PostedBaseQuantity` là đối chứng, không bị ghi đè bằng `RecalculatedBaseQuantity`; nhờ vậy phiên A=18 còn được nhận diện là chỉ tiêu mới 97 EA, không biến thành việc “sửa” quá khứ.
3. **Lưu audit cho mọi khóa, kể cả identity và lỗi.** Thiết kế này phát hiện R07 thiếu hệ số trong khi vẫn giữ R08 hợp lệ; không để inner join tạo một tổng có vẻ đầy đủ từ phần còn lại.
4. **Đánh giá dòng, nhóm và tổng trong đúng quyền.** Tổng ròng có thể che sai lệch bù nhau, còn tổng ngoài quyền có thể lộ dữ liệu. Vì thế 82 chỉ được đi cùng đúng tám khóa và breakdown 36/36/10 trong phạm vi U-ALL; U-A chỉ đối chiếu ba khóa và 36 EA.

| Cổng | Given — đầu vào | When — thao tác | Then — đầu ra bắt buộc và kết luận mẫu |
|---|---|---|---|
| G1 — nhận đủ dữ liệu | U-ALL được phép đọc fixture và hai snapshot đã chốt | Đếm khóa trước/sau lookup | Đủ 8 khóa nguồn và 8 dòng audit; 5 CONVERTED, 3 IDENTITY, không lỗi. Thiếu hoặc nhiều hơn phải dừng chứng nhận. |
| G2 — đúng quan hệ | Ba quy cách 24/2, 24/1 và 10/1 | Tái tính từng dòng rồi so cặp lượng cơ sở nguồn | Cả 8 delta bằng 0, mismatch=0 và tổng trị tuyệt đối delta=0; đơn vị đích từng dòng là EA. |
| G3 — tổng hợp và trình bày | Chỉ các dòng hợp lệ của G1–G2 | Tính nhóm, tổng và kiểm file xuất | P-A/P-B/P-C=36/36/10 EA; dương 117, âm -35, ròng 82 EA. Bảng xuất giữ vật tư, đơn vị, snapshot và khóa được phép xem. |
| G4 — ngoại lệ thiếu quan hệ | Ca riêng bỏ P-C/BOX khỏi V1 | Chạy lại với đủ tám giao dịch | R07 lỗi; R08 vẫn identity; phần hợp lệ 67 EA, 1 lỗi, NOT_CERTIFIED. Ca xử lý lỗi đạt nếu chặn công bố tổng đầy đủ, không phải nếu cố ra 82. |
| G5 — khôi phục và chạy lại | Khôi phục đúng quan hệ P-C/BOX=10/1 theo quy trình | Chạy lại cùng tập khóa thay vì append kết quả cũ | Trở lại 8 dòng/82 EA, không thành 16 dòng/164 EA; giữ liên hệ lần thử trước/sau và bằng chứng sửa. |
| G6 — chống bù sai | Ca riêng R01 sai +12 và R04 sai -12 EA | So delta dòng bên cạnh tổng | Tổng vẫn 82, nhưng mismatch=2 và tổng trị tuyệt đối delta=24 EA; quyết định FAIL. |
| G7 — phạm vi người đọc | U-A chỉ được xem P-A | Mở KPI, chi tiết và xuất dữ liệu | Chỉ R01–R03, 36 EA; không trả khóa B/C hay tổng 82 ngoài quyền qua đường khác. |

**Kết luận hồ sơ mẫu:** G1–G3 đủ chứng minh phép đối chiếu chuẩn của fixture; G4–G7 kiểm tra cách xử lý lỗi, chạy lại và quyền bằng những ca độc lập. Nếu cổng lỗi bị che hoặc runtime chưa truy được nguồn quy cách đã duyệt, chưa ký nghiệm thu triển khai. Khi chạy trên SAP thật, thay kết quả kỳ vọng bằng quan sát có truy vết; không sao chép nhãn PASS từ hồ sơ học tập và không sửa master sản xuất để làm ca thử.

## 5. Hiện thực logic mà không làm mất bằng chứng

### 5.1. Mã giả xử lý một dòng

Mã dưới đây mô tả hợp đồng, không phải hàm có sẵn trong SAP và không phải câu lệnh đưa thẳng vào production. Kiểu số thập phân, API tìm hệ số và cách xử lý null phải được hiện thực theo nền tảng được chọn.

```text
for each movement in selected_source_rows:
    audit.source_key = movement.full_source_key
    audit.entry_quantity = movement.signed_entry_quantity
    audit.entry_unit = normalize_known_unit_code(movement.entry_unit)
    audit.material = movement.full_material_id

    if quantity is missing or material is missing or unit is unknown:
        emit audit with ERROR_INPUT; continue

    base_unit = confirmed_base_unit(material, source_namespace, pack_snapshot)
    if base_unit is missing or base_unit != requested_target_unit:
        emit audit with ERROR_TARGET; continue

    if entry_unit == base_unit:
        result = decimal(entry_quantity)
        status = IDENTITY
    else:
        matches = lookup_exact_relations(source_namespace, material,
                                          entry_unit, pack_snapshot)
        if count(matches) != 1:
            emit audit with ERROR_MISSING_OR_AMBIGUOUS_FACTOR; continue
        n = matches.numerator; d = matches.denominator
        if n is missing or d is missing or n <= 0 or d <= 0:
            emit audit with ERROR_FACTOR; continue
        result = decimal(entry_quantity) * decimal(n) / decimal(d)
        status = CONVERTED

    if whole_piece_required and result is not an integer:
        emit audit with ERROR_QUANTITY_GRANULARITY; continue

    emit source key, result, base_unit, n/d if used, status, snapshots

```

Không dùng `COALESCE(factor, 1)` cho đường chuyển đổi, không dùng `ABS(quantity)` và không thay null bằng 0 để phép SUM luôn có kết quả. Một dòng nhập 0 có vật tư/đơn vị/hệ số sai vẫn phải lộ lỗi dữ liệu; “nhân gì cũng ra 0” không chứng minh đường quy đổi đúng.

### 5.2. Kiểm tra cardinality trước phép nhân

Nếu P-B/BOX có hai dòng quy cách giống nhau trong cùng snapshot, giá trị hệ số có thể trông vô hại vì đều là 24. Nhưng join một-nhiều vẫn nhân R04 và R06. Fixture sẽ có 10 dòng thay vì 8 và tổng thành 106 EA: đóng góp ròng BOX của B là +24 bị cộng lần thứ hai.

Không chữa bằng `SUM(DISTINCT result)`: R01 và tổng của một dòng khác có thể cùng số hợp lệ, phép DISTINCT sẽ xóa nhầm. Cũng không chọn `MAX(factor)` để giấu hai quan hệ mâu thuẫn. Phải làm rõ khóa, phiên và nguyên nhân trùng ở dữ liệu tham chiếu; chỉ khi đã chứng minh hai bản sao kỹ thuật tương đương mới xử lý loại trùng theo quy tắc có tài liệu.

Một bảng kiểm soát join nên ghi được:

```text
source_key -> number_of_factor_matches
R01 -> 1
R02 -> IDENTITY
R03 -> 1
R04 -> 1
R05 -> IDENTITY
R06 -> 1
R07 -> 1
R08 -> IDENTITY
```

Đừng đặt một khai báo cardinality “to one” trong mô hình rồi coi đó là bằng chứng dữ liệu thực tế duy nhất. Cần chạy kiểm tra số bản ghi và khóa của phiên dữ liệu dùng để tính.

### 5.3. Đơn vị ngữ nghĩa ở lớp tiêu thụ

Trong Datasphere, measure số lượng cần liên hệ cột đơn vị phù hợp. Sau tính, `ConvertedQuantity` phải đi với `ConvertedUnit`; `EntryQuantity` vẫn đi với `EntryUnit`. Gắn semantic type giúp mô tả dữ liệu, không tự sửa phép join hoặc hệ số sai. [Specify Semantic Types for Measures and Attributes](https://help.sap.com/docs/r/c8a54ee704e94e15926551293243fd1d/cloud/en-US/f7272c0e8be34ce782d04304580c0243.html)

Nếu SAC chỉ tiêu thụ số đã quy đổi thành EA, phải biết tầng upstream đã chuyển đổi để không nhân lần nữa. Nếu người dùng được chọn đơn vị đích, cần công bố rõ lựa chọn ấy là thùng của **từng vật tư**, không hứa rằng một tổng nhiều mã luôn chuyển được thành số thùng có cùng ý nghĩa. Xuất dữ liệu phải kèm đơn vị và trạng thái, không chỉ cột số đã định dạng.

## 6. Đối chiếu với nguồn SAP theo cùng ngữ nghĩa

### 6.1. Chọn đúng hai cặp số lượng

Một dịch vụ nghiệp vụ có thể chứa lượng đặt hàng, lượng giao, lượng nhập, lượng cơ sở, lượng theo đơn vị định giá hoặc lượng còn mở. Không lấy một cột có chữ “quantity” bất kỳ làm đối chứng. Hồ sơ nguồn phải mô tả chính xác:

- Đối tượng nghiệp vụ và đường đọc đã được cho phép.
- Khóa hạt nguồn, cách nhận diện dòng con và liên kết chứng từ nếu có.
- Cặp số lượng/đơn vị nhập và cặp số lượng/đơn vị cơ sở có tương ứng cùng giao dịch không.
- Trạng thái chứng từ, kỳ, dấu, quyền người đọc và mốc cập nhật.
- Các quy tắc phát sinh số cơ sở của nghiệp vụ đó, gồm làm tròn hoặc hệ số đã được lưu nếu nguồn có cung cấp.

Tên cột logic `PostedBaseQuantity` không đảm bảo cột ấy có sẵn trong mọi API. Nếu chưa có nguồn trả số cơ sở cùng hạt, ghi rõ hạn chế và đối chiếu bằng đường nghiệp vụ được phép khác. Đừng tự mở bảng nội bộ chỉ vì một ví dụ nói tới tên trường.

### 6.2. Phân biệt dữ liệu quy cách hiện tại với bằng chứng lịch sử

Giả sử ngày 20/12, quy cách A được cập nhật thành 18 EA/BOX. Nếu chạy lại các dòng cũ của fixture bằng quy cách mới, R01 thành 54 thay vì 36 và R03 thành -9 thay vì -6. P-A thành 51 thay vì 36; tổng toàn tập thành 97 thay vì 82.

Chênh +15 không chứng minh giao dịch nguồn đã bị sửa. Nó chứng minh đã dùng một chính sách quy đổi khác cho cùng lượng nhập. Báo cáo đối chiếu quá khứ phải giữ số cơ sở nguồn hoặc đủ bằng chứng hệ số sử dụng khi ghi nhận. Nếu muốn trình bày lượng tương đương quy cách hiện tại, tạo chỉ tiêu khác, giữ cả 82 theo ghi nhận và 97 theo giả định mới, đồng thời giải thích cầu nối.

Không gắn cột `ValidFrom` tự tạo vào master hiện tại rồi gọi đó là lịch sử SAP. Có thể cần snapshot, change history được hỗ trợ, dữ liệu hệ số trên chứng từ hoặc một mô hình quản trị riêng; lựa chọn nào cũng cần kiểm chứng khả năng đọc và ý nghĩa thời gian.

### 6.3. Kết quả khác quyền không được chữa bằng nới quyền

Giả sử người U-A chỉ được đọc P-A, người U-ALL được đọc cả ba vật tư. Với cùng snapshot và hợp đồng, U-A phải có R01–R03, tổng 36 EA; U-ALL có R01–R08, tổng 82 EA. Hai tổng khác nhau là đúng vì khác phạm vi được phép.

Nếu bảng chi tiết U-A chỉ có A nhưng thẻ tổng vẫn trả 82, không cấp thêm quyền B/C để “khớp” hai màn hình. Kiểm tra đường tính tổng, cache, tham số và chính sách công bố dữ liệu. Hồ sơ đối chiếu chỉ chia sẻ các khóa/số lượng người nhận được phép xem; bảng quy cách truy cập được không có nghĩa người đó được xem toàn bộ giao dịch vật tư.

## 7. Ngoại lệ phải có kết quả mong đợi

### 7.1. Thiếu quy cách không phải một chiếc mỗi thùng

Thêm độc lập R09: P-D, `2 BOX`, nguồn ghi `16 EA`, nhưng bộ quy cách chưa có P-D/BOX. Tám dòng cũ vẫn tính ra 82 EA; dòng mới chưa quy đổi được. Hồ sơ cần ghi `InputRows=9`, `ValidRows=8`, `ErrorRows=1`, `KnownSubtotalEA=82`, `ScopeStatus=NOT_CERTIFIED`.

Không công bố “tổng là 82” như thể không có R09; cũng không lấy 16/2=8 rồi tự ghi master từ một giao dịch mà chưa được phê duyệt. Số nguồn 16 là bằng chứng cần điều tra, không tự động là thẩm quyền sửa quy cách. Sau khi người có trách nhiệm xác nhận 8 EA/BOX và dữ liệu quy cách được cập nhật đúng quy trình, chạy lại mới kỳ vọng 98 EA và 9 dòng hợp lệ.

### 7.2. Chiếc lẻ và chính sách làm tròn

Với P-B, 0.5 BOX cho 12 EA, không mâu thuẫn tính nguyên chiếc. Nhưng 0.1 BOX cho 2.4 EA. Trong hợp đồng hàng không chia nhỏ của fixture, dòng thứ hai phải bị đánh dấu vi phạm tính nguyên, không tự làm tròn thành 2 hoặc 3 rồi xem là đúng.

Với một vật tư khác cho phép số lượng lẻ, 2.4 có thể hợp lệ. Vì vậy tiêu chí “EA phải nguyên” là quy định nghiệp vụ của phạm vi, không phải định luật chung của mọi hệ thống SAP. Ghi rõ độ chính xác tính toán, độ chính xác nguồn, quy tắc làm tròn nếu được phép và độ chính xác hiển thị. Giá trị hiển thị 2 không đủ để biết nguồn là 2 hay 2.4.

### 7.3. Tỷ lệ theo lô không được ép về tỷ lệ cố định vật tư

Một số hàng có quan hệ đơn vị thay đổi theo lô. SAP mô tả batch-specific units of measure với hệ số kế hoạch và hệ số thực tế theo lô; đây không phải trường hợp có thể luôn thay bằng một dòng cố định từ danh mục vật tư. Nếu phát hiện nguồn dùng loại quan hệ này, dừng áp hợp đồng `PACK-QTY-V1` và làm rõ khóa lô, nguồn hệ số, thời điểm và chính sách kế hoạch/thực tế trước khi công bố số. [Batch-Specific Units of Measure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/79feb753128eb44ce10000000a174cb4.html?locale=en-US&version=2025.002)

Tương tự, đừng trộn trọng lượng cả bì, trọng lượng tịnh, dung tích bao bì và số chiếc chỉ vì chúng nằm trên cùng bản ghi Product Units Of Measure. “Thùng có gross weight 8 kg” không trực tiếp có nghĩa “8 chiếc”.

### 7.4. Hệ số không hợp lệ và phiên dữ liệu chưa đồng bộ

Mẫu số 0 phải bị chặn trước phép chia. Tử số âm không được dùng để diễn đạt hàng trả lại. Số thập phân phải được tính với kiểu và độ chính xác đã chọn; không dùng phép chia nguyên khiến hệ số nhỏ hơn 1 biến thành 0.

Nếu giao dịch được tải ở T1 nhưng master vẫn ở T0, cần chỉ ra độ trễ và quan hệ nào chưa sẵn sàng. Có thể giữ phiên báo cáo đã chứng nhận trước đó với nhãn mốc cũ, hoặc xuất phần đã xử lý kèm cảnh báo theo chính sách; không âm thầm bỏ dòng để dashboard luôn xanh. Khi chạy lại sau sửa, cùng khóa nguồn chỉ được tính một lần.

## 8. Bộ ca kiểm thử độc lập

Mỗi ca sau bắt đầu lại từ fixture 8 dòng và bộ quy cách V1, trừ khi ô điều kiện ghi khác. Không cộng dồn chênh lệch giữa các ca. Những thay đổi cố ý gây lỗi chỉ dùng trong dữ liệu kiểm thử được phép, không sửa quy cách hay chứng từ sản xuất.

| Ca | Thay đổi/thao tác | Kết quả mong đợi và bằng chứng |
|---|---|---|
| T01 | Chạy fixture chuẩn | 8 khóa, 5 dòng chuyển đổi, 3 identity, P-A/P-B/P-C=36/36/10, tổng 82 EA, mọi delta 0 |
| T02 | Dùng tử 24 nhưng bỏ mẫu 2 của A | A thành 66 thay vì 36; tổng 112; R01 +36, R03 -6, chênh ròng +30 EA |
| T03 | Dùng 12 EA/BOX cho mọi vật tư | Tổng 73, chênh -9; giải thích B -12 và C +3, không chỉ sửa nhãn |
| T04 | Lấy trị tuyệt đối lượng nhập | Tổng 152 thay vì 82, vì 117 + 35; mất ngữ nghĩa chiều ngược |
| T05 | Bỏ quan hệ P-C/BOX | R07 lỗi, không biến mất; tổng phần tính được 67 EA gồm cả R08 -5; 1 lỗi và chưa chứng nhận tổng |
| T06 | Nhân đôi quan hệ P-B/BOX cùng snapshot | Cổng uniqueness FAIL; nếu join sai sẽ có 10 dòng và 106 EA; không dùng DISTINCT để vá |
| T07 | Đổi mẫu số P-A thành 0 | R01/R03 lỗi trước chia; vẫn giữ khóa và hai dòng lỗi; không sinh vô cực/0 hợp lệ |
| T08 | Đổi tử số P-B thành -24 | Kiểm tra hệ số FAIL, không hợp thức hóa bằng số lượng âm của R06 |
| T09 | Chuyển mã BOX thành nhãn “thùng” mà không mapping được | ERROR_INPUT, không tự coi nhãn là khóa đơn vị nội bộ |
| T10 | R02 đã EA nhưng vẫn nhân 12 | R02 sai thành 72; toàn tập 148; identity phải giữ đúng 6 |
| T11 | U-A chỉ có quyền P-A | Đúng ba khóa R01–R03 và 36 EA, không lộ khóa B/C qua tổng hoặc export |
| T12 | Dùng quy cách A=18 EA/BOX để tính lại toàn bộ dòng cũ | Chỉ tiêu tính lại là 97; số nguồn vẫn 82; không kết luận nguồn lịch sử sai |
| T13 | Thêm R09 P-D 2 BOX, thiếu quan hệ, nguồn 16 EA | 9 dòng kiểm tra; phần tính được 82, 1 lỗi; sau quy cách được xác nhận 8 EA/BOX mới kỳ vọng 98 |
| T14 | Thêm độc lập X1 P-B 0.1 BOX | Kết quả toán 2.4 EA; vi phạm quy định nguyên chiếc của fixture; không làm tròn ngầm để đạt |
| T15 | Một hệ thống SYS2 cũng có mã P-A với quy cách 6 EA/BOX | Join thiếu SourceSystem phải bị phát hiện; fixture SYS1 không được lấy 6 hay nhân đôi do trùng mã |
| T16 | Chạy lại cùng lô giao dịch sau cập nhật master đúng V1 | Tập khóa và tổng vẫn 8/82; không append thành 16 dòng/164 EA |

Ở T05, tổng 67 là `82 - 15`, không phải 72. R08 -5 EA của C vẫn là dòng identity hợp lệ; loại cả vật tư C sẽ khiến kiểm tra sai phạm vi. Đây là lý do trạng thái nên được ghi ở mức dòng trước khi tổng hợp.

## Lỗi thường gặp và cách sửa

Đi theo thứ tự: **cùng tập khóa → cùng loại số lượng và dấu → cùng cặp đơn vị → cùng hệ số/phiên → cùng phép tính → cùng cách tổng hợp/hiển thị**. Nếu tập khóa đã khác thì chưa cần đổi công thức.

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hành động và bằng chứng chạy lại |
|---|---|---|
| A đúng nhưng B/C lệch | Dùng một hệ số toàn cục hoặc join thiếu Material | Hiện tử/mẫu theo từng dòng, đối chiếu ba quy cách và cầu nối -12/+3 của ca T03 |
| Phần quy đổi BOX của A bị gấp đôi | Bỏ Denominator=2 | Chứng minh phương trình 2 BOX=24 EA, chạy lại R01/R03 và giữ delta riêng |
| Dòng giảm làm tổng tăng | ABS hoặc chuẩn hóa dấu hai lần | So ngữ nghĩa nguồn và giá trị trước/sau dấu; kiểm tra tổng dương 117 và tổng âm -35 |
| Mất một phần hàng nhưng không báo lỗi | Inner join hoặc lọc chỉ dòng CONVERTED | Giữ bảng audit cho cả identity/lỗi; đối chiếu tập khóa nguồn với đầu ra |
| Số dòng tăng sau gắn đơn vị | Nhiều snapshot/ngôn ngữ/hệ số khớp cùng khóa | Kiểm cardinality, sửa điều kiện join và dữ liệu tham chiếu thay vì SUM DISTINCT |
| Tất cả giá trị rất lớn | Đã lấy số cơ sở rồi nhân hệ số lần nữa | Truy lineage cột đầu vào; so R02 identity và cặp số cơ sở nguồn |
| Quá khứ đổi dù không có chứng từ mới | Master hiện tại được áp lại cho dòng cũ | Chốt chính sách, giữ số ghi nhận và số tính lại riêng, công bố snapshot |
| Hiển thị đúng số nhưng đơn vị sai | Nhân xong không đổi cột đơn vị hoặc chỉ đổi nhãn | Kiểm measure–unit ở model, bảng chi tiết, tooltip và file xuất |
| Tổng vẫn khớp nhưng có dòng sai | Sai tăng và sai giảm triệt tiêu | Kiểm số dòng delta khác 0, tổng trị tuyệt đối delta và tập khóa |
| Kết quả ngoài quyền xuất hiện ở thẻ | Đường tổng hợp/cache khác phạm vi chi tiết | Kiểm danh tính và truy vấn thực thi, không nới quyền để chữa số |

Đừng dùng “tổng gần đúng” làm tiêu chí nghiệm thu một quan hệ đóng gói chính xác. Chỉ chấp nhận dung sai khi đã chỉ rõ nguồn độ chính xác, quy tắc làm tròn và cách tính dung sai; không đặt một tỷ lệ sai số chung để che lỗi sai hệ số hay mất dòng.

## Bài thực hành

Dùng độc lập fixture và quy cách V1 ở mục 4. Không áp các lỗi của mục 8 trừ khi bài yêu cầu. Khi ghi kết quả, phải kèm đơn vị, phạm vi vật tư, trạng thái và bằng chứng dòng.

### Bài 1 — Từ quan hệ tới số lượng

1. Viết phương trình quan hệ đơn vị cho P-A và P-B.
2. Tính 2.5 BOX của A và 2.5 BOX của B sang EA.
3. Tính ngược 60 EA của A và 60 EA của B sang BOX. Giả định thùng lẻ được phép trong phép tính, chưa phải quyết định đóng gói vận hành.
4. Giải thích tại sao hai kết quả BOX khác nhau dù cùng 60 EA.

### Bài 2 — Tìm lỗi sau tổng hợp

Một báo cáo giữ đúng 8 dòng nhưng bỏ Material khi gộp BOX, sau đó áp hệ số 12 rồi cộng các dòng EA.

1. Tính số báo cáo và chênh lệch với 82 EA.
2. Lập cầu nối theo P-A/P-B/P-C.
3. Nêu tối thiểu hai trường phải giữ tới thời điểm chọn hệ số, ngoài giá trị số lượng.
4. Viết điều kiện nghiệm thu có thể phát hiện lỗi dù tổng tình cờ khớp ở một bộ dữ liệu khác.

### Bài 3 — Thiếu dữ liệu quy cách

Thêm X2: vật tư P-C, 2 BOX, nguồn ghi 20 EA. Trong riêng ca này, quan hệ P-C/BOX bị thiếu đối với toàn bộ lần chạy; các quan hệ A/B và danh mục đơn vị cơ sở vẫn hợp lệ.

1. Có bao nhiêu dòng đầu vào, bao nhiêu dòng tính được và bao nhiêu dòng lỗi?
2. Tổng phần tính được là bao nhiêu? R08 có bị loại không?
3. Có được công bố tổng 102 EA chỉ vì số cơ sở nguồn đã đủ không? Phân biệt chỉ tiêu nguồn và phép tái tính đang kiểm chứng.
4. Sau khi quy cách được sửa đúng thành 10 EA/BOX và chạy lại, kết quả kỳ vọng là gì?

### Bài 4 — Quy cách hiện tại và số quá khứ

Chỉ thay quy cách P-A thành 18 EA/BOX trong một phiên mới, không sửa giao dịch, không sửa số cơ sở nguồn. Các vật tư khác giữ nguyên.

1. Tính lại R01, R03, tổng A và tổng toàn tập.
2. Nêu chênh lệch với số ghi nhận và lý do không kết luận giao dịch lịch sử sai.
3. Đề xuất hai nhãn cột không gây hiểu lầm khi người dùng muốn xem cả hai chính sách.
4. Nêu bằng chứng còn thiếu nếu mục tiêu là chứng minh hệ số nào thực sự được dùng khi ghi nhận dòng cũ.

### Bài 5 — Chặn lỗi bị triệt tiêu

Tạo một ca riêng từ fixture: số tính lại của R01 bị sai tăng 12 EA, R04 bị sai giảm 12 EA; tất cả dòng khác và tập khóa giữ nguyên.

1. Tổng tính lại và tổng delta là bao nhiêu?
2. Số dòng mismatch và tổng trị tuyệt đối delta là bao nhiêu?
3. Vì sao chỉ chụp ảnh hai tổng số 82 chưa đủ?
4. Viết một tiêu chí nghiệm thu gồm điều kiện đầu vào, thao tác và kết quả bắt buộc.

## Câu hỏi tự kiểm tra

1. Vì sao không thể coi BOX→EA là một hệ số chung dù cả ba vật tư đều có BaseUnit=EA?
2. Khi tử=24 và mẫu=2, 1 BOX bằng bao nhiêu EA? Đảo chiều chuyển đổi thì dùng công thức nào?
3. Có phải mọi dòng EntryUnit=BaseUnit đều được đi qua dù mã vật tư chưa xác minh?
4. Tại sao hai bản ghi quy cách cùng giá trị vẫn có thể gây sai tổng?
5. Khi quy cách thay đổi, cần phân biệt hai loại chỉ tiêu nào để báo cáo cũ không tự đổi nghĩa?
6. Khi nào phải mở rộng ra hệ số theo lô thay vì tiếp tục dùng master cố định theo vật tư?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** A: 2 BOX=24 EA, tức 12 EA/BOX; B: 1 BOX=24 EA. Vì vậy 2.5 BOX của A là 30 EA, của B là 60 EA. Chiều ngược: 60 EA của A là 5 BOX, của B là 2.5 BOX. Cùng số chiếc không đồng nghĩa cùng số bao kiện vì quy cách theo vật tư khác nhau. Các phép tính chưa khẳng định nghiệp vụ được xuất nửa thùng.

**Bài 2.** BOX ròng=5, EA trực tiếp=13, kết quả sai 73 EA, delta=-9 EA. A=36 không lệch; B=24 thay vì 36, delta=-12; C=13 thay vì 10, delta=+3. Phải giữ ít nhất Material và EntryUnit, thực tế còn SourceSystem/Client, phiên hệ số và các chiều quyết định khác. Điều kiện nghiệm thu không chỉ so tổng: cùng tám khóa nguồn, mỗi dòng có hệ số đúng vật tư/phiên hoặc identity, mismatch=0 và tổng trị tuyệt đối delta=0; đối chiếu thêm các nhóm 36/36/10.

**Bài 3.** Có 9 dòng đầu vào. R07 và X2 cùng thiếu quan hệ P-C/BOX nên 2 dòng lỗi, 7 dòng tính được. R08 -5 EA vẫn hợp lệ; phần tính được bằng 82−15=67 EA. Có thể báo riêng tổng số cơ sở **do nguồn cung cấp** là 102 EA nếu đường đọc và các kiểm soát của chỉ tiêu nguồn đã được xác minh; không được gọi đó là phép tái tính đã đạt. Phép tái tính hiện vẫn NOT_CERTIFIED với 2 lỗi. Sau sửa, giữ đúng 9 khóa, 6 dòng chuyển đổi và 3 identity, không lỗi, tổng tính lại 102 EA, chênh từng dòng 0 so số nguồn đã cho.

**Bài 4.** R01=54, R03=-9, A=54+6−9=51 EA. Tổng mới=51+36+10=97 EA; chênh +15 so số nguồn 82. Đây là tính lại theo quy cách mới, không tự chứng minh số nguồn cũ sai. Nhãn gợi ý: “Số chiếc theo ghi nhận nguồn, MOV-2026-12-T0” và “Số chiếc tương đương quy cách hiện tại, PACK-V2”. Muốn chứng minh hệ số lịch sử cần bằng chứng trên chứng từ, snapshot/change history có ý nghĩa đúng hoặc nguồn hỗ trợ khác đã được kiểm chứng, không chỉ master hiện tại.

**Bài 5.** Tổng tính lại vẫn 82 EA, tổng delta=0; có 2 dòng mismatch và tổng trị tuyệt đối delta=24 EA. Ảnh tổng không thấy các sai lệch bù nhau. Tiêu chí mẫu: với cùng snapshot và tám khóa nguồn, khi tái tính bằng quy cách V1, từng dòng phải bằng số cơ sở nguồn theo đúng vật tư và đơn vị, mismatch=0, sum(abs(delta))=0; ca cố ý sai R01/R04 phải FAIL dù tổng bằng 82.

</details>

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. BOX là quy cách đóng gói theo sản phẩm; ở fixture hệ số lần lượt 12, 24 và 10. BaseUnit giống nhau không làm hệ số trở thành cùng một giá trị.
2. 1 BOX=12 EA. Từ EA sang BOX: số EA nhân mẫu rồi chia tử; vẫn phải giữ đúng vật tư và chính sách thùng lẻ.
3. Không. Cần xác nhận vật tư, đơn vị cơ sở và loại mã đơn vị trước; đơn vị chưa biết hoặc vật tư không rõ không được mặc định identity.
4. Join có thể nhân một dòng giao dịch thành hai. Giá trị hệ số bằng nhau không bảo đảm số bản ghi sau join đúng.
5. Số cơ sở đã được ghi nhận của giao dịch và số tương đương tính lại bằng một quy cách được chọn. Chúng có thể khác mà không có giao dịch mới.
6. Khi quan hệ thực tế phụ thuộc lô hoặc thuộc tính đặc thù khác, hoặc nguồn nghiệp vụ đã áp batch-specific UoM. Cần nguồn hệ số và khóa phù hợp trước khi áp công thức và công bố kết quả.

</details>

## Checklist nghiệm thu đối chiếu

- [ ] Câu hỏi là lượng phát sinh, lượng tồn hay lượng tương đương quy cách được ghi rõ.
- [ ] Đúng cặp số lượng/đơn vị của cùng hạt giao dịch, không lấy nhầm lượng đặt hoặc lượng định giá.
- [ ] Quy tắc dấu được xác minh và chỉ áp dụng một lần.
- [ ] Mã nguồn, mã vật tư và loại mã đơn vị được giữ đầy đủ.
- [ ] Mỗi dòng chuyển đổi tìm đúng một quan hệ cho vật tư và phiên đã chọn.
- [ ] Phương trình tử/mẫu được kiểm chứng bằng một quy cách đọc được bởi nghiệp vụ.
- [ ] Dòng đã ở đơn vị cơ sở đi đường identity sau kiểm tra, không bị quy đổi lần nữa.
- [ ] Thiếu/không duy nhất hệ số, tử/mẫu không hợp lệ và mã đơn vị lạ được giữ thành lỗi có khóa.
- [ ] Số dòng, khóa duy nhất, tập khóa và các nhóm vật tư đều được đối chiếu.
- [ ] Tổng dương/âm và số dòng mismatch không bị che bởi tổng ròng bằng nhau.
- [ ] Hệ số hiện tại không bị dùng để ghi đè số nguồn lịch sử.
- [ ] Quy định nguyên chiếc, thùng lẻ, độ chính xác và làm tròn thuộc phạm vi đã được duyệt.
- [ ] Measure sau tính gắn đúng đơn vị đích ở mô hình, báo cáo và file xuất.
- [ ] Phạm vi quyền và snapshot giống nhau trên các đường đang được so sánh.
- [ ] Tổng phần hợp lệ có nhãn khác tổng đầy đủ đã chứng nhận khi còn dòng lỗi.
- [ ] Bộ bằng chứng phân biệt kết quả fixture với quan sát thực tế trên runtime SAP.

## Tài liệu tham khảo

Các nguồn SAP dưới đây phục vụ kiểm chứng ngữ nghĩa và khả năng sản phẩm. Chọn tài liệu đúng edition/release trước khi triển khai. Mọi mã, số liệu, pseudo-code, hợp đồng và bộ kiểm thử trong bài là thiết kế học tập riêng; tài liệu ở một sản phẩm không tự cấp khả năng hay quyền đọc dữ liệu của sản phẩm khác.

1. [SAP S/4HANA Cloud — Product Units Of Measure](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/2a8025c4ef00489381f29f5c8d30d227.html?locale=en-US&version=2602.500): các thuộc tính đơn vị thay thế và tử/mẫu trong phạm vi API được tài liệu mô tả.
2. [SAP S/4HANA — Units of Measure and Quantity Specifications](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/138bc95360267214e10000000a174cb4.html): vai trò đơn vị cơ sở và đơn vị thay thế trong dữ liệu vật tư.
3. [SAP IBP — Mapping Master Data Attributes to Application Models](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/c1fb60cb1e9c49d99ada277ae57e9e6c/5f9077fdb58f4dfc8ef51f4066714721.html): cách diễn giải quantity numerator/denominator trong quan hệ quy đổi.
4. [SAP CAR — ProductUOM](https://help.sap.com/docs/CARAB/e95c8443f589486bbfec99331049704a/0af173025a51417c8a4cdaea21a53645.html?locale=en-US&version=5.0.2): trường đơn vị thay thế, tử và mẫu chuyển về đơn vị cơ sở trong schema được chỉ rõ.
5. [SAP Datasphere — Create a Conversion Measure for Units](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html): phạm vi chuyển đổi đơn vị trong analytic model, không thay thế hệ số đóng gói theo vật tư.
6. [SAP Datasphere — Specify Semantic Types for Measures and Attributes](https://help.sap.com/docs/r/c8a54ee704e94e15926551293243fd1d/cloud/en-US/f7272c0e8be34ce782d04304580c0243.html): quantity measure và cột đơn vị đi kèm.
7. [SAP BW — Quantity Conversion Types](https://help.sap.com/saphelp_em92/helpdata/en/4a/27a96781661d10e10000000a42189b/content.htm?no_cache=true): phân biệt nguồn hệ số trung tâm và nguồn theo reference InfoObject; tài liệu bối cảnh BW đời cũ.
8. [SAP S/4HANA — Batch-Specific Units of Measure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/79feb753128eb44ce10000000a174cb4.html?locale=en-US&version=2025.002): trường hợp hệ số theo lô nằm ngoài giả định quy cách cố định của fixture.
