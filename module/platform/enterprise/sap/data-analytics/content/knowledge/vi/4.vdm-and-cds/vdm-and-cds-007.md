# Phân biệt mã, tên và văn bản phụ thuộc ngôn ngữ

> Mã định danh trả lời “đang nói về đối tượng nào”, còn tên và văn bản giúp người đọc nhận ra đối tượng đó trong một ngữ cảnh. Đổi ngôn ngữ hoặc cách hiển thị được phép đổi chữ, nhưng không được âm thầm đổi tập khóa, quyền truy cập hay số tiền của cùng một phạm vi đối chiếu.

## Mục tiêu học tập

- Phân loại mã nghiệp vụ, tên thuộc tính, văn bản của thành viên và nhãn trường trong một nguồn CDS cụ thể.
- Lập khóa cho đối tượng và khóa cho văn bản, bao gồm ngôn ngữ và hiệu lực khi nguồn thực sự có các chiều đó.
- Kiểm chứng phép lấy text không nhân dòng fact, không làm mất đối tượng thiếu bản dịch và không gộp các mã cùng tên.
- Đặc tả lựa chọn ngôn ngữ, ngày tham chiếu và fallback bằng bằng chứng của đúng runtime, thay vì đoán từ tên annotation.
- Bàn giao bảng đối chiếu mã–text–số liệu cho CDS, Datasphere, BW/4HANA hoặc SAC, có ca thử khác ngôn ngữ và khác quyền.

## 1. Các loại chữ nhìn giống nhau nhưng có vai trò khác nhau

Một bảng báo cáo có cột `ProfitCenter`, cột “Tên trung tâm lợi nhuận” và giá trị “Hỗ trợ”. Ba loại chữ này không thể thay thế cho nhau.

| Loại | Ví dụ minh họa | Câu hỏi trả lời | Có dùng làm danh tính ổn định không? |
|---|---|---|---|
| Mã nghiệp vụ của thành viên | `0001` | Đối tượng nào trong đúng miền mã? | Có, khi ghép đủ ngữ cảnh khóa của nguồn |
| Tên/thuộc tính trên master | `Name`, một tên pháp lý hoặc tên duy trì chung | Master đang lưu thuộc tính gì? | Không mặc định; tên có thể trùng hoặc thay đổi |
| Văn bản của thành viên theo ngôn ngữ | `vi: Hỗ trợ`, `en: Support` | Người dùng đọc đối tượng này bằng ngôn ngữ nào? | Không; là phần mô tả cho một mã |
| Nhãn hoặc trợ giúp của trường | “Trung tâm lợi nhuận”, “Profit Center” | Cột này có nghĩa gì? | Không; đây là metadata, không phải tên của từng thành viên |
| Tên kỹ thuật của phần tử CDS | `ProfitCenter`, `ProfitCenterName` | Trường nào đang được tham chiếu trong mô hình? | Dùng để định vị metadata; không phải giá trị mã của một bản ghi |

Từ “tên” tự nó không xác định được tính phụ thuộc ngôn ngữ. Một trường `Name` có thể là tên pháp lý không dịch, một trường tên hiển thị có thể được dịch; phải đọc định nghĩa và nguồn cung cấp. Cũng không được coi một chuỗi là mã chỉ vì nó không có dấu tiếng Việt.

Ví dụ hai profit center `0001` và `0002` đều có text “Hỗ trợ”. Chúng vẫn là hai đối tượng khác nhau. Ngược lại, cùng mã `0001` có “Hỗ trợ” ở tiếng Việt và “Support” ở tiếng Anh vẫn là một đối tượng trong cùng miền khóa. Đổi chế độ chỉ hiện mô tả không làm hai quy tắc này biến mất.

**Tách metadata translation khỏi data translation.** Dịch nhãn “Company Code” thành “Mã công ty” không tạo bản dịch cho tên từng công ty. Trong ABAP CDS, tài liệu SAP về `@EndUserText.label` mô tả nhãn có thể dịch của đối tượng/phần tử. Cơ chế đó không phải bảng text thành viên. Khi một màn hình đã có nhãn tiếng Việt nhưng tên sản phẩm vẫn tiếng Anh, cần kiểm tra hai lớp riêng, không vội kết luận bộ dữ liệu sai.

## 2. Bắt đầu từ khóa của đối tượng, không bắt đầu từ cột Name

### 2.1. Mã chỉ duy nhất trong miền đã xác định

Cần ghi rõ loại đối tượng và ngữ cảnh làm cho mã có nghĩa. Với một nguồn cụ thể, miền mã có thể cần hệ nguồn, client, controlling area, company code, chart of accounts hoặc khóa khác. Không áp một bộ khóa chung cho mọi loại master.

Trong bài này dùng miền giả định:

```text
ObjectKey = (SourceSystem, Client, ObjectType, ControllingArea, Code)
TextKey   = (ObjectKey, Language, ValidFrom)
Hiệu lực  = ValidFrom <= ReferenceDate < ValidTo
```

Đây là **hợp đồng của bộ mẫu**, không khẳng định mọi CDS profit center chuẩn có đúng bộ trường trên. Khi triển khai, phải kiểm chứng khóa và ý nghĩa thời gian của đúng provider được cấp quyền. Company Code có trong fact của mẫu nhưng không nằm trong khóa text này: text được duy trì cho profit center trong controlling area. Không thêm hoặc bỏ company vào phép ghép theo thói quen.

`S1/100/PROFIT_CENTER/K1/0001` và `S1/100/PROFIT_CENTER/K2/0001` là hai danh tính khác nhau. Nếu chỉ giữ `0001`, một bảng text của K2 có thể ghép vào fact K1. Số tiền có thể bị nhân hoặc đối tượng được gắn tên sai dù mô tả nhìn rất tự nhiên.

### 2.2. Lưu nguyên mã và kiểu dữ liệu

Giữ mã dưới kiểu chuỗi theo contract. Không đổi `0001` thành số `1`, tự cắt ký tự đầu hoặc upper-case toàn bộ mã mà chưa có quy tắc nguồn. Nếu UI hiển thị mã theo external format, phải lưu được mapping tới dạng dùng trong khóa, không nối bằng chuỗi người dùng nhìn thấy rồi cho rằng đã đối chiếu.

Các trường nên tách được trong hồ sơ:

| Thành phần | Ví dụ trong mẫu | Mục đích |
|---|---|---|
| `ObjectKey` | S1/100/PROFIT_CENTER/K1/0001 | Khóa đối chiếu và liên kết |
| `CodeRaw` | `0001` | Bảo toàn biểu diễn nguồn |
| `BusinessName` | Nếu có, lấy từ master đã xác định | Thuộc tính riêng; không giả định là bản dịch |
| `RequestedLanguage` | `vi` | Yêu cầu ngôn ngữ của lần tiêu thụ |
| `ResolvedLanguage` | `vi`, `en` hoặc rỗng | Text cuối thực sự đến từ đâu |
| `DisplayText` | Hỗ trợ | Chuỗi cho người đọc |
| `TextStatus` | `PRIMARY`, `FALLBACK`, `MISSING`, `AMBIGUOUS` | Giải thích chất lượng lựa chọn |
| `ReferenceDate` | 2026-11-30 | Mốc chọn hiệu lực trong bộ mẫu |

Không bắt buộc mọi app có đủ cột này trên màn hình. Bằng chứng hậu kiểm vẫn phải đủ để giải thích tên đã được chọn bằng quy tắc nào.

## 3. Đọc quan hệ text trong đúng CDS và đúng runtime

### 3.1. Cùng entity khác với text provider

SAP mô tả trường hợp `@ObjectModel.text.element` liên kết phần tử định danh với text có trong cùng entity. Tài liệu cho mô hình đó đề cập các text độc lập ngôn ngữ. Nếu nhu cầu cần nhiều bản dịch cho một mã, không tự nhét các bản dịch thành nhiều dòng master rồi dùng cùng phép cộng fact.

Một text provider riêng thường giữ mã và language, cùng trường text. Các dấu hiệu metadata cần kiểm tra có thể gồm `@ObjectModel.text.association`, `@Semantics.language`, `@Semantics.text` và loại text provider. Chúng giúp hiểu ý định mô hình, không thay bằng chứng dữ liệu về tính duy nhất của quan hệ.

Không chép toàn bộ annotation sang một entity khác để “bật dịch”. Trước hết phải trả lời: provider hiện tại có bản dịch không; association đi tới đâu; khóa đích gồm gì; text được runtime nào sử dụng; cần projection hay analytical query; khả năng đó có áp dụng cho edition/release đang chọn không.

### 3.2. Không suy hành vi OData thành hành vi mọi truy vấn

Tài liệu RAP “Getting Text Through Text Associations” mô tả ngữ cảnh text association mà runtime OData đọc text theo ngôn ngữ đăng nhập của consumer. Không cần tự đưa session property vào CDS trong chính cách dùng đó. Điều này **không có nghĩa** một SQL join trực tiếp tới cùng bảng text sẽ tự loại ngôn ngữ thừa.

Tài liệu RAP dành cho projection mô tả một cách khác: dùng text element với `localized` và liên kết tương ứng trong projection. Trong cách dùng được tài liệu này mô tả, text provider có khóa ngôn ngữ, view được project có association tới provider nhưng không dùng `@ObjectModel.text.association`; projection tham chiếu text element và đánh dấu `localized`. Vì vậy, không ghép hai mẫu annotation chỉ vì từng mẫu chạy riêng được. Nếu người học chỉ có quyền đọc metadata, đầu ra là xác nhận hoặc câu hỏi cần nhóm phát triển làm rõ, không phải yêu cầu tự sửa object chuẩn.

Đối với analytical CDS, SAP có hướng dẫn riêng về dimension, text view và cách chọn key/text. Khi text phụ thuộc thời gian, mốc được engine dùng phải được kiểm chứng theo query/provider. Không ép một điều kiện ngày phiên hiện tại vào mọi association để mô phỏng lịch sử: điều đó có thể xung đột với xử lý của analytical runtime.

### 3.3. Ba bằng chứng tối thiểu

1. **Metadata:** đối tượng và phần tử khóa, text association/text element, language và thuộc tính thời gian đã xác định.
2. **Dữ liệu được phép xem:** một mã có đủ hai ngôn ngữ, một mã thiếu dịch và một mã trùng tên với mã khác.
3. **Đầu ra tiêu thụ:** cùng selection, dữ liệu, quyền và ngày tham chiếu; khi đổi ngôn ngữ, khóa và measure vẫn đúng dù text thay đổi.

Một ảnh màn hình “Support” chưa chứng minh được source text, fallback hoặc mapping ngôn ngữ. Ngược lại, preview có hai dòng `en/vi` cho một mã không nhất thiết sai: đó có thể là grain hợp lệ của text provider, chỉ không được nối trực tiếp hai dòng ấy vào fact tiền.

## 4. Lựa chọn ngôn ngữ và fallback là một hợp đồng có thể thử

### 4.1. Đừng đoán định dạng mã ngôn ngữ

`en`, `EN`, mã nội bộ ABAP một ký tự và locale có vùng không mặc định là cùng một chuỗi khóa. Tài liệu SAP về ISOLA và language environment cho thấy hệ ABAP có biểu diễn ngôn ngữ nội bộ và mapping tương ứng. Cần xác minh mapping hoặc cơ chế chuyển đổi trên hệ đang dùng; không tự gán một ký tự nội bộ cho tiếng Việt và không lấy hai ký tự đầu của mọi locale.

Trong bộ mẫu dưới đây, `vi/en` là **mã quy ước của dữ liệu học tập**, không phải tuyên bố rằng text provider SAP dùng đúng giá trị ấy. Hồ sơ triển khai phải ghi `RequestedLanguage` nhận ở đâu và được chuyển sang khóa nguồn ra sao. Đường nhập dữ liệu vào kho cũng cần thống nhất mapping, không chỉ kiểm màn hình đăng nhập.

### 4.2. Chốt fallback trước khi xử lý thiếu dịch

Ví dụ một chính sách của sản phẩm dữ liệu có thể là:

1. Lấy text đúng `ObjectKey`, đúng `vi` và mốc hiệu lực.
2. Nếu không có, thử `en` với cùng object và mốc.
3. Nếu vẫn không có, hiển thị mã, đánh dấu thiếu text.
4. Nếu có hơn một text ở mức ưu tiên được chọn, báo xung đột; không dùng `MIN(Name)` hoặc chọn dòng đầu ngẫu nhiên.

Đây là chính sách minh họa do nhóm nghiệp vụ duyệt, **không phải fallback mặc định chung của SAP**. Một ứng dụng khác có thể không cho fallback hoặc dùng fallback text từ một thuộc tính riêng. Datasphere có lựa chọn cấu hình fallback text cho quan hệ text; phải kiểm thiết lập và đường tiêu thụ, không suy rằng mọi nơi tự quay về tiếng Anh.

Không gắn nhãn “bản dịch tiếng Việt” cho text đã lấy từ `en`. Có thể hiển thị `0003 — Dispatch [en]` và lưu `TextStatus=FALLBACK`. Phần `[en]` là quy ước giao diện của mẫu; sản phẩm thực tế quyết định cách báo thiếu dịch nhưng không được đánh mất nguồn gốc.

### 4.3. Phân biệt bốn tình trạng

| Tình trạng | Điều đã biết | Hành vi phù hợp với hợp đồng mẫu |
|---|---|---|
| Không có bản dịch ngôn ngữ yêu cầu | Mã hợp lệ, text chính không có | Giữ dòng fact, dùng fallback được duyệt hoặc mã |
| Không khớp master | Chưa chứng minh mã có bản ghi master trong phạm vi | Giữ thông tin lỗi riêng; không giả vờ là chỉ thiếu dịch |
| Không được cấp quyền xem text | Kết quả bị hạn chế theo quyền | Không tìm đường khác để lấy tên; báo giới hạn bằng chứng |
| Có nhiều text hợp lệ cùng ưu tiên | Mapping hoặc dữ liệu mâu thuẫn | Chặn lựa chọn text của khóa đó, không đánh dấu đạt |

Một `NULL` không tự nói nó thuộc hàng nào. Muốn kết luận cần bằng chứng được cấp quyền về master, text, ngôn ngữ, ngày và quan hệ. Không “chữa” tất cả `NULL` bằng chữ `Unknown` rồi bỏ qua nguyên nhân.

## 5. Sản phẩm mẫu: đổi chữ mà không đổi doanh thu

### 5.1. Phạm vi và dữ kiện

Công ty giả định cần báo cáo doanh thu thuần của kỳ tháng 11/2026. Tất cả fact thuộc `SourceSystem=S1`, `Client=100`, `ObjectType=PROFIT_CENTER`, `ControllingArea=K1`, ledger và tập tài khoản doanh thu đã được chốt; đơn vị là triệu VND. Số dương/âm dưới đây **đã là tác động doanh thu kinh doanh của bộ mẫu**, không phải dấu FI nguyên bản. Ngày tham chiếu text cho báo cáo lịch sử là 2026-11-30.

| Khóa fact | Công ty | Mã profit center | Tác động doanh thu | Ý nghĩa |
|---|---|---|---:|---|
| R1 | A | `0001` | +100 | Hóa đơn đã ghi sổ |
| R2 | A | `0001` | −20 | Điều chỉnh giảm |
| R3 | A | `0002` | +50 | Chứng từ gốc |
| R4 | A | `0002` | −50 | Chứng từ đảo thuộc cùng kỳ |
| R5 | B | `0001` | +70 | Doanh thu công ty B |
| R6 | B | `0003` | +30 | Doanh thu có mã thiếu text tiếng Việt |
| R7 | B | `0004` | −10 | Điều chỉnh có tên thay đổi sau kỳ báo cáo |
| **Tổng** | | **7 khóa** | **170** | Không loại cặp R3/R4 chỉ vì net bằng 0 |

Text giả lập:

| Controlling area | Mã | Language | Text | ValidFrom | ValidTo, không bao gồm |
|---|---|---|---|---|---|
| K1 | `0001` | vi | Hỗ trợ | 2026-01-01 | 9999-12-31 |
| K1 | `0001` | en | Support | 2026-01-01 | 9999-12-31 |
| K1 | `0002` | vi | Hỗ trợ | 2026-01-01 | 9999-12-31 |
| K1 | `0002` | en | Support | 2026-01-01 | 9999-12-31 |
| K1 | `0003` | en | Dispatch | 2026-01-01 | 9999-12-31 |
| K1 | `0004` | vi | Quản trị | 2026-01-01 | 2026-12-01 |
| K1 | `0004` | en | Administration | 2026-01-01 | 2026-12-01 |
| K1 | `0004` | vi | Dịch vụ | 2026-12-01 | 9999-12-31 |
| K1 | `0004` | en | Services | 2026-12-01 | 9999-12-31 |

Các text trên có cùng source/client/object type đã nêu. Một tập master khác còn có `K2/0001` với hai text ngôn ngữ, nhưng không thuộc miền của fact này. Giữ dòng đó trong bộ thử để phát hiện phép ghép chỉ theo `Code`.

Chính sách của case: yêu cầu `vi`, fallback sang `en`, cuối cùng dùng mã; báo cáo lịch sử dùng ngày 30/11. Text chỉ làm giàu đầu ra, không phải điều kiện loại fact. Mọi thay đổi cấu hình đều được thử ở dữ liệu mẫu hoặc môi trường được phép, không áp dụng lên hệ sản xuất thật trong bài này.

### 5.2. Kết quả đúng ở grain công ty–mã

| Công ty | ObjectKey rút gọn | Số khóa fact | Doanh thu | Text tiếng Việt lịch sử | Nguồn text |
|---|---|---:|---:|---|---|
| A | K1/`0001` | 2 | 80 | Hỗ trợ | vi, PRIMARY |
| A | K1/`0002` | 2 | 0 | Hỗ trợ | vi, PRIMARY |
| B | K1/`0001` | 1 | 70 | Hỗ trợ | vi, PRIMARY |
| B | K1/`0003` | 1 | 30 | Dispatch | en, FALLBACK |
| B | K1/`0004` | 1 | −10 | Quản trị | vi, PRIMARY |
| **A** | | **4** | **80** | | |
| **B** | | **3** | **90** | | |
| **A+B** | | **7** | **170** | | |

Phép tính độc lập: A = `100 − 20 + 50 − 50 = 80`; B = `70 + 30 − 10 = 90`. `0001` và `0002` cùng tên “Hỗ trợ” nhưng không được nhập làm một mã. Dòng có số 0 của A/0002 phải còn trong hồ sơ đối chiếu với hai chứng từ đóng góp. Nếu sản phẩm chọn ẩn dòng 0 trên UI, bộ kiểm chứng vẫn giữ tập fact và bằng chứng về việc ẩn đó.

Khi đổi yêu cầu sang `en`, các label là Support/Support/Dispatch/Administration. Tập R1–R7 và các số 80/90/170 không thay đổi. Khi giữ ngôn ngữ `vi` nhưng dùng ngày tham chiếu 10/12 theo một **góc nhìn tên hiện hành đã được yêu cầu riêng**, mã `0004` mang tên “Dịch vụ”, vẫn đóng góp −10. Không ghi đè tên lịch sử trong hồ sơ đã chốt ngày 30/11.

### 5.3. Ba quyết định thiết kế có lý do

1. **Khóa bằng mã đủ miền, hiển thị mã cùng text.** Quy tắc này giữ A/0001 khác A/0002 dù cùng chữ “Hỗ trợ”, đồng thời không ghép K2/0001 vào K1. Tên thay đổi hoặc bản dịch khác không làm mapping chứng từ đổi danh tính.
2. **Chọn text trước khi làm giàu fact.** Xác nhận tối đa một text ở mức ưu tiên được chọn cho mỗi ObjectKey/ngày/ngôn ngữ. Tình trạng thiếu bản dịch được quản lý bằng `TextStatus`, không dùng inner join để âm thầm xóa R6.
3. **Đóng gói mốc text và mốc fact trong hồ sơ lần chạy.** Tên tại ngày chốt và tên hiện hành là hai yêu cầu khác nhau. Việc đổi text không được dùng làm lời giải thích cho số tiền thay đổi nếu tập fact và quyền đã giữ nguyên.

### 5.4. Các lỗi thử độc lập từ cùng baseline

Mỗi hàng sau bắt đầu lại từ baseline, không cộng lỗi hàng trước vào hàng sau.

| Ca thử | Biến đổi sai | Kết quả có thể tính từ bộ mẫu | Kết luận |
|---|---|---|---|
| TXT-01 | Nối text K1 chỉ theo mã, bỏ language và thời gian | R1/R2/R5 nhân 2; R3/R4 nhân 2; R6 nhân 1; R7 nhân 4: **15 dòng, 290** | FAIL grain và tổng |
| TXT-02 | Như TXT-01, còn bỏ controlling area nên lấy thêm hai text K2/0001 | Thêm 6 dòng, thêm 300: **21 dòng, 590** | FAIL miền khóa |
| TXT-03 | Chọn đúng vi/ngày nhưng inner join, không fallback | R6 bị mất: **6 dòng, 140** | Không được gọi là tổng 170 của cùng scope |
| TXT-04 | Lọc vi nhưng quên ngày và vẫn inner join | R6 mất, R7 xuất hiện hai lần: **7 dòng, 130** | Số dòng bằng baseline vẫn không chứng minh đúng |
| TXT-05 | Bỏ cả R3/R4 rồi chỉ kiểm tổng | **5 khóa, vẫn 170** | FAIL tập khóa dù tổng A/B vẫn 80/90 |
| TXT-06 | Group theo text thay cho ObjectKey | Các mã 0001/0002 có thể bị gộp dưới “Hỗ trợ” | Tổng chưa chắc sai, nhưng mất cấp đối tượng và khả năng giải thích |

TXT-04 đặc biệt hữu ích: một dòng bị mất và một dòng bị nhân triệt tiêu nhau về **count**, nhưng không triệt tiêu về tiền. TXT-05 là trường hợp ngược: count thay đổi nhưng tổng không đổi. Vì vậy cổng nghiệm thu cần tập khóa, số dòng, số đối tác text theo khóa, subtotal và trạng thái fallback cùng lúc.

### 5.5. Hồ sơ bàn giao hoàn chỉnh của case

```yaml
case_id: TEXT-REVENUE-01
object_domain:
  source_system: S1
  client: '100'
  object_type: PROFIT_CENTER
  controlling_area: K1
fact_contract:
  period: '2026-11'
  measure: revenue_business_signed
  currency: VND
  scale: million
  expected_keys: [R1, R2, R3, R4, R5, R6, R7]
  expected_company_totals: {A: 80, B: 90}
  expected_total: 170
text_contract:
  requested_language: vi
  language_encoding: synthetic_ISO_style_for_training
  reference_date: '2026-11-30'
  validity_rule: 'from_inclusive_to_exclusive'
  priority: [vi, en, code]
  duplicate_at_selected_priority: reject
  missing_primary_text: retain_fact_and_mark_fallback
  display: code_and_text
  expected_fallback_codes: ['0003']
evidence:
  source_fixture: seven_fact_rows_and_scoped_text_rows_in_this_lesson
  baseline_language_test: vi_to_en_keeps_keys_and_amounts
  temporal_test: code_0004_historical_vs_current_label_only
  owner_decision: business_owner_approves_fallback_and_historical_view
```

Đây là sản phẩm mẫu được tính bằng tay, chưa phải log đo trên tenant SAP. Khi triển khai, hồ sơ thật phải bổ sung tên object/release, phiên bản mapping, người thực hiện, danh tính được thử, mốc cập nhật nguồn và bằng chứng kết quả. Không đổi chữ `synthetic` thành `verified_in_production` chỉ vì ví dụ đã có bảng số đẹp.

## 6. Quy trình kiểm chứng không che dòng trùng

```mermaid
flowchart TD
    A["Xác định đối tượng và miền khóa"] --> B["Phân biệt mã, tên và nhãn trường"]
    B --> C["Đọc text provider và runtime được phép"]
    C --> D["Chốt ngôn ngữ và ngày tham chiếu"]
    D --> E["Đếm text theo khóa và ưu tiên"]
    E --> F{"Có nhiều text cùng mức?"}
    F -->|Có| G["Ghi xung đột và chặn lựa chọn"]
    F -->|Không| H["Giải fallback có nguồn gốc"]
    H --> I["Làm giàu mà giữ khóa fact"]
    I --> J["So khóa, subtotal và tổng"]
    J --> K["Thử ngôn ngữ, thời gian và quyền"]
    K --> L["Bàn giao hồ sơ và các giới hạn"]
```

Để kiểm bằng SQL hoặc công cụ profiling được cấp quyền, có thể dùng tư duy sau. Đây là **pseudocode logic cho dữ liệu mẫu**, không phải DDL CDS chuẩn có thể sao chép nguyên vào hệ SAP:

```text
1. Chọn fact theo scope và quyền của đúng người kiểm thử.
2. Chuẩn hóa yêu cầu ngôn ngữ theo mapping đã được duyệt.
3. Chọn text trong cùng ObjectKey và khoảng hiệu lực được chốt.
4. Với từng ObjectKey, đếm text ở ngôn ngữ chính và fallback riêng.
5. Nếu mức ưu tiên đầu tiên có dữ liệu có count > 1: AMBIGUOUS.
6. Nếu count = 1: lấy text đó và lưu ResolvedLanguage.
7. Nếu mọi mức đều thiếu: dùng mã, TextStatus = MISSING theo hợp đồng.
8. LEFT ENRICH fact với tập text đã có tối đa một bản ghi mỗi ObjectKey.
9. So tập khóa fact trước/sau và các subtotal đã tính độc lập.
```

Không dùng `ROW_NUMBER() = 1` để “sửa” hai bản dịch cùng ưu tiên khi chưa có tiêu chí phân xử được duyệt. Cách đó làm kết quả trông duy nhất nhưng giấu lỗi nguồn. Tương tự, `DISTINCT` trên cả cột tiền sau join có thể loại hai chứng từ hợp lệ cùng số tiền, hoặc vẫn giữ các dòng text khác nhau; không thay thế cổng cardinality.

Trong kiểm nghiệm, thống kê ít nhất: số ObjectKey có text chính, thiếu text chính, đang fallback, hoàn toàn thiếu text và xung đột. Tách số khóa master khỏi số dòng fact bị ảnh hưởng. Một mã thiếu dịch có thể tác động hàng nghìn chứng từ; ngược lại, một mã chưa có fact trong kỳ không được cộng vào doanh thu chỉ vì xuất hiện trong text provider.

## 7. Đưa hợp đồng qua Datasphere, BW/4HANA và SAC

Ở SAP Datasphere, text entity là một thành phần mô hình có ngữ nghĩa riêng. Cần xác định quan hệ tới dimension, language column và điều kiện hiệu lực nếu mô hình có hỗ trợ/thiết lập thời gian. Cấu hình fallback text của một association không tự chứng minh rằng dữ liệu được nạp đủ các ngôn ngữ. Phải thử bằng một mã có bản dịch, một mã thiếu bản dịch và một mã có lịch sử tên.

Ở analytical CDS hoặc BW/4HANA, lựa chọn chỉ hiện key, chỉ hiện text hay cả hai có thể làm bề ngoài bảng thay đổi. Kết quả nghiệm thu phải đối chiếu theo member identity và ngữ nghĩa measure, không theo thứ tự chữ hoặc nhãn mà người xem đang chọn. Không suy quy tắc short/medium/long text và key date của một loại provider thành quy tắc cho mọi đối tượng BW.

Ở SAP Analytics Cloud, một số đường phân tích có chế độ hiển thị ID, description hoặc cả hai. Tài liệu add-in SAP Analytics Cloud cho Microsoft Office còn nêu ID độc lập ngôn ngữ là lựa chọn thích hợp cho công thức dùng qua nhiều ngôn ngữ. Điều đó không làm mọi description trong mọi model tự có đủ bản dịch. Cần thử **đúng loại model, connection và màn hình** thay vì dùng ảnh ở add-in để hứa một tùy chọn cho story không tương ứng.

Bộ kiểm xuyên lớp nên ghi:

| Ranh giới | Cần giữ | Bằng chứng |
|---|---|---|
| CDS → vùng dữ liệu/kho | Raw code, miền khóa, text language và hiệu lực cần dùng | Schema/mapping và tập mẫu trong quyền |
| Fact → dimension/text | Grain fact, tối đa một lựa chọn text theo contract | Phân bố đối tác, anti-join tập khóa, subtotal |
| Model → SAC | Member ID không bị thay bằng description | Bảng ID+description, công thức/filter theo ID |
| UI vi → UI en | Cùng selection, data state, quyền, mốc text | Cùng 7 khóa, A80/B90/170, text thay đúng |
| Hiển thị → tệp xuất | Không bỏ cột mã khi tệp cần truy vết | Kiểm ID/ngôn ngữ/text status và phạm vi người nhận |

Quyền phải thử ở cả đường dữ liệu lẫn text/value help phù hợp. U-A của mẫu chỉ được công ty A: kỳ vọng 4 khóa và doanh thu 80. Không vì text master có mã chung K1/0001 mà cấp cho U-A các fact công ty B. U-0 không được nhận tập fact được bảo vệ hoặc các số tổng 80/90/170 qua đường xuất thay thế. Nếu quyền text độc lập với quyền fact trong thiết kế thật, phải ghi rõ giới hạn được duyệt, không tự coi mọi tên master là bí mật hoặc đều công khai.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng text làm khóa master hoặc filter nghiệp vụ | Hai mã cùng tên bị gộp; đổi ngôn ngữ làm kết quả lựa chọn đổi | Lưu ObjectKey đủ miền, filter theo mã; text chỉ hiển thị/tìm kiếm với xác nhận mã |
| Cho rằng cột `Name` luôn độc lập ngôn ngữ | Dữ liệu nhiều ngôn ngữ được xử lý như một thuộc tính duy nhất | Đọc provider/annotation, kiểm bản ghi và runtime; ghi tính chất thật của trường |
| Nối text chỉ bằng mã | Trong mẫu có 15 dòng/290 hoặc 21/590 khi lẫn K2 | Thêm đúng miền, language và hiệu lực; kiểm count trước khi làm giàu |
| Inner join để bỏ dòng không có tiếng Việt | R6 mất, tổng 170 thành 140 | Giữ fact; xử lý fallback/thiếu dịch thành trạng thái riêng đã duyệt |
| Lọc đúng ngôn ngữ nhưng bỏ ngày | `0004` khớp hai tên; count có thể tình cờ đúng | Xác minh temporal contract và mốc engine thực sự dùng; thử sát biên 30/11–1/12 |
| Đánh đồng nhãn trường đã dịch với text thành viên | Kết luận “đã Việt hóa” dù bản dịch dữ liệu thiếu | Kiểm metadata label và master text ở hai bảng bằng chứng khác nhau |
| Gán mọi locale bằng quy tắc cắt chuỗi | Sai key nguồn hoặc mất một loại ngôn ngữ/vùng | Dùng mapping được xác minh trong hệ và giữ mã đầu vào/đầu ra trong hồ sơ |
| Dùng chữ `Unknown` hoặc tên fallback mà không lưu trạng thái | Không biết mã thiếu master, thiếu dịch hay bị hạn chế quyền | Giữ CodeRaw, RequestedLanguage, ResolvedLanguage và TextStatus |
| Chọn ngẫu nhiên text bằng `MIN`/dòng đầu | Giấu chồng hiệu lực hoặc mapping sai | Chặn khóa xung đột, tìm nguyên nhân, chỉ dùng quy tắc phân xử có phê duyệt |
| Thấy tổng đúng nên bỏ so tập khóa | Mất cặp R3/R4 vẫn 170, mất khả năng truy chứng từ | So cả khóa, số dòng, subtotal và các tình huống net-zero |

## 9. Bài thực hành

Mọi số liệu dưới đây là tình huống giả lập độc lập; không cộng các bài vào baseline mục 5.

### Bài 1. Hai mã cùng tên

Nguồn S2/client 200/controlling area C1 có fact `F1: A/0010/+60`, `F2: A/0020/+40`, `F3: A/0020/−40`. Text vi của cả 0010 và 0020 là “Dịch vụ”; en tương ứng là “Services” và “Support”. Có thêm mã 0010 trong C2, không thuộc fact.

Lập bảng kết quả ở grain mã đủ miền, gồm số khóa và số tiền; nêu một filter hợp lệ để lấy riêng 0010. Giải thích hai lỗi có thể xảy ra nếu chỉ group/filter bằng chữ “Dịch vụ”.

### Bài 2. Thiếu dịch và chồng hiệu lực

Tại ngày 30/11, mã 0100 có một text vi và một en; 0200 chỉ có một en; 0300 có hai text vi cùng hiệu lực và một en. Fact tương ứng là +70, +20, −5. Chính sách chính là vi, fallback en, cuối cùng mã; có hơn một text ở mức ưu tiên được chọn thì AMBIGUOUS, không tự rơi xuống mức thấp để giấu lỗi.

Lập bảng trạng thái text và số đối tác được chọn của ba mã. Nêu tổng fact, tổng của một inner join chỉ vi và cách quyết định công bố khi text 0300 chưa được xử lý. Không biến số liệu thiếu bằng chứng thành “đã đạt”.

### Bài 3. Hai lần chạy ở hai ngôn ngữ

Một báo cáo có ba fact `Q1=+90`, `Q2=−20` của công ty A/mã 0001 và `Q3=+30` của B/mã 0002. U-A chỉ được A; U-AB được cả hai. Lần vi của U-AB có đủ ba khóa/tổng 100. Lần en của U-AB còn Q1/Q2/tổng 70 vì 0002 thiếu en. Lần en của U-A cũng có tổng 70.

Lập bảng kết quả đúng cho hai người dùng, chỉ rõ run nào sai so với hợp đồng “text không loại fact”. Viết hai ca thử âm tính, trong đó có một ca chống lộ số liệu qua tệp xuất.

### Bài 4. Tên thay đổi sau kỳ chốt

Mã 0007 có text vi “Bắc” đến trước 01/12 và “Miền Bắc” từ 01/12. Ngày 03/12, báo cáo R1 của kỳ tháng 11 có hai fact +100/−10, tổng 90; contract text tại 30/11. Ngày 10/12, cùng hai fact được mở bằng chế độ tên hiện hành, tổng vẫn 90. Sau đó ngày 11/12 có fact điều chỉnh tháng 11 −5 đến muộn.

Bàn giao ba dòng quyết định cho: R1 lịch sử, lần xem tên hiện hành và bản dữ liệu sau điều chỉnh. Mỗi dòng phải có tập fact, tổng, ngày text, label và trạng thái công bố. Nêu ai cần xác nhận việc thay đổi và hai bằng chứng ngăn ghi đè R1.

## 10. Câu hỏi tự kiểm tra

1. Vì sao mã `0001` chưa đủ để xác định một đối tượng trong kho hợp nhất nhiều nguồn?
2. `@EndUserText.label` đã có tiếng Việt có chứng minh description của mọi thành viên được dịch không? Vì sao?
3. Khi một text association được runtime OData chọn theo ngôn ngữ người dùng, có thể suy mọi SQL join trực tiếp cũng tự chọn đúng không?
4. Vì sao “7 dòng trước, 7 dòng sau” và “tổng không đổi” đều chưa đủ để nghiệm thu quan hệ text?
5. Khi tên của cùng mã thay đổi mà số tiền cũng thay đổi, cần tách những trục bằng chứng nào trước khi kết luận lỗi bản dịch?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành</summary>

**Bài 1.** Bảng đúng theo cùng miền S2/200/C1:

| Mã | Tập khóa | Số khóa | Tổng |
|---|---|---:|---:|
| 0010 | F1 | 1 | 60 |
| 0020 | F2, F3 | 2 | 0 |
| Tổng | F1–F3 | 3 | 60 |

Filter riêng 0010 dùng đầy đủ source/client/object type/controlling area C1 và code 0010 theo contract, không chỉ điều kiện text bằng “Dịch vụ”. Group bằng text vi có thể gộp hai mã vào một nhóm 60 và làm mất dấu vết mã 0020 net-zero; filter bằng text vi còn chọn cả hai mã, trong khi đổi qua “Services” ở en có thể chỉ nhận 0010. C2/0010 phải không xuất hiện. Bảng vẫn giữ số 0 của 0020 trong chứng cứ dù UI có thể được phép ẩn nó.

**Bài 2.** Tách count ứng viên khỏi count được lựa chọn:

| Mã | Count vi | Count en | Kết quả chọn theo contract | Số đối tác cuối |
|---|---:|---:|---|---:|
| 0100 | 1 | 1 | PRIMARY vi | 1 |
| 0200 | 0 | 1 | FALLBACK en, ghi rõ nguồn | 1 |
| 0300 | 2 | 1 | AMBIGUOUS; không tự chọn en | Chưa có lựa chọn hợp lệ |

Tổng fact là `70+20−5=85`. Inner join chỉ vi tạo một dòng 70 và hai dòng −5, không có 0200: ba dòng nhưng tổng 60. Không thể gọi 60 là tổng của cùng tập fact 85. Cần giữ ba fact và trạng thái text, chặn phần lựa chọn text mâu thuẫn của 0300. Có thể công bố giá trị 85 kèm mã và cảnh báo text **chỉ khi** owner đã chấp nhận cơ chế công bố có điều kiện đó; nếu contract bắt buộc label đầy đủ thì chưa đạt cổng công bố. Phân biệt bằng chứng tiền đã kiểm được với text chưa quyết được, thay vì báo mọi thứ PASS.

**Bài 3.** Bảng kỳ vọng theo từng danh tính và ngôn ngữ, với cùng selection, data state và ngày text:

| Người dùng / ngôn ngữ | Tập fact kỳ vọng | Tổng đúng | Quan sát trong đề | Kết luận cần bàn giao |
|---|---|---:|---|---|
| U-A / vi | Q1, Q2 | 70 | Chưa có run vi của U-A | Expected đã xác định; phải chạy và giữ bằng chứng, chưa được ghi PASS |
| U-A / en | Q1, Q2 | 70 | Chỉ nêu tổng 70 | Tổng phù hợp; còn phải so hai khóa và quyền đầu ra, không suy từ total đơn lẻ |
| U-AB / vi | Q1, Q2, Q3 | 100 | Đủ ba khóa, tổng 100 | Phù hợp phần số liệu đã quan sát; giữ làm baseline đối chiếu ngôn ngữ |
| U-AB / en | Q1, Q2, Q3 | 100 | Chỉ Q1, Q2; tổng 70 | FAIL: thiếu Q3 do text; giữ fact và báo trạng thái thiếu dịch/fallback/mã theo chính sách đã duyệt |

Đề chưa chốt thứ tự fallback, nên không tự gán một description tiếng Anh cho 0002. Ghi requested language `en`, trạng thái thiếu text chính và lựa chọn hiển thị đang chờ xác nhận; nếu dùng text ngôn ngữ khác phải lưu resolved language. Điều chắc chắn theo hợp đồng là Q3 không được bị loại vì thiếu dịch. Run en của U-A có tổng 70 không chứng minh run en của U-AB có tổng 70 là đúng. Bằng chứng so sánh phải chứa danh tính, ngôn ngữ, mốc, selection, tập khóa và subtotal thay vì chỉ ảnh total.

- Ca âm tính 1: U-A mở en và tìm mã của B qua đường báo cáo/điều hướng được thử; không được nhận Q3 hoặc tổng 100 của tập bảo vệ ngoài phạm vi đã duyệt.
- Ca âm tính 2: U-A xuất tệp từ cùng report; kiểm trong phạm vi quyền thử rằng tệp không có Q3, giá trị 30 của B hay total 100 ngoài quyền. Thiếu text không được trở thành lý do dùng account rộng hơn để cấp tệp cho U-A.

**Bài 4.** Ba quyết định không thay thế cho nhau:

| Hồ sơ | Tập fact | Tổng | Ngày text | Label cho 0007 | Trạng thái |
|---|---|---:|---|---|---|
| R1 lịch sử | +100,−10 | 90 | 30/11 | Bắc | Giữ bản đã chốt và bằng chứng gốc |
| Góc nhìn tên hiện hành ngày 10/12 | Hai fact cũ | 90 | 10/12 | Miền Bắc | Góc nhìn riêng; không đổi nhãn ngày text của R1 |
| Bản dữ liệu mới sau 11/12 | +100,−10,−5 | 85 | Phải chốt rõ: ví dụ 30/11 cho bản điều chỉnh lịch sử | Bắc với lựa chọn ví dụ này | Bản mới chờ quy trình chấp nhận; không tự ghi đè R1 |

Chủ chỉ tiêu xác nhận xử lý điều chỉnh và công bố; chủ master/text xác nhận thời gian hiệu lực, người chịu trách nhiệm báo cáo xác nhận cách hiển thị. Hai bằng chứng thiết yếu: danh tính/hash hoặc snapshot hợp lệ của R1 cùng tập fact/ngày text; và danh sách chênh lệch nêu fact −5, mốc nhận, quy tắc text của bản mới. Nếu yêu cầu bản mới dùng tên hiện hành thì label đổi theo ngày đã chọn, nhưng phải ghi rõ như một quyết định khác, không gọi nó là tái lập nguyên R1.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra</summary>

1. Mã chỉ có nghĩa trong miền định danh. Hệ nguồn/client/loại đối tượng và khóa tổ chức cần thiết phải được xác minh; nếu bỏ chúng, các đối tượng khác nhau có thể va chạm cùng chuỗi 0001.
2. Không. Label là metadata của trường/đối tượng; description thành viên đến từ dữ liệu master/text và cần cơ chế bản dịch riêng. Một lớp đã dịch không chứng minh lớp kia đủ ngôn ngữ.
3. Không. Hành vi được mô tả thuộc đường runtime cụ thể. SQL trực tiếp chỉ làm theo predicate và semantics của truy vấn được dùng, nên phải chứng minh language/time/key thực tế, không dựa vào giao diện trước đó.
4. Count bằng nhau có thể che một dòng mất và một dòng nhân. Tổng bằng nhau có thể che mất cặp net-zero, gộp hai mã cùng tên hoặc sai phân bổ bù nhau. Cần so khóa, đối tác theo khóa và subtotal trong cùng scope.
5. Tách danh tính/mapping text, ngôn ngữ, ngày hiệu lực text, tập fact và cutoff, quy tắc measure và danh tính/quyền người dùng. Chỉ khi các trục ngoài text giữ nguyên mới có căn cứ kiểm giả thuyết bản dịch làm đổi kết quả; không dùng tên mới để giải thích một điều chỉnh nghiệp vụ mới.

</details>

## 12. Checklist nghiệm thu mã–tên–ngôn ngữ

- [ ] Đã tách giá trị mã, tên master, text thành viên và metadata label; không suy từ tên cột.
- [ ] ObjectKey đủ miền được xác minh từ nguồn đang dùng; giữ nguyên CodeRaw và kiểu chuỗi cần thiết.
- [ ] Đã ghi text provider, phần tử liên kết, language encoding và runtime tiêu thụ đúng edition/release.
- [ ] Mapping requested language tới khóa nguồn có bằng chứng; không tự đoán mã nội bộ SAP.
- [ ] Chính sách fallback nêu thứ tự, điều kiện và trạng thái; tên fallback không bị gắn nhầm là bản dịch chính.
- [ ] Mốc text và quy tắc hiệu lực được chốt; nếu cần lịch sử thì đã thử sát biên thay đổi tên.
- [ ] Count text ở mức ưu tiên được chọn không quá một; khóa xung đột không bị che bằng chọn ngẫu nhiên.
- [ ] Làm giàu text giữ tập khóa fact và các subtotal; mã thiếu text không tự bị loại.
- [ ] Có ca hai mã cùng tên, hai ngôn ngữ của cùng mã, thiếu bản dịch và cặp fact net-zero.
- [ ] Khi đổi vi/en, cùng dữ liệu/selection/quyền/ngày text cho đúng tập khóa và measure; không chỉ so nhãn.
- [ ] Quyền báo cáo, text/value help, drill và export được thử theo thiết kế; không dùng quyền rộng để bù phần thiếu chứng cứ.
- [ ] Hồ sơ có mã/ngôn ngữ/ngày/trạng thái text và người xác nhận; giữ bản cũ khi chỉ thay tên hoặc có điều chỉnh dữ liệu mới.

## 13. Ghi nhớ

**Mã đủ miền là điểm bám để đối chiếu; tên và text là thuộc tính có nguồn gốc.** Một báo cáo đúng cần giải thích được không chỉ chữ đang hiện mà cả mã phía sau, ngôn ngữ được chọn, mốc hiệu lực và lý do fallback. Bảo toàn các yếu tố đó giúp bản dịch thân thiện hơn mà không phá grain, quyền và số liệu.

## Tài liệu tham khảo

Chọn tài liệu đúng product/release và runtime trước khi áp dụng. Các chính sách fallback, khoảng hiệu lực và số liệu ở bài này là contract giả lập để học kiểm chứng, không phải mặc định được khẳng định cho mọi hệ SAP.

1. [SAP RAP — Working with Text Elements](https://help.sap.com/docs/ABAP_PLATFORM_2021/fc4c71aa50014fd1b43721701471913d/338fa3f46f284a9f9408f0481d36f497.html): phân biệt ID với mô tả và các lựa chọn text cùng entity, text association và projection. Nguồn theo ABAP Platform 2021; đối chiếu phiên bản triển khai.
2. [SAP RAP — Getting Text Through Text Associations](https://help.sap.com/docs/abap-cloud/abap-rap/getting-text-through-text-associations?locale=en-US): quan hệ text provider, annotation language/text và hành vi ngôn ngữ của consumer OData trong cách dùng được tài liệu mô tả.
3. [SAP RAP — Getting Language-Dependent Text in Projection Views](https://help.sap.com/docs/ABAP_PLATFORM_NEW/fc4c71aa50014fd1b43721701471913d/ab8283b2064d474fa160871fc23825df.html): tra riêng cách `localized`, text element và điều kiện association ở lớp được project; không trộn với mẫu không có projection.
4. [SAP RAP — Adding Field Labels and Descriptions](https://help.sap.com/docs/abap-cloud/abap-rap/adding-field-labels-and-descriptions): nhãn trường/quick info là metadata có thể dịch, không phải mô tả từng master member.
5. [SAP — Text in CDS, ABAP CDS Analytical Queries](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361382581.html): hướng dẫn text view/dimension, lựa chọn key/text và lưu ý xử lý ngôn ngữ/thời gian trong analytical context; không xem là quy tắc cho mọi SQL join.
6. [SAP — ISOLA Conversion Routine](https://help.sap.com/docs/SAP_NETWEAVER_750/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/4a547e986a8a1cd4e10000000a421937.html) và [Text Environment Language and Text Environment](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/text-environment-language-and-text-environment?locale=en-US&state=PRODUCTION&version=classic_2025): tra biểu diễn ngôn ngữ nội bộ, mapping và language environment; nguồn ISOLA thuộc NetWeaver 7.5 SPS29, không còn cập nhật, nên phải xác minh API/cách truy cập được phép của hệ đích.
7. [SAP Datasphere — Create an Association to Define a Semantic Relationship Between Entities](https://help.sap.com/docs/SAP_DATASPHERE/5a2cf6cf78ee4f03bbd49714d79d8559/66c6998af9974dac8f54a46515777560.html?locale=en-US&state=PRODUCTION&version=cloud): quan hệ dimension/text và lựa chọn fallback text theo cấu hình.
8. [SAP Datasphere — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): text entity, semantic usage và khả năng mô hình hóa thời gian của dimension/text; đối chiếu thiết lập thực tế.
9. [SAP Analytics Cloud, add-in for Microsoft Office — Add dimension attributes and properties](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD_OFFICE/c637c9ff5d61457eb415ce161e38e57b/f302ffa4b8204ff886ce2851c52fda43.html): cách hiển thị ID/description trong add-in và lựa chọn ID cho công thức qua nhiều ngôn ngữ. Không suy tùy chọn add-in thành cam kết cho mọi story.
