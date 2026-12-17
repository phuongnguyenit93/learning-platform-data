# Tách dữ liệu không hợp lệ trước khi tính số đo

> **Trọng tâm bài học:** Dữ liệu không được tính vào số đo vẫn phải được giải trình ở cấp receipt; ngoài phạm vi, chưa đủ chất lượng và số tiền bằng 0 là ba trường hợp khác nhau. **Nguyên tắc cốt lõi:** Phân loại đầy đủ trước khi tổng hợp, giữ nguyên raw cùng mọi lý do, rồi chứng minh tập accepted và cổng công bố bằng khóa, payload và tổng riêng từng currency.

## Mục tiêu học tập

- Thiết kế phân vùng accepted/quarantine/excluded có bảo toàn từng receipt theo cùng manifest.
- Phân biệt giá trị NULL, chuỗi sai định dạng, số tiền 0, cảnh báo và lỗi chặn để không đoán dữ liệu thay nguồn.
- Tính số receipt lỗi, reason incidence, tỷ lệ theo mẫu số và tổng accepted riêng từng currency.
- Kiểm chứng trùng khóa, mất dòng 0, sai phân nhánh NULL và hai chứng từ hợp lệ cùng số tiền bằng oracle độc lập.
- Lập hồ sơ HOLD/PASS có phạm vi, owner và điều kiện đánh giá lại theo cut/rule mới.
- Tách kết quả kiểm chứng trong bộ nhớ khỏi khả năng SQL, quyền consumer và vận hành SAP chưa kiểm.

Một báo cáo có thể hiển thị tổng tiền hợp lý trong khi đã âm thầm bỏ dòng thiếu tiền, gán tiền tệ mặc định cho dòng lỗi hoặc chỉ giữ một trong hai chứng từ trùng khóa. Sau khi dữ liệu đã được cộng gộp, nhiều dấu vết để phát hiện những lỗi đó không còn nữa. Vì vậy, quyết định dòng nào được tham gia tính số đo phải có bằng chứng ở cấp chi tiết, trước phép tổng hợp.

Bài thuộc chương **Biến đổi Datasphere** của **SAP_DATA_ANALYTICS**. Phạm vi là thiết kế lớp biến đổi để kiểm chứng báo cáo và sản phẩm dữ liệu từ chứng từ SAP: nhận dữ liệu, phân loại, giữ ngoại lệ, tính số đo từ tập được chấp nhận rồi đối chiếu với nguồn. Không dạy lại toàn bộ kết nối, cấu hình replication flow, mô hình BW/4HANA hay lập kế hoạch SAP Analytics Cloud. Kết quả ở đây là một hợp đồng chất lượng và mô hình kiểm chứng cho lớp chuẩn bị dữ liệu, không phải một lần triển khai SAP.

**Ranh giới thực hành:** Mọi hệ thống, chứng từ, mã công ty, số tiền, mốc và vai trò dưới đây đều tổng hợp. JavaScript chỉ đọc hằng dữ liệu trong bộ nhớ, không gọi SAP, không gửi request, không dùng thông tin đăng nhập và không ghi cơ sở dữ liệu. SQL là bản thiết kế trên quan hệ giả định, chưa chạy trên SAP HANA hoặc Datasphere. Không tải dữ liệu thật, đổi quyền, tạo bảng hay công bố báo cáo để thực hiện bài này.

## 1. Ba việc khác nhau: chọn phạm vi, kiểm chất lượng và tính số đo

Một dòng không xuất hiện trong số đo có thể vì ba lý do hoàn toàn khác:

1. Dòng không thuộc phạm vi sản phẩm, chẳng hạn chứng từ thuộc công ty khác.
2. Dòng thuộc phạm vi nhưng không đủ chất lượng để tính, chẳng hạn amount bị thiếu.
3. Dòng hợp lệ được giữ ở lớp chi tiết nhưng có đóng góp bằng 0 vào tổng.

Không được gộp cả ba thành “lọc bỏ”. Với dòng thứ nhất, cần giữ lý do loại theo phạm vi. Với dòng thứ hai, cần giữ ngoại lệ và người xử lý. Với dòng thứ ba, cần giữ khóa và sự hiện diện của dòng, dù tổng tiền không thay đổi nếu vô tình làm mất nó.

### 1.1 Hai grain cần ghi ngay từ đầu

- **Grain nhận dữ liệu:** Một receipt là một dòng vật lý trong manifest của snapshot đầu vào. `receipt_id` nhận diện đúng một dòng nhận, không phải khóa chứng từ SAP.
- **Grain nghiệp vụ:** Một dòng chứng từ được nhận diện bởi `source_system + client + ledger + company + fiscal_year + document + item`. Các mã giữ dạng chuỗi, kể cả số 0 đầu.

Nếu hai receipt cùng khóa nghiệp vụ xuất hiện trong **một snapshot current-state**, phải kiểm tra vì sao. Không tự hiểu chúng là hai giao dịch hợp lệ; cũng không tự hiểu chúng là retry có thể xóa đi. Ngược lại, hai chứng từ khác khóa nhưng cùng amount là hai dòng khác nhau và có thể cùng được tính.

Tình huống này không có sequence hoặc version chứng minh bản nào mới hơn. Bởi vậy, cả nhóm trùng khóa bị cách ly cho tới khi chủ nguồn xác nhận, thay vì dùng thứ tự dòng hoặc thời điểm đọc để chọn một bản.

### 1.2 Đại số bảo toàn theo receipt

Gọi `R` là toàn bộ receipt trong manifest đã chốt. Chia thành ba tập **theo receipt**, không dùng DISTINCT theo khóa chứng từ:

- `E`: ngoài phạm vi đã xác định chắc chắn.
- `A`: được chấp nhận cho sản phẩm, có thể kèm cảnh báo không chặn.
- `Q`: chưa được chấp nhận, phải cách ly và xử lý.

Ba điều kiện bắt buộc là:

```text
R = E ∪ A ∪ Q
E ∩ A = E ∩ Q = A ∩ Q = ∅
|R| = |E| + |A| + |Q|

S = R \ E                         # tập được đánh giá trong phạm vi
|S| = |A| + |Q|
```

Đẳng thức về số lượng chưa đủ. Vẫn phải so **tập receipt_id hai chiều** và payload để phát hiện trường hợp mất một receipt rồi lặp receipt khác cho đủ count. Một cột `classification` không NULL, chỉ nhận đúng ba giá trị, giúp tránh một nhánh bị rơi vào trạng thái không tên.

Cần phân biệt cách ly dữ liệu với kiểm soát quyền: `Q` không có nghĩa là ai cũng được đọc. Danh sách ngoại lệ có thể chứa dữ liệu nhạy cảm hơn báo cáo; audience, cột được xem và thời hạn giữ phải theo quyền đã được duyệt.

## 2. Hợp đồng chất lượng cho sản phẩm DQ-05

Các quy tắc sau là **thiết kế riêng của bài học**, không phải cấu trúc một CDS chuẩn, tập mã mặc định hay giới hạn SAP.

| Thuộc tính | Hợp đồng DQ-05 |
|---|---|
| Manifest | `SYN_DQ05_S0`, 20 receipt cố định, không đổi trong một lần đối chiếu |
| Hệ thống/client/ledger | `SYN_S4`, `100`, `0L` |
| Năm/kỳ nguồn | `2026`, `2026-11`; là metadata đã chốt của lô |
| Sản phẩm | Chứng từ `POSTED` của company `1000` trong manifest này |
| Miền company của nguồn | Chỉ `1000` và `2000`; `1O00` có chữ O là lỗi, không tự sửa |
| Trạng thái đã biết | `POSTED` và `PARKED`; NULL, rỗng hoặc mã khác phải cách ly |
| Khóa | Đủ bảy trường ở mục 1.1; `document` sáu chữ số, `item` ba chữ số trong fixture |
| Amount | `amount_minor_raw` là chuỗi số nguyên chuẩn, biểu diễn **minor units đã có dấu**; không đảo dấu thêm |
| Tiền tệ hỗ trợ | `VND` và `USD`; VND có scale 0, USD có scale 2 theo hợp đồng lab |
| Ngày ghi sổ | Ngày Gregorian có thật dạng `YYYY-MM-DD` và nằm trong tháng `2026-11` |
| Center | Có thể NULL; chấp nhận kèm `CENTER_MISSING`, không tự gán một center thật |
| Trùng khóa | Cách ly mọi receipt trong nhóm; phân biệt payload giống và payload xung đột |
| Cổng công bố | Ngưỡng ngoại lệ chặn trong phạm vi bằng 0; tập A chỉ dùng cho kiểm chứng khi Q còn tồn tại |

Ví dụ, `12345` minor USD là 123,45 USD, còn `1200000` minor VND là 1.200.000 VND. Không nhân hoặc chia 100 theo thói quen cho mọi currency. Trong SAP thật, phải xác minh nguồn đang cung cấp đơn vị/scale gì, trường đã có dấu hay chưa và metadata tiền tệ liên quan; không suy từ tên cột hoặc áp quy ước lab cho tất cả extractor.

Ở đây amount phải khớp `0` hoặc số nguyên không có số 0 đầu, có thể bắt đầu bằng dấu trừ; `-0`, `00100`, `1.005`, `12x`, khoảng trắng và dấu phân cách nghìn đều không được tự diễn giải. Lý do chọn chặt là để phép thử không phụ thuộc locale. Nếu tổ chức cho phép chuẩn hóa định dạng, phải có quy tắc được duyệt, lưu raw và kết quả chuẩn hóa riêng; không âm thầm thay đổi hợp đồng khi đã thấy dữ liệu lỗi.

### 2.1 Không đẩy giá trị chưa biết ra ngoài phạm vi

Chỉ ghi `EXCLUDED` khi company và trạng thái đều thuộc miền đã biết, đồng thời company khác `1000` hoặc trạng thái là `PARKED`. Company sai dạng, thiếu status hoặc status lạ không được biến thành “không khớp filter nên bỏ”. Các dòng đó giữ trong phạm vi cần giải trình và vào Q.

Manifest của bài đã cố định hệ thống, client, ledger và kỳ. Nếu môi trường thật chưa bảo đảm điều này, phải có cổng kiểm các chiều đó trước; không dùng hard-code lab để nhận một tập nguồn bất kỳ. Chưa xác minh được manifest hoặc phạm vi thì giữ UNKNOWN/HOLD cho cả sản phẩm.

### 2.2 Reason code là dữ liệu, không chỉ là thông báo lỗi

Một receipt có thể mắc nhiều lỗi. Dùng một danh sách reason code đầy đủ, cộng thêm `primary_reason` theo thứ tự ưu tiên ổn định để phân công. Không dùng một CASE trả một lỗi đầu tiên rồi tuyên bố đó là toàn bộ lỗi của dòng.

| Reason code | Điều kiện lab | Mức xử lý |
|---|---|---|
| `KEY_REQUIRED` | Một thành phần khóa thiếu hoặc doc/item sai dạng | Chặn; không dựng khóa bằng giá trị giả |
| `COMPANY_INVALID` | Company không thuộc miền nguồn | Chặn; chủ nguồn xác minh mã |
| `POSTING_DATE_INVALID` | Ngày không tồn tại hoặc không đúng tháng đã chốt | Chặn; không ép ngày sai sang cuối tháng |
| `STATUS_REQUIRED` | Status NULL hoặc chuỗi rỗng | Chặn; không coi là POSTED |
| `STATUS_INVALID` | Có status nhưng không thuộc miền được duyệt | Chặn; xác minh semantics |
| `CURRENCY_REQUIRED` | Currency NULL hoặc chuỗi rỗng | Chặn; không gán VND mặc định |
| `CURRENCY_UNSUPPORTED` | Có mã nhưng ngoài tập hỗ trợ của sản phẩm | Chặn; không kết luận đồng tiền đó vô nghĩa toàn hệ thống |
| `AMOUNT_MISSING` | Amount NULL hoặc chuỗi rỗng | Chặn; khác số tiền 0 hợp lệ |
| `AMOUNT_FORMAT` | Không khớp chuỗi số nguyên minor chuẩn | Chặn; không dùng parseFloat lấy phần đầu |
| `KEY_DUPLICATE` | Nhiều receipt cùng khóa, payload nghiệp vụ giống nhau | Chặn trong snapshot này; cần bằng chứng replay/nguồn |
| `KEY_CONFLICT` | Nhiều receipt cùng khóa, payload nghiệp vụ khác nhau | Chặn cả nhóm; không chọn bản cuối |
| `CENTER_MISSING` | Center NULL hoặc rỗng, các cổng chặn đều đạt | Cảnh báo; vẫn ở A |

Thứ tự ưu tiên lỗi chặn trong oracle là thứ tự bảng, trừ `CENTER_MISSING` luôn là warning. Thứ tự không nói lỗi cuối ít quan trọng hơn. Để xử lý R20, owner có thể cần sửa cả status, currency và amount rồi mới đánh giá lại.

## 3. Fixture 20 receipt: hãy tự phân loại trước

Tất cả dòng có phần khóa chung `SYN_S4 / 100 / 0L / 2026`, kỳ `2026-11`, item mặc định `001`, ngày mặc định `2026-11-18`, company mặc định `1000`, status mặc định `POSTED` và center mặc định `C10`. Dấu `NULL` bên dưới là giá trị NULL thật, không phải chuỗi chữ. `amount_minor_raw` luôn là chuỗi nếu không NULL.

| Receipt | Document | Company | Item | Currency | Amount raw | Khác mặc định |
|---|---|---|---|---|---|---|
| R01 | 900001 | 1000 | 001 | VND | 1200000 | Không |
| R02 | 900002 | 1000 | 001 | VND | -200000 | Không |
| R03 | 900003 | 1000 | 001 | VND | 0 | Không |
| R04 | 900004 | 1000 | 001 | USD | 12345 | Không |
| R05 | 900005 | 1000 | 001 | USD | -345 | Không |
| R06 | 900006 | 1000 | 001 | VND | 250000 | center=NULL |
| R07 | 900007 | 1000 | 001 | VND | NULL | Không |
| R08 | 900008 | 1000 | 001 | USD | 12x | Không |
| R09 | 900009 | 1000 | 001 | NULL | 300000 | Không |
| R10 | 900010 | 1000 | NULL | VND | 100000 | Không |
| R11 | 900011 | 1O00 | 001 | VND | 200000 | Chữ O trong company |
| R12 | 900012 | 1000 | 001 | VND | 400000 | date=2026-11-31 |
| R13 | 900013 | 1000 | 001 | VND | 500000 | status=PARKED |
| R14 | 900014 | 2000 | 001 | VND | 600000 | Không |
| R15 | 900015 | 1000 | 001 | VND | 700000 | Cùng khóa với R16 |
| R16 | 900015 | 1000 | 001 | VND | 710000 | Cùng khóa với R15 |
| R17 | 900017 | 1000 | 001 | EUR | 10000 | Chưa được sản phẩm hỗ trợ |
| R18 | 900018 | 1000 | 001 | USD | 1.005 | Dấu chấm không thuộc định dạng minor |
| R19 | 900019 | 1000 | 001 | VND | -100000 | Không |
| R20 | 900020 | 1000 | 001 | NULL | NULL | status=NULL |

Không sửa R16 thành document `900016` chỉ để làm khóa duy nhất. Không đọc `1O00` thành `1000`. Cũng không diễn giải `1.005` thành một giá trị USD theo locale tùy chọn hoặc thành số nguyên minor đã làm tròn. Bài kiểm tra chính khả năng giữ điều chưa biết thay vì đoán cho đủ số.

### 3.1 Kết quả chuẩn để đối chiếu

| Tập | Receipt kỳ vọng | Count |
|---|---|---|
| A | R01, R02, R03, R04, R05, R06, R19 | 7 |
| Q | R07, R08, R09, R10, R11, R12, R15, R16, R17, R18, R20 | 11 |
| E | R13, R14 | 2 |
| R | Đủ R01 đến R20, không thiếu/thừa/lặp receipt_id | 20 |

R06 thuộc A và có một warning; không thuộc Q. R03 là dòng 0 hợp lệ và vẫn chiếm một receipt/khóa nghiệp vụ. R15/R16 đều thuộc Q vì không có bằng chứng để chọn amount đúng. Ngoài phạm vi không đồng nghĩa “đã kiểm chất lượng đạt”: R13/R14 chỉ được ghi nhận lý do không đánh giá cho sản phẩm này.

| Receipt Q | Danh sách lỗi chặn |
|---|---|
| R07 | AMOUNT_MISSING |
| R08 | AMOUNT_FORMAT |
| R09 | CURRENCY_REQUIRED |
| R10 | KEY_REQUIRED |
| R11 | COMPANY_INVALID |
| R12 | POSTING_DATE_INVALID |
| R15 | KEY_CONFLICT |
| R16 | KEY_CONFLICT |
| R17 | CURRENCY_UNSUPPORTED |
| R18 | AMOUNT_FORMAT |
| R20 | STATUS_REQUIRED, CURRENCY_REQUIRED, AMOUNT_MISSING |

Tổng incidence lỗi là **13**, nhưng chỉ có **11 receipt Q**. Tỷ lệ chấp nhận trên tập được đánh giá là `7/18 ≈ 38,89%`; tỷ lệ trên toàn manifest là `7/20 = 35%`. Báo cáo phải ghi mẫu số. Không lấy tổng reason incidence làm mẫu số hoặc cộng count của từng lỗi rồi gọi là số dòng bị loại.

### 3.2 Tính số đo chỉ từ A

| Currency | Count receipt A | Phép tính minor units | Tổng minor | Hiển thị theo hợp đồng |
|---|---|---|---|---|
| VND | 5 | 1200000 − 200000 + 0 + 250000 − 100000 | 1150000 | 1.150.000 VND |
| USD | 2 | 12345 − 345 | 12000 | 120,00 USD |

Không có một grand total `1162000 tiền`. Không cộng hai dòng currency trong cùng cột thành một con số không có đơn vị; muốn quy đổi phải có hợp đồng tỷ giá, ngày tham chiếu, kiểu tỷ giá và phép làm tròn riêng. Bài này không thực hiện quy đổi.

Tổng A là tổng của **tập được chấp nhận**, không phải tổng đầy đủ mọi chứng từ nguồn trong phạm vi. Do Q còn 11 receipt chặn, cổng công bố vẫn HOLD. Không được đưa một tiêu đề “Doanh thu đã chứng nhận” lên hai số trên rồi giấu số receipt bị cách ly.

### 3.3 Vì sao không thể lập một tổng tiền “raw = accepted + rejected” tùy tiện?

Trong Q có amount không đọc được và có currency chưa biết. Vì vậy, không có một tổng tiền raw đầy đủ, có ý nghĩa, để chia thành A và Q. Có thể lập **bridge có điều kiện** chỉ trên những receipt có amount parse được và currency được hỗ trợ, rồi ghi rõ giới hạn:

| Nhóm bridge hạn chế | A | Q | E | Tổng trên tập đủ điều kiện số học |
|---|---|---|---|---|
| VND minor | 1150000 | 2110000 | 1100000 | 4360000 |
| USD minor | 12000 | 0 | 0 | 12000 |

Q/VND gồm R10=100000, R11=200000, R12=400000, R15=700000, R16=710000. Năm khoản này **không** được trở thành số đo nghiệp vụ chỉ vì có thể cộng được. R09 có 300000 nhưng currency chưa biết nên không được xếp vào VND. R17 có 10000 EUR nhưng nằm ngoài tập currency được hỗ trợ, phải báo riêng nguyên trạng, không quy đổi hoặc trộn vào bridge trên.

Bốn receipt có amount không parse được là R07, R08, R18, R20. Hai receipt thiếu currency là R09 và R20. Một receipt có currency chưa hỗ trợ là R17. Các count này chồng lấp; không cộng chúng để suy ra count Q. Bridge số học hạn chế cũng không chứng minh tất cả receipt đã được nhận đủ: vẫn cần đối chiếu manifest, khóa và payload.

## 4. Thiết kế các lớp biến đổi trong Datasphere

SAP cung cấp graphical view với các phép tính cột, filter và aggregation; SQL view là một cách khác để diễn đạt truy vấn. Trong bài, thiết kế logical gồm raw đã giới hạn quyền, phân loại chi tiết, accepted detail, quarantine detail và measure. Những tên lớp này là quy ước DQ-05, không phải các object SAP tự sinh. [SAP: Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md), [Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md).

### 4.1 V_RAW_DQ05: giữ raw và định danh receipt

Đầu vào cần có manifest/cut, vị trí receipt có thể truy vết và dữ liệu thô. Không dùng một UUID phát sinh mỗi lần query làm receipt_id vì lần đọc lại sẽ không đối chiếu được. Không dùng mỗi khóa nghiệp vụ làm primary key để nạp raw nếu điều đó khiến một bản xung đột bị ghi đè trước khi kiểm tra.

Bản raw bất biến là giả định của fixture. Một view đọc nguồn đang thay đổi không tự bảo đảm snapshot bất biến. Nếu hai nhánh A và Q được truy vấn tại hai thời điểm nguồn khác nhau, đẳng thức phân vùng có thể mất ý nghĩa dù từng filter đúng. Phải chốt cùng snapshot hoặc cơ chế đọc nhất quán có bằng chứng phù hợp môi trường.

### 4.2 V_CLASSIFIED_DQ05: phân loại trước khi tổng hợp

Thiết kế một dòng phân loại cho mỗi receipt, có tối thiểu:

| Cột | Ý nghĩa |
|---|---|
| `receipt_id`, `manifest_id` | Định danh nhận và phạm vi đối chiếu |
| Khóa nguồn/raw | Giữ nguyên chuỗi, không mất số 0 đầu |
| `scope_class` | IN_SCOPE, OUT_OF_SCOPE hoặc UNRESOLVED theo hợp đồng |
| `classification` | ACCEPTED, QUARANTINE hoặc EXCLUDED, không NULL |
| `primary_reason` | Lý do chính ổn định cho routing, không thay danh sách đầy đủ |
| Reason flags hoặc bảng reason chi tiết | Ghi mọi lỗi chặn của receipt |
| `amount_parse_ok`, `amount_minor` | Tách trạng thái parse và giá trị; lỗi parse không thành số 0 |
| `currency_supported` | Tách có mã, mã được sản phẩm hỗ trợ và thiếu mã |
| `warning_codes` | Cảnh báo không chặn như center thiếu |
| `rule_version`, `reference_version` | Chứng minh đã kiểm theo bộ quy tắc/danh mục nào |

Nếu mở reason thành nhiều dòng trong bảng `Q_REASON`, grain của bảng đó là **receipt × reason**. Không join trực tiếp bảng nhiều reason với A rồi SUM amount. R20 có ba reason sẽ nhân một receipt thành ba dòng; lỗi nhiều-nhiều có thể xuất hiện ngay trong chính báo cáo chất lượng.

### 4.3 Tách nhánh A và Q rồi mới làm measure

Một filter node dùng biểu thức SQL; calculated column có kiểu dữ liệu và biểu thức riêng. Có thể thiết kế lớp phân loại dùng chung, rồi tạo các view tiêu thụ riêng với điều kiện `classification = 'ACCEPTED'` hoặc `classification = 'QUARANTINE'`. Không giả định một graphical view tự tạo hai bảng đầu ra được lưu bền. [SAP: Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md), [Create a Calculated Column in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-calculated-column-in-a-graphical-view-3897f48.md).

Ở lớp measure, group theo `company, period, currency` và các chiều nghiệp vụ được yêu cầu. Loại bỏ các cột không thuộc grain tổng trước khi tổng hợp, nhưng vẫn giữ accepted detail ở lớp trước để điều tra. Tài liệu aggregation mô tả nhóm theo các cột không được chọn phép tổng hợp; `HAVING` dùng cho điều kiện trên kết quả đã nhóm, không thay cổng chất lượng của từng receipt. [SAP: Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md).

Đặc biệt, không mặc nhiên coi thao tác COUNT trên một cột ở graphical aggregation là `COUNT(*)` đếm receipt. Tài liệu node mô tả COUNT theo giá trị phân biệt. Khi cần chứng minh số dòng nhận, dùng phép đếm rõ nghĩa, chẳng hạn SQL `COUNT(*)` ở đúng grain hoặc SUM cờ số nguyên `receipt_weight=1` sau khi đã chứng minh mỗi receipt chỉ còn một dòng.

Sơ đồ dưới mô tả luồng quyết định của DQ-05, không phải các object đã được tạo. Ba nhánh đều quay lại cổng bảo toàn receipt; chỉ A đi vào số đo, còn Q có lỗi chặn vẫn giữ cổng công bố.

```mermaid
flowchart TD
    R["Chốt raw và manifest cùng cut"] --> S{"Xác định chắc chắn ngoài phạm vi?"}
    S -- Có --> E["E: giữ receipt và lý do ngoài sản phẩm"]
    S -- Không --> V["Kiểm khóa ngày status currency và amount"]
    V --> D["Kiểm toàn nhóm trùng khóa trong snapshot"]
    D --> C{"Có lỗi chặn?"}
    C -- Có --> Q["Q: giữ mọi reason và owner xử lý"]
    C -- Không --> A["A: giữ detail và warning không chặn"]
    E --> P["So receipt hai chiều và tính rời nhau"]
    Q --> P
    A --> P
    A --> M["Tổng hợp riêng company kỳ và currency"]
    P --> G{"Đủ bằng chứng và Q chặn bằng 0?"}
    M --> G
    G -- Chưa --> H["HOLD: không gọi tổng A là tổng đầy đủ"]
    G -- Có --> F["PASS riêng fixture và phạm vi đã chứng minh"]
```

### 4.4 SQL minh họa trên lớp đã phân loại, không cast raw nguy hiểm

Hai truy vấn sau giả định `V_CLASSIFIED_DQ05` đã được xây dựng và kiểm đúng hợp đồng. Tên cột là thiết kế của bài. Không có lệnh CREATE, sửa bảng hay gọi nguồn thật.

```sql
-- Blueprint: chỉ tổng hợp accepted detail ở cùng manifest/rule version.
SELECT
    C."manifest_id",
    C."rule_version",
    C."company",
    C."period",
    C."currency",
    COUNT(*) AS "accepted_receipt_count",
    SUM(C."amount_minor") AS "accepted_net_minor"
FROM "V_CLASSIFIED_DQ05" AS C
WHERE C."classification" = 'ACCEPTED'
GROUP BY
    C."manifest_id", C."rule_version", C."company", C."period", C."currency";
```

```sql
-- Blueprint: profile đủ ba nhánh, không đếm amount thay receipt.
SELECT
    C."manifest_id",
    C."classification",
    COUNT(*) AS "receipt_count"
FROM "V_CLASSIFIED_DQ05" AS C
GROUP BY C."manifest_id", C."classification";
```

Đây không phải lời khuyên đặt `CAST(amount_raw AS DECIMAL)` trong SELECT rồi thêm filter ở WHERE để mong filter chạy trước phép cast. Không dựa vào thứ tự viết SQL để bảo đảm tránh exception chuyển kiểu. Cần một bước parse an toàn, có kết quả/error flag rõ, được kiểm theo chức năng thực sự được hỗ trợ trong môi trường. Oracle mục sau dùng parser JavaScript thuần bộ nhớ; nó không chứng nhận khả năng parse đó của SQL SAP.

Tài liệu SQL Datasphere nêu rõ chỉ hỗ trợ một tập con cú pháp/hàm HANA Cloud; có `CASE` và các predicate NULL, cùng các hàm chuyển kiểu và xử lý NULL được liệt kê riêng. Việc có COALESCE/IFNULL không biến giá trị thiếu thành 0 đúng nghiệp vụ. Không gán mặc định tiền tệ, amount hoặc status chỉ để phép SUM chạy được. [SAP: SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md), [SQL Functions Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-functions-reference-6d624a1.md).

Nếu dùng một biểu thức kiểm tra tốt cho nhánh A, không định nghĩa Q chỉ là `NOT(good_predicate)` khi predicate có thể UNKNOWN do NULL. Hãy tạo classification đầy đủ, có ELSE rõ hoặc reason flags không NULL, rồi phân nhánh bằng classification. Bộ kiểm tra phải có riêng ca NULL, chuỗi rỗng và mã lạ.

## 5. Oracle tự chứa trong bộ nhớ

Mã sau là đặc tả chạy được cho **fixture**, không phải adapter, parser SAP hoặc chương trình làm sạch production. Parser trả về `null` khi không đọc được amount, không bao giờ trả 0 thay lỗi. Dùng BigInt để phép cộng số nguyên không bị làm tròn kiểu floating point. Kết quả BigInt chỉ in thành chuỗi.

Oracle không đọc file, không dùng network, không kết nối SAP và không thay đổi dữ liệu ngoài bộ nhớ. Danh sách expected được nhập độc lập để tránh chỉ kiểm hàm bằng chính kết quả hàm đó.

```javascript
"use strict";
const assert = (ok, name) => { if (!ok) throw new Error(name); };
const clone = x => JSON.parse(JSON.stringify(x));
const row = (id, document, currency, amount, extra = {}) => ({
  receipt_id: id, manifest_id: "SYN_DQ05_S0",
  source_system: "SYN_S4", client: "100", ledger: "0L",
  company: "1000", fiscal_year: "2026", period: "2026-11",
  document, item: "001", currency, amount_minor_raw: amount,
  posting_date: "2026-11-18", status: "POSTED", center: "C10", ...extra
});
const raw = [
  row("R01", "900001", "VND", "1200000"),
  row("R02", "900002", "VND", "-200000"),
  row("R03", "900003", "VND", "0"),
  row("R04", "900004", "USD", "12345"),
  row("R05", "900005", "USD", "-345"),
  row("R06", "900006", "VND", "250000", {center: null}),
  row("R07", "900007", "VND", null),
  row("R08", "900008", "USD", "12x"),
  row("R09", "900009", null, "300000"),
  row("R10", "900010", "VND", "100000", {item: null}),
  row("R11", "900011", "VND", "200000", {company: "1O00"}),
  row("R12", "900012", "VND", "400000", {posting_date: "2026-11-31"}),
  row("R13", "900013", "VND", "500000", {status: "PARKED"}),
  row("R14", "900014", "VND", "600000", {company: "2000"}),
  row("R15", "900015", "VND", "700000"),
  row("R16", "900015", "VND", "710000"),
  row("R17", "900017", "EUR", "10000"),
  row("R18", "900018", "USD", "1.005"),
  row("R19", "900019", "VND", "-100000"),
  row("R20", "900020", null, null, {status: null})
];
const priority = ["KEY_REQUIRED", "COMPANY_INVALID", "POSTING_DATE_INVALID",
  "STATUS_REQUIRED", "STATUS_INVALID", "CURRENCY_REQUIRED",
  "CURRENCY_UNSUPPORTED", "AMOUNT_MISSING", "AMOUNT_FORMAT",
  "KEY_DUPLICATE", "KEY_CONFLICT"];
const keyFields = ["source_system", "client", "ledger", "company",
  "fiscal_year", "document", "item"];
const missing = x => x === null || x === undefined || x === "";
const knownCompany = x => x === "1000" || x === "2000";
const knownStatus = x => x === "POSTED" || x === "PARKED";
const supported = x => x === "VND" || x === "USD";
function parseMinor(x) {
  if (typeof x !== "string" || !/^(0|-?[1-9][0-9]*)$/.test(x)) return null;
  return BigInt(x);
}
function validDate(x) {
  if (typeof x !== "string" || !/^2026-11-[0-9]{2}$/.test(x)) return false;
  const d = Number(x.slice(8));
  return d >= 1 && d <= 30;
}
function hasKey(x) {
  return keyFields.every(k => typeof x[k] === "string" && x[k] !== "") &&
    /^[0-9]{6}$/.test(x.document) && /^[0-9]{3}$/.test(x.item);
}
const businessKey = x => JSON.stringify(keyFields.map(k => x[k]));
const payload = x => JSON.stringify([x.currency, x.amount_minor_raw,
  x.posting_date, x.status, x.center, x.period]);
function classify(input, expectedManifest = "SYN_DQ05_S0") {
  const seen = new Set();
  for (const x of input) {
    assert(typeof x.receipt_id === "string" && x.receipt_id !== "", "RECEIPT_ID");
    assert(!seen.has(x.receipt_id), "DUPLICATE_RECEIPT_ID");
    seen.add(x.receipt_id);
    assert(x.manifest_id === expectedManifest && x.source_system === "SYN_S4" &&
      x.client === "100" && x.ledger === "0L" && x.fiscal_year === "2026" &&
      x.period === "2026-11", "INPUT_SCOPE_UNVERIFIED");
  }
  const records = input.map(x => {
    const excluded = knownCompany(x.company) && knownStatus(x.status) &&
      (x.company !== "1000" || x.status !== "POSTED");
    const scope_reasons = excluded ? [
      ...(x.company !== "1000" ? ["COMPANY_OUT_OF_PRODUCT"] : []),
      ...(x.status !== "POSTED" ? ["NOT_POSTED"] : [])
    ] : [];
    const reasons = [];
    const amount_minor = parseMinor(x.amount_minor_raw);
    if (!excluded) {
      if (!hasKey(x)) reasons.push("KEY_REQUIRED");
      if (!knownCompany(x.company)) reasons.push("COMPANY_INVALID");
      if (!validDate(x.posting_date)) reasons.push("POSTING_DATE_INVALID");
      if (missing(x.status)) reasons.push("STATUS_REQUIRED");
      else if (!knownStatus(x.status)) reasons.push("STATUS_INVALID");
      if (missing(x.currency)) reasons.push("CURRENCY_REQUIRED");
      else if (!supported(x.currency)) reasons.push("CURRENCY_UNSUPPORTED");
      if (missing(x.amount_minor_raw)) reasons.push("AMOUNT_MISSING");
      else if (amount_minor === null) reasons.push("AMOUNT_FORMAT");
    }
    return {raw: x, excluded, scope_reasons, reasons, amount_minor, warnings: []};
  });
  const groups = new Map();
  for (const r of records.filter(r => !r.excluded && hasKey(r.raw))) {
    const k = businessKey(r.raw);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
  }
  for (const group of groups.values()) {
    if (group.length <= 1) continue;
    const conflict = new Set(group.map(r => payload(r.raw))).size > 1;
    for (const r of group) r.reasons.push(conflict ? "KEY_CONFLICT" : "KEY_DUPLICATE");
  }
  for (const r of records) {
    r.reasons.sort((a, b) => priority.indexOf(a) - priority.indexOf(b));
    r.classification = r.excluded ? "EXCLUDED" :
      r.reasons.length ? "QUARANTINE" : "ACCEPTED";
    r.primary_reason = r.excluded ? r.scope_reasons[0] : r.reasons[0] || null;
    if (r.classification === "ACCEPTED" && missing(r.raw.center))
      r.warnings.push("CENTER_MISSING");
  }
  return records;
}
const ids = rs => rs.map(r => r.raw.receipt_id).sort();
const is = (actual, expected, label) =>
  assert(JSON.stringify(actual) === JSON.stringify(expected), label);
const part = (rs, name) => rs.filter(r => r.classification === name);
function totals(rs) {
  const out = {VND: 0n, USD: 0n};
  for (const r of rs) {
    assert(supported(r.raw.currency) && r.amount_minor !== null, "UNSAFE_SUM");
    out[r.raw.currency] += r.amount_minor;
  }
  return Object.fromEntries(Object.entries(out).map(([c, n]) => [c, n.toString()]));
}
function partitionProof(input, rs) {
  assert(input.length === rs.length, "PARTITION_SIZE");
  is(ids(rs), input.map(x => x.receipt_id).sort(), "PARTITION_IDS");
  assert(new Set(ids(rs)).size === input.length, "PARTITION_UNIQUE");
  for (const r of rs) assert(["ACCEPTED", "QUARANTINE", "EXCLUDED"]
    .includes(r.classification), "UNASSIGNED_CLASS");
}
const c = classify(raw);
partitionProof(raw, c);
const A = part(c, "ACCEPTED"), Q = part(c, "QUARANTINE"), E = part(c, "EXCLUDED");
is(ids(A), ["R01", "R02", "R03", "R04", "R05", "R06", "R19"], "EXPECTED_A");
is(ids(Q), ["R07", "R08", "R09", "R10", "R11", "R12", "R15", "R16", "R17", "R18", "R20"], "EXPECTED_Q");
is(ids(E), ["R13", "R14"], "EXPECTED_E");
is(E.find(r => r.raw.receipt_id === "R13").scope_reasons, ["NOT_POSTED"], "E13_REASON");
is(E.find(r => r.raw.receipt_id === "R14").scope_reasons, ["COMPANY_OUT_OF_PRODUCT"], "E14_REASON");
is(totals(A), {VND: "1150000", USD: "12000"}, "ACCEPTED_TOTALS");
assert(A.length + Q.length + E.length === 20, "CONSERVATION");
assert(new Set(A.map(r => businessKey(r.raw))).size === 7, "A_UNIQUE_KEYS");
is(A.find(r => r.raw.receipt_id === "R06").warnings, ["CENTER_MISSING"], "WARNING");
is(Q.find(r => r.raw.receipt_id === "R20").reasons,
  ["STATUS_REQUIRED", "CURRENCY_REQUIRED", "AMOUNT_MISSING"], "ALL_REASONS");
const expectedReasons = {
  R07: ["AMOUNT_MISSING"], R08: ["AMOUNT_FORMAT"],
  R09: ["CURRENCY_REQUIRED"], R10: ["KEY_REQUIRED"],
  R11: ["COMPANY_INVALID"], R12: ["POSTING_DATE_INVALID"],
  R15: ["KEY_CONFLICT"], R16: ["KEY_CONFLICT"],
  R17: ["CURRENCY_UNSUPPORTED"], R18: ["AMOUNT_FORMAT"],
  R20: ["STATUS_REQUIRED", "CURRENCY_REQUIRED", "AMOUNT_MISSING"]
};
for (const r of Q) is(r.reasons, expectedReasons[r.raw.receipt_id], "REASONS_" + r.raw.receipt_id);
const reasonCounts = {};
for (const r of Q) for (const code of r.reasons)
  reasonCounts[code] = (reasonCounts[code] || 0) + 1;
assert(Object.values(reasonCounts).reduce((a, b) => a + b, 0) === 13, "REASON_INCIDENCE");
const arithmeticEligible = c.filter(r => supported(r.raw.currency) && r.amount_minor !== null);
is(totals(arithmeticEligible), {VND: "4360000", USD: "12000"}, "LIMITED_RAW_BRIDGE");
is(totals(arithmeticEligible.filter(r => r.classification === "QUARANTINE")),
  {VND: "2110000", USD: "0"}, "LIMITED_Q_BRIDGE");
is(totals(arithmeticEligible.filter(r => r.classification === "EXCLUDED")),
  {VND: "1100000", USD: "0"}, "LIMITED_E_BRIDGE");
const throws = (fn, label) => {
  let failed = false;
  try { fn(); } catch (_) { failed = true; }
  assert(failed, label);
};
// N1: mất dòng 0 không đổi tổng, nhưng hỏng bằng chứng receipt.
const lostZero = A.filter(r => r.raw.receipt_id !== "R03");
is(totals(lostZero), totals(A), "ZERO_TOTALS_SAME");
throws(() => is(ids(lostZero), ids(A), "MISSING_ZERO"), "N1_DETECTED");
// N2: receipt lặp phải bị chặn, không được dùng DISTINCT chữa count.
throws(() => classify([...raw, clone(raw[0])]), "N2_DUPLICATE_RECEIPT");
// N3: cùng khóa/payload nhưng receipt khác: cách ly cả hai trong snapshot.
const duplicate = classify([...raw, {...clone(raw[0]), receipt_id: "R21"}]);
assert(part(duplicate, "ACCEPTED").length === 6, "N3_A6");
assert(part(duplicate, "QUARANTINE").length === 13, "N3_Q13");
assert(duplicate.filter(r => ["R01", "R21"].includes(r.raw.receipt_id))
  .every(r => r.reasons.includes("KEY_DUPLICATE")), "N3_BOTH_HELD");
// N4: amount thiếu không thể biến thành số 0.
assert(parseMinor(null) === null && parseMinor("0") === 0n, "N4_NULL_NOT_ZERO");
assert(parseMinor("12x") === null && parseMinor("1.005") === null &&
  parseMinor("00100") === null && parseMinor("-0") === null, "N4_STRICT_PARSE");
// N5: hai chứng từ khác khóa, cùng amount là hai dòng hợp lệ.
const twoDocuments = classify([raw[0], row("R22", "900022", "VND", "1200000")]);
assert(part(twoDocuments, "ACCEPTED").length === 2, "N5_TWO_DOCUMENTS");
is(totals(part(twoDocuments, "ACCEPTED")), {VND: "2400000", USD: "0"}, "N5_TOTAL");
// N6: thêm reason không làm nhân đôi số receipt Q.
const manyReasons = clone(raw);
manyReasons.find(r => r.receipt_id === "R20").posting_date = "2026-11-31";
const many = classify(manyReasons);
assert(part(many, "QUARANTINE").length === 11, "N6_Q_STILL11");
assert(many.find(r => r.raw.receipt_id === "R20").reasons.length === 4, "N6_FOUR_REASONS");
// N7: thiếu metadata phạm vi làm toàn phép kiểm không đủ điều kiện.
const wrongCut = clone(raw); wrongCut[0].period = "2026-12";
throws(() => classify(wrongCut), "N7_SCOPE_HOLD");
// N8: chuỗi rỗng và mã chưa biết không được lặng lẽ ra nhánh E.
for (const [change, reason] of [
  [{status: ""}, "STATUS_REQUIRED"],
  [{status: "MYSTERY"}, "STATUS_INVALID"],
  [{currency: ""}, "CURRENCY_REQUIRED"],
  [{amount_minor_raw: ""}, "AMOUNT_MISSING"],
  [{company: "2999"}, "COMPANY_INVALID"]
]) {
  const checked = classify([{...clone(raw[0]), ...change}])[0];
  assert(checked.classification === "QUARANTINE" && checked.reasons.includes(reason),
    "N8_" + reason);
}
// Ca sửa được phê duyệt: snapshot mới logic, không sửa lịch sử kết luận S0.
const corrected = clone(raw);
corrected.forEach(x => { x.manifest_id = "SYN_DQ05_S1"; });
corrected.find(x => x.receipt_id === "R07").amount_minor_raw = "80000";
corrected.find(x => x.receipt_id === "R08").amount_minor_raw = "1200";
corrected.find(x => x.receipt_id === "R09").currency = "VND";
corrected.find(x => x.receipt_id === "R10").item = "001";
corrected.find(x => x.receipt_id === "R11").company = "1000";
corrected.find(x => x.receipt_id === "R12").posting_date = "2026-11-30";
corrected.find(x => x.receipt_id === "R16").document = "900016";
corrected.find(x => x.receipt_id === "R17").currency = "USD";
corrected.find(x => x.receipt_id === "R18").amount_minor_raw = "105";
Object.assign(corrected.find(x => x.receipt_id === "R20"),
  {status: "POSTED", currency: "VND", amount_minor_raw: "50000"});
// S1 có mã manifest mới, không đổi nội dung hoặc kết luận S0.
const s1 = classify(corrected, "SYN_DQ05_S1");
partitionProof(corrected, s1);
assert(part(s1, "ACCEPTED").length === 18 && part(s1, "QUARANTINE").length === 0,
  "S1_PARTITION");
is(totals(part(s1, "ACCEPTED")), {VND: "3690000", USD: "23305"}, "S1_TOTALS");
console.log("S0", JSON.stringify({A: A.length, Q: Q.length, E: E.length,
  acceptedMinor: totals(A), reasonIncidence: 13, publication: "HOLD"}));
console.log("S1", JSON.stringify({A: 18, Q: 0, E: 2,
  acceptedMinor: totals(part(s1, "ACCEPTED")), publication: "FIXTURE_ONLY_PASS"}));
console.log("ALL_SYNTHETIC_DQ_ASSERTIONS_PASSED");
```

### 5.1 Đọc đúng kết quả của oracle

Kết quả kỳ vọng gồm A=7, Q=11, E=2 và tổng 1150000 VND/12000 minor USD cho S0; reason incidence=13; cổng công bố HOLD. Ca S1 được tính từ **các sửa lỗi giả định đã được chủ nguồn phê duyệt**, không phải một thuật toán tự đoán cách chữa dữ liệu. S1 có 18 accepted, 0 quarantine, 2 excluded, tổng 3690000 VND và 23305 minor USD.

Ca sửa R17 thành USD là dữ kiện mới do đề bài cho, không phải quy tắc đổi EUR sang USD. Amount 10000 giữ nguyên vì chủ nguồn xác nhận **mã currency ban đầu bị ghi sai**, không phải phép quy đổi. R16 được xác nhận là một chứng từ khác có document 900016; không có xác nhận thì phải tiếp tục giữ KEY_CONFLICT, không đổi khóa để thoát kiểm soát.

Mảng S1 được tạo riêng với manifest `SYN_DQ05_S1`, liên kết tới S0; dữ liệu và kết luận S0 không thay đổi. Hàm phân loại nhận mã manifest kỳ vọng để chặn trộn hai lô. Trong triển khai thật còn cần version sửa, hồ sơ xác nhận và cách lưu lịch sử phù hợp; mã manifest mới tự nó không chứng minh nội dung đã được phê duyệt.

### 5.2 Điều oracle không chứng minh

- Không chứng minh extractor đã nhận đủ dữ liệu từ SAP, vì đầu vào do fixture cung cấp.
- Không chứng minh cú pháp SQL đã validate, kiểu dữ liệu tenant đúng hoặc quyền consumer đã đạt.
- Không chứng minh tỷ lệ lỗi sản xuất, độ trễ, hiệu năng hoặc khả năng xử lý dữ liệu lớn.
- Không xác nhận R16/R17 thật sự nên được sửa theo ca S1; đó là dữ kiện giả định cần bằng chứng chủ nguồn trong thực tế.
- Không chứng minh bảng quarantine được lưu bền hay quy trình sửa lỗi đã được duyệt.

Hàm ngày chỉ kiểm hợp đồng **tháng 11/2026** với 30 ngày, không phải thư viện lịch tổng quát. Parser amount không áp giới hạn DECIMAL tenant; khi triển khai phải thêm kiểm precision/scale/range trước lưu hoặc tính. BigInt trong lab không có nghĩa cột cơ sở dữ liệu chấp nhận số nguyên dài tùy ý.

## 6. Sản phẩm mẫu: hồ sơ DQ-05 từ receipt đến quyết định

Một nhóm phân tích muốn công bố số đo tháng 11 cho company 1000. Với S0, lựa chọn đúng không phải xóa Q rồi chỉ gửi bảng A. Bộ bàn giao tối thiểu gồm:

1. Manifest 20 receipt và hợp đồng DQ-05 phiên bản đã chốt.
2. Bảng phân loại một dòng/receipt, bảng reason và danh sách warning riêng.
3. Accepted detail đủ bảy khóa, amount nguyên trạng đã parse và currency.
4. Bảng số đo theo currency cùng bridge hạn chế, không gọi bridge là tổng nguồn đầy đủ.
5. Biên bản HOLD, chủ xử lý từng nhóm lỗi và điều kiện chạy lại phép đối chiếu.

| Quyết định thiết kế | Lý do | Lỗi được ngăn |
|---|---|---|
| Giữ receipt_id khác khóa nghiệp vụ | Bảo toàn từng dòng nhận ngay cả khi khóa nghiệp vụ thiếu hoặc trùng | Ghi đè R15/R16, mất R10 trước kiểm |
| Phân vùng A/Q/E ở cấp chi tiết | Cần giải thích receipt đi đâu trước SUM | NULL rơi khỏi cả hai nhánh, trộn ngoài phạm vi với lỗi |
| Giữ mọi reason nhưng count receipt riêng | Một dòng có thể có nhiều lỗi | R20 bị đếm thành ba dòng quarantine |
| Tính theo currency và kiểm hiện diện dòng 0 | Tổng tiền có thể che mất khóa | R03 biến mất nhưng tổng vẫn khớp |
| Cách ly cả nhóm trùng khóa | Không có version chứng minh bản đúng | Chọn 710000 chỉ vì nằm cuối mảng |

Nhánh ngoại lệ khi owner chưa cung cấp bằng chứng sửa R15/R16: vẫn HOLD, dù các lỗi amount và currency khác đã được giải quyết. Khi không đọc được manifest hoặc không có quyền đọc chi tiết cần thiết, ghi thiếu bằng chứng, nhờ đúng owner bổ sung; không tăng quyền, bỏ kiểm hoặc tự tạo receipt thay thế.

Một biên bản S0 có thể viết:

```text
Evidence: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Product: DQ-05 / company1000 / period2026-11 / POSTED
Manifest: SYN_DQ05_S0, 20 receipts; rule=LAB_DQ05_V1
Receipt classification: ACCEPTED7 / QUARANTINE11 / EXCLUDED2
Accepted warning: R06 CENTER_MISSING
Accepted detail: 7 unique business keys, includes R03 amount0
Accepted net: VND1150000; USD12000 minor units
Reason incidence: 13; distinct quarantine receipts11
Decision: HOLD publication because blocking Q is not zero
Next: owner verifies keys/status/date/currency/amount;
      rerun all receipt/key/payload and currency controls on a new approved cut.
Boundary: arithmetic and fixture only; SQL/SAP runtime/consumer authorization unverified.
```

Cổng nghiệm thu không nên chỉ là “quarantine ít hơn 5%”. Một lỗi khóa hoặc một chứng từ lớn có thể quan trọng hơn nhiều dòng lỗi định dạng nhỏ. Với DQ-05, ngưỡng 0 ngoại lệ chặn được đề bài quy định; không tự hạ ngưỡng sau khi thấy S0 không đạt. Nếu sản phẩm khác chấp nhận dữ liệu một phần, người có thẩm quyền phải duyệt phạm vi, mức sai lệch, nhãn công bố và audience; tiêu đề phải nói rõ thiếu dữ liệu nào.

Sau xác nhận sửa riêng cho S1, có thể ghi PASS **cho mô hình tổng hợp trong bộ nhớ** khi A=18/Q=0/E=2 và mọi kiểm soát đạt. Điều đó không mở cổng SAP thật. Phải kiểm khả năng triển khai, readback tại consumer và quyền đúng đường tiêu thụ trước khi có kết luận vận hành.

### 6.1 Chuỗi đầu-cuối và tiêu chí chấp nhận

Đầu vào cụ thể là 20 receipt của SYN_DQ05_S0 và hợp đồng LAB_DQ05_V1. Người kiểm tra chốt manifest → phân loại từng receipt bằng mục 5 → đối chiếu danh sách A/Q/E, reason và khóa → kiểm số đo theo currency → lập biên bản HOLD ở trên → chuyển các giá trị chưa biết cho owner. Chỉ khi nhận đủ xác nhận giả định S1 đã nêu ở mục 5.1 mới tạo kết quả cho SYN_DQ05_S1; không sửa kết luận hay payload lịch sử S0. Sản phẩm hoàn chỉnh gồm các bảng ở mục 3, đặc tả/oracle mục 5, năm quyết định thiết kế và biên bản ở mục 6, cùng các cổng dưới đây.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| S0 đủ 20 receipt, cùng cut/rule | Đối chiếu receipt hai chiều và tính phân vùng | A7/Q11/E2, không thiếu/thừa/lặp receipt; bảo toàn nhận không đồng nghĩa sản phẩm đã sạch |
| R06 center thiếu, R03 amount raw bằng 0 | Phân biệt warning với lỗi chặn và kiểm khóa | Cả hai vẫn ở A; R06 có CENTER_MISSING; không xóa R03 vì không làm đổi tổng |
| Q gồm 11 receipt với R20 có ba lỗi | Đếm receipt và reason riêng | Count Q=11, incidence=13; owner không đóng receipt chỉ vì reason chính đã được sửa |
| A của S0 theo chuẩn độc lập | So khóa/payload và tổng từng currency | 7 khóa, VND1150000/USD12000 minor; HOLD công bố toàn sản phẩm vì Q chưa bằng 0 |
| Đủ xác nhận S1 theo mục 5.1 | Phân loại lại toàn manifest mới và so chuẩn | A18/Q0/E2, VND3690000/USD23305 minor; chỉ PASS fixture S1, không đổi HOLD S0 |
| Thiếu xác nhận, cut hoặc quyền đọc cần thiết | Kiểm các bằng chứng bắt buộc trước nghiệm thu | UNKNOWN/HOLD đúng phạm vi; không đoán currency/khóa, không tự mở quyền hay tạo bằng chứng runtime |

Một phép kiểm không đạt phải liên kết tới đúng receipt hoặc điều kiện còn thiếu. Chẳng hạn, sau khi sửa amount của R07 mà R15/R16 vẫn xung đột, không được gọi toàn lô PASS; khi thay rule_version phải đánh giá lại cả A chứ không chỉ các receipt từng ở Q. Đây là ngoại lệ của chuỗi bàn giao, không phải lời cho phép sửa nguồn thật.

## 7. Phục hồi và kiểm tra lại mà không làm mất lịch sử

### 7.1 Sửa nguồn khác với sửa biểu thức để che lỗi

Quy tắc `COALESCE(amount, 0)` làm số receipt accepted tăng nhưng không tạo bằng chứng về amount bị thiếu. Tương tự, đổi mọi currency NULL thành VND có thể làm tổng VND tăng 300000 ở R09 mà không có căn cứ. Việc sửa phải chỉ ra ai xác nhận giá trị nào, theo hồ sơ nào, có hiệu lực từ cut nào.

Khi sửa rule do lỗi thiết kế, phải tăng rule_version và đánh giá lại cả các receipt trước đó đã accepted. Không chỉ chạy lại Q: một rule bị sửa có thể khiến dòng A cũ không còn hợp lệ. Ngược lại, khi source sửa payload, giữ liên kết original receipt/source key, version nguồn và bản đánh giá mới; không sửa lịch sử S0 thành “đã luôn sạch”.

### 7.2 Reprocessing không mặc nhiên là append

Nếu tập accepted S0 đã được đưa vào một target phục vụ thử nghiệm rồi S1 tiếp tục append, các dòng accepted cũ có thể bị tính hai lần. Cần hợp đồng nạp riêng theo grain và version: thay thế snapshot, upsert được kiểm đúng khóa hoặc cơ chế khác được hỗ trợ. Bài này chỉ mô tả điều cần chứng minh, không phát lệnh nạp/xóa/deploy trên SAP.

Ba kiểm tra tách biệt sau sửa:

- **Bảo toàn nhận:** Không mất receipt; E/A/Q mới giải thích đủ manifest mới.
- **Đúng dữ liệu:** Tập accepted đúng khóa/payload và tổng từng currency theo chuẩn độc lập.
- **Đúng phục vụ:** Consumer đọc đúng cut/rule version; không lẫn output S0 với S1 hoặc cộng dồn hai snapshot.

Một view accepted và một view quarantine đọc cùng raw đang biến động không tự tạo biên bản lịch sử. Nếu cần audit hoặc xử lý ngoại lệ theo thời gian, phải thiết kế nơi lưu bằng chứng được phép, quyền và retention phù hợp. Không export toàn bộ raw qua chat hoặc spreadsheet chung để tiện kiểm lỗi.

### 7.3 Quarantine vẫn phải được bảo vệ

Filter chất lượng không thay thế phân quyền. Với standard-space được giao, kiểm chính sách quyền ở raw, accepted, quarantine, reason và đường consumer; không suy từ việc user thấy ít dòng ở preview rằng mọi đường đã được bảo vệ. SAP có cơ chế data access control cho bảo vệ mức dòng với điều kiện áp dụng theo object/space/đường tiêu thụ; cần đối chiếu thiết kế quyền của tổ chức, không chia sẻ raw/quarantine để lách giới hạn đọc. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md).

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể với DQ-05 | Kiểm tra/cách sửa |
|---|---|---|
| SUM trước rồi mới tìm dòng lỗi | Không còn R03/R10/R15 để giải thích | Phân loại detail, giữ receipt và khóa trước aggregation |
| Amount NULL thành 0 | R07/R20 bị biến thành đóng góp hợp lệ giả | Error flag riêng; chỉ 0 raw hợp lệ được accepted |
| Dùng parseFloat cho raw | `12x` có thể bị đọc thành 12 | Parser theo hợp đồng, không nhận tiền tố hợp lệ của chuỗi lỗi |
| Gán currency mặc định | R09 bị cộng vào một đồng tiền tùy đoán | Cách ly currency thiếu, owner xác nhận |
| Q là NOT của predicate có NULL | Receipt có thể không thuộc nhánh A hay Q | Classification không NULL và kiểm tập receipt hai chiều |
| COUNT(amount) thay COUNT receipt | NULL amount không được phản ánh đúng số dòng nhận | Đếm receipt ở đúng grain, kiểm uniqueness riêng |
| Tổng reason count là count Q | S0 thành 13 “dòng lỗi” thay vì 11 | Distinct receipt cho count Q; reason incidence báo riêng |
| DISTINCT theo amount hoặc vài cột | Hai chứng từ hợp lệ cùng số tiền bị gộp | Giữ đủ bảy trường khóa và payload |
| Chọn receipt cuối khi trùng khóa | R15 hoặc R16 bị mất mà không có quyết định | Cách ly cả nhóm, đòi bằng chứng source/version |
| Loại dòng 0 | Count/khóa sai nhưng tổng vẫn đúng | Kiểm hiện diện R03 và anti-join hai phía |
| Coi số đo A là tổng nguồn đầy đủ | Báo cáo sai phạm vi trong khi Q còn 11 | Ghi partial/HOLD, chỉ công bố khi cổng đã duyệt đạt |
| Sửa dữ liệu mà không tăng cut/rule | Mất khả năng tái lập kết luận cũ | Bằng chứng mới liên kết S0/S1, giữ lịch sử |

## Bài thực hành

Mỗi bài dùng lại fixture S0 từ đầu, trừ khi đề nêu rõ ca S1. Không cộng dồn thay đổi giữa các bài. Làm trên giấy hoặc bằng các mảng trong bộ nhớ, không truy cập SAP thật.

### Bài 1. Kiểm bảng phân loại có count đúng nhưng thiếu receipt

**Đầu vào:** Một bảng kết quả 20 dòng đã vô tình bỏ R03 rồi thêm một bản sao R02. Các nhãn A/Q/E được sao chép từ dòng tương ứng.

**Yêu cầu:** Tính count A/Q/E và tổng VND của nhánh A bị lỗi; chỉ ra kiểm soát nào phát hiện sai phạm dù tổng count vẫn 20. Có đủ căn cứ kết luận nguồn mất R03 không, hay mới chứng minh output phân loại sai so với manifest?

### Bài 2. Đếm receipt và reason riêng

**Đầu vào:** Giữ S0 nhưng bổ sung lỗi ngày `2026-11-31` cho R20; các trường NULL khác giữ nguyên.

**Yêu cầu:** Báo count Q, reason incidence mới, số reason của R20 và primary_reason của R20 theo ưu tiên. Giải thích vì sao owner phải xử lý nhiều hơn reason chính.

### Bài 3. Hai chứng từ hợp lệ có cùng số tiền

**Đầu vào:** Chỉ hai dòng R01 và R22; R22 giống R01 về company/currency/amount/date/status/center nhưng document=`900022`, receipt_id=`R22`.

**Yêu cầu:** Nêu count A/Q, count khóa nghiệp vụ và tổng VND. Sau đó đổi riêng document của R22 thành `900001` nhưng giữ receipt_id khác: phân loại mới là gì, có được tự xóa R22 như replay không?

### Bài 4. Xác nhận sửa không phải phép quy đổi

**Đầu vào:** Các xác nhận S1 trong oracle được coi là dữ kiện đã được chủ nguồn phê duyệt. Trong đó R17 là ghi sai mã currency, được xác nhận đúng là USD; R16 là một chứng từ khác với document=`900016`.

**Yêu cầu:** Tự tính phần tăng accepted net VND và USD so với S0, count A/Q/E mới và tổng mới. Viết một câu nêu rõ vì sao R17 không sử dụng tỷ giá, và một câu nêu điều còn chưa được chứng minh về SAP runtime.

### Bài 5. Đọc một báo cáo chất lượng “xanh”

**Đầu vào:** Một dashboard chỉ ghi “20 dòng đã xử lý; tổng VND 1150000, USD 12000; lỗi 0”, do chỉ lấy V_ACCEPTED rồi kiểm lỗi trên chính tập đó. Q và E không có widget, manifest không được đối chiếu.

**Yêu cầu:** Viết lại bộ chỉ tiêu tối thiểu và kết luận. Chỉ ra ba bằng chứng cần bổ sung trước khi người có thẩm quyền cân nhắc công bố, không đề xuất mở quyền hoặc xóa ngoại lệ để dashboard xanh.

<details>
<summary>Gợi ý tự đối chiếu cho 5 bài</summary>

**Bài 1:** A vẫn 7, Q=11, E=2; tổng VND bị giảm 200000 do mất dòng 0 rồi thêm R02 âm 200000, còn 950000. Count tổng không phát hiện. So receipt_id hai chiều thấy thiếu R03, thừa bản sao R02; uniqueness receipt cũng sai. Chỉ chứng minh output khác manifest đã cho, chưa chứng minh lỗi tại extractor hay SAP nguồn. Giữ HOLD và tìm đúng lớp sai.

**Bài 2:** Q vẫn 11; incidence tăng từ 13 thành 14; R20 có bốn reason. Do ưu tiên POSTING_DATE_INVALID đứng trước STATUS_REQUIRED, primary_reason mới là POSTING_DATE_INVALID. Vẫn phải xử lý cả status, currency, amount; giải quyết reason chính chưa làm receipt accepted.

**Bài 3:** Ban đầu A=2/Q=0, hai khóa nghiệp vụ, tổng VND=2400000. Khi document của R22 đổi thành 900001, cùng khóa/payload trong snapshot không có bằng chứng replay: cả hai receipt vào Q với KEY_DUPLICATE, A=0. Không tự chọn bản đầu/cuối hoặc xóa một receipt để thông qua. Nếu có bằng chứng giao lại được duyệt trong một hợp đồng khác, phải kiểm lại theo hợp đồng đó, không ngầm thay quy tắc bài.

**Bài 4:** Phần tăng VND là R07 80000 + R09 300000 + R10 100000 + R11 200000 + R12 400000 + R15 700000 + R16 710000 + R20 50000 =2540000; cộng S0 1150000 thành 3690000. Phần tăng USD là R08 1200 + R17 10000 + R18 105 =11305; cộng 12000 thành 23305 minor USD. A=18/Q=0/E=2. R17 là sửa mã do chủ nguồn xác nhận, không chuyển một giá trị EUR sang USD. Kết quả chỉ chứng minh fixture trong bộ nhớ; chưa validate SQL, chạy SAP, đọc consumer hoặc kiểm quyền thật.

**Bài 5:** Báo nhận=20, trong đánh giá=18, A=7, Q=11, E=2; A có warning=1; reason incidence=13; accepted net tách VND/USD và cổng công bố HOLD. Bổ sung manifest/cut và đối chiếu receipt/khóa/payload; danh sách Q/reason/owner cùng bằng chứng sửa được duyệt; bằng chứng cấu hình/rule có hiệu lực, readback và quyền tại đúng consumer. Các phép kiểm cú pháp/metric xanh không thay ba lớp bằng chứng đó.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời theo hợp đồng DQ-05, không coi đáp án là hành vi mặc định của mọi nguồn SAP.

1. Vì sao receipt_id không thể thay khóa nghiệp vụ và khóa nghiệp vụ cũng không thể thay receipt_id trong lớp raw của S0?
2. Một receipt có company chưa biết bị điều kiện WHERE loại khỏi accepted. Vì sao chưa thể kết luận nó thuộc E, và cần cột nào để tránh rơi khỏi cả ba nhánh?
3. R06 thiếu center nhưng R09 thiếu currency. Vì sao một dòng là warning trong A, dòng kia ở Q? Điều gì phải đổi nếu sản phẩm khác yêu cầu center bắt buộc?
4. Vì sao tổng reason incidence có thể lớn hơn số receipt Q? Nếu chỉ dùng primary_reason để lập báo cáo lỗi thì thông tin nào của R20 bị mất?
5. Bảo toàn count A+Q+E=20 và tổng A khớp có chứng minh đủ receipt/payload không? Nêu một phép kiểm chi tiết bổ sung ngoài phép SUM.
6. Tại sao không thể gọi bridge VND4360000/USD12000 là tổng nguồn đầy đủ, hoặc biến COUNT trên một cột thành phép đếm receipt mà chưa kiểm grain và semantics?
7. Với S1, Q=0 và oracle PASS. Còn thiếu những gì để kết luận consumer trên SAP thật đủ điều kiện sử dụng; có được ghi đè hồ sơ HOLD S0 không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Receipt định danh dòng nhận vật lý; hai receipt có thể cùng khóa nghiệp vụ và phải cùng được giữ để thấy xung đột. Khóa bảy trường định danh dòng chứng từ; hai document khác nhau cùng amount không được gộp. Dùng khóa nghiệp vụ để ghi đè raw sẽ mất bằng chứng R15/R16; dùng receipt làm khóa nghiệp vụ sẽ coi bản nhận lại là giao dịch mới.

**Câu 2.** Không vào accepted chỉ nói dòng chưa đạt điều kiện A; NULL/mã lạ không chứng minh chắc chắn ngoài phạm vi. DQ-05 chỉ tạo E khi company/status đã biết và thực sự ngoài sản phẩm. Cần classification đầy đủ, không NULL, cùng scope_class/reason và đối chiếu toàn manifest để mọi receipt được giải thích.

**Câu 3.** Hợp đồng cho center thiếu là cảnh báo không chặn, nhưng currency cần để diễn giải và cộng amount nên thiếu currency bị chặn. Đây là chính sách theo sản phẩm, không phải NULL nào cũng có cùng mức xử lý. Nếu đổi center thành bắt buộc, cần rule_version được duyệt, đánh giá lại toàn snapshot kể cả A cũ, rồi kiểm lại kết luận theo quy tắc mới.

**Câu 4.** Một receipt có thể có nhiều reason; S0 có 11 receipt Q nhưng 13 incidence. Primary_reason chỉ dùng định tuyến ổn định. Với R20, chỉ hiển thị STATUS_REQUIRED sẽ giấu hai lỗi CURRENCY_REQUIRED và AMOUNT_MISSING; sửa status chưa làm dòng hợp lệ.

**Câu 5.** Không. Count có thể được bù bởi một bản lặp, còn hai payload sai bù tiền cũng giữ tổng. Phải so tập/đa tập receipt_id hai chiều, uniqueness và payload với chuẩn cùng manifest, rồi kiểm khóa nghiệp vụ riêng; dòng 0 vẫn cần chứng minh hiện diện.

**Câu 6.** Bridge chỉ bao gồm receipt có amount parse được và currency được hỗ trợ; có phần Q/E cộng được nhưng chưa đủ điều kiện nghiệp vụ, và các dòng khác bị loại khỏi phép cộng có điều kiện. COUNT theo một cột còn tùy semantics của node, NULL và tính phân biệt; đếm receipt phải dùng phép đếm rõ nghĩa ở grain một dòng/receipt sau kiểm uniqueness, không suy từ tổng amount hay reason rows.

**Câu 7.** Cần xác nhận sửa nguồn/rule và cut có hiệu lực, khả năng parser/kiểu dữ liệu/cú pháp theo môi trường, đầy đủ dữ liệu nguồn, readback đúng cut tại consumer, quyền và quyết định công bố được phép. Oracle chỉ kiểm mô hình trong bộ nhớ. Giữ riêng S0 HOLD và S1 PASS fixture để tái lập điều đã biết ở từng cut, không viết lại lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Manifest/cut, phạm vi nguồn/client/ledger/kỳ và rule/reference version được chốt trước đối chiếu; phần chưa xác minh giữ UNKNOWN.
- [ ] Receipt_id ổn định và duy nhất theo dòng nhận, khóa nghiệp vụ đủ bảy trường; mã và số 0 đầu vẫn là chuỗi.
- [ ] E chỉ gồm receipt chắc chắn ngoài sản phẩm; company/status chưa biết không bị filter làm biến mất.
- [ ] A/Q/E rời nhau, phủ đúng manifest theo receipt hai chiều và payload, không chỉ khớp count.
- [ ] Parser phân biệt NULL/rỗng/sai định dạng với 0; dấu và scale theo hợp đồng, không gán amount/currency mặc định.
- [ ] Mọi receipt trong nhóm trùng/xung đột được giữ cùng reason; không chọn bản cuối hoặc DISTINCT để vượt cổng.
- [ ] Count Q và reason incidence có grain riêng; R20 giữ đủ ba lỗi, primary_reason không thay danh sách đầy đủ.
- [ ] R06 warning vẫn ở A, R03 bằng 0 vẫn hiện diện; thay đổi chính sách phải có rule mới và đánh giá lại cả A.
- [ ] S0 có A7/Q11/E2, 13 incidence, 7 khóa A, VND1150000/USD12000 minor; tổng A không được gọi là tổng sản phẩm đầy đủ.
- [ ] Bridge hạn chế có nhãn tập đủ điều kiện số học; không cộng currency, che amount không parse được hay suy count Q từ reason.
- [ ] S1 có manifest và xác nhận riêng, A18/Q0/E2 và tổng VND3690000/USD23305 minor; giữ lịch sử S0 và không append hai snapshot vào số đo.
- [ ] Hồ sơ tách PASS fixture khỏi công bố/runtime; raw/Q/reason và consumer được bảo vệ đúng quyền, không lộ dữ liệu thật hoặc tự deploy/chạy SAP.

## 8. Tóm tắt để mang sang một sản phẩm dữ liệu thật

Một mô hình tốt không chỉ có filter “lấy dòng hợp lệ”, mà còn giải thích được mọi receipt còn lại đi đâu. Tập accepted phải có grain và khóa đúng, amount có nghĩa, currency đúng đơn vị và phép cộng có thể tái lập. Tập quarantine phải giữ lỗi, owner và liên kết nguồn; không mất đi chỉ vì không được đưa vào SUM.

Trước khi sử dụng trên hệ thống thật, người phụ trách phải xác nhận scope/cut, hợp đồng nguồn, parser và giới hạn kiểu dữ liệu, bộ quy tắc/danh mục, thiết kế quyền, nơi giữ bằng chứng và điều kiện công bố. Nếu một điều kiện bắt buộc chưa có, ghi UNKNOWN/HOLD đúng phạm vi, không biến giá trị chưa biết thành 0 hay dữ liệu mặc định.

## Tài liệu tham khảo

Các nguồn SAP chính thức được mở và đối chiếu ngày **17/12/2026**. Tên object DQ-05, quy tắc, fixture, ngưỡng 0 ngoại lệ và oracle là thiết kế học tập. Khi triển khai cần kiểm lại release, loại space, nguồn, kiểu dữ liệu và quyền trong môi trường được giao; bài này không xác nhận đã chạy SAP.

1. [Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md): các phép chuẩn bị dữ liệu và ranh giới graphical view.
2. [Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md): truy vấn SQL/SQLScript và việc validate/preview theo công cụ.
3. [Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md): filter bằng biểu thức SQL và kiểm output của node.
4. [Create a Calculated Column in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-calculated-column-in-a-graphical-view-3897f48.md): cột tính toán có biểu thức và data type.
5. [Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md): aggregation, grouping, COUNT và HAVING.
6. [SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md): tập con cú pháp Datasphere, CASE và predicate NULL.
7. [SQL Functions Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-functions-reference-6d624a1.md): các hàm được hỗ trợ, chuyển kiểu và xử lý NULL.
8. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): kiểm soát quyền mức dòng và điều kiện áp dụng.
