# Thiết lập quy tắc chuyển đổi bằng chức năng chuẩn

> **Trọng tâm bài học:** Chọn và đặc tả quy tắc chuyển đổi chuẩn bằng hợp đồng trường, dấu, thời gian lookup và đơn vị có thể đối chiếu từng dòng. **Nguyên tắc cốt lõi:** Tách cách suy giá trị khỏi cách cập nhật đích và runtime; không dùng default, tổng tiền khớp hoặc PASS bộ nhớ để thay thế bằng chứng ngữ nghĩa và tính đầy đủ.

## Mục tiêu học tập

- Phân biệt trách nhiệm Transformation, DTP, rule type và aggregation type bằng đầu ra cần chứng minh.
- Chọn ứng viên Direct Assignment, Constant, Formula, Lookup và conversion theo điều kiện dữ liệu cụ thể.
- Tính tám target cùng hai bucket tiền, năm bucket department/currency và hai bucket material/unit.
- Kiểm chứng ngày posting khác ngày đọc lookup, dấu âm, dòng zero và dữ liệu ngoài hợp đồng mà không ép default.
- Bác bỏ lỗi bù trừ, trùng K, mất zero và sai quantity dù tổng tiền có thể không đổi.
- Bàn giao hồ sơ tách PASS logic fixture, HOLD sáu dòng lỗi và khả năng SAP release/runtime còn chưa xác minh.

## 1. Bắt đầu bằng kết quả cần chứng minh, không bằng đoạn routine

Một luồng dữ liệu chứng từ có thể không cần dòng ABAP tùy biến nào mà vẫn chứa nhiều quyết định khó: lấy số tiền nào, áp dấu ở đâu, tra thuộc tính tại ngày nào, khi nào được điền hằng số và khi nào phải giữ lỗi. Chọn chức năng chuẩn chỉ có ích khi người khác giải thích được vì sao đầu ra của từng dòng đúng.

Bài này thuộc chương **Biến đổi và DTP** của module **SAP Data Analytics**. Trọng tâm là lựa chọn và đặc tả các quy tắc chuẩn của Transformation để đi từ dữ liệu nguồn đã biết sang trường đích có ngữ nghĩa rõ ràng. Bài không dạy tạo một routine thay cho toàn bộ công cụ, không lặp lại thiết kế khóa aDSO, và không dùng màn hình tải thành công để thay thế kiểm tra phép biến đổi.

SAP phân biệt Transformation, nơi xác định cách suy ra trường đích, với DTP, nơi xác định dữ liệu và cách chuyển giữa các đối tượng. Vì vậy, trong hồ sơ học tập phải tách quy tắc tính một dòng khỏi phạm vi chuyển dữ liệu. [SAP Learning: Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3)

**Ranh giới thực hành:** toàn bộ tên nguồn, mã chứng từ, quy tắc, danh mục tham chiếu và số tiền dưới đây là tổng hợp. Không có tài khoản, endpoint, RFC destination hoặc tenant thật. Không tạo hay kích hoạt Transformation, không chạy DTP, không sửa master data, tỷ giá, đơn vị hoặc quyền. JavaScript chỉ là oracle cho hợp đồng bài tập trong bộ nhớ, không phải mã triển khai SAP hoặc bộ giả lập Formula Builder.

Đích đến của bài là một bảng quy tắc có đầu vào, đầu ra, điều kiện lỗi và bằng chứng áp dụng; một bộ expected độc lập theo từng dòng; cùng kết luận chỉ ra phần nào đã kiểm tra bằng fixture, phần nào còn phải xác minh trên release và runtime được phép.

## 2. Tách năm quyết định thường bị gộp thành “mapping”

Trong thiết kế của bài, một trường đích được mô tả bằng năm quyết định độc lập. Đây là khung đặc tả do bài xây dựng, không phải năm tab bắt buộc trong giao diện SAP.

| Quyết định | Câu hỏi phải trả lời | Ví dụ trong bài | Lỗi nếu bỏ qua |
|---|---|---|---|
| Danh tính | Dòng đang nói về đối tượng nào? | Bảy thành phần K giữ nguyên dạng chuỗi | Hai dòng khác công ty bị gộp |
| Suy giá trị | Trường đích lấy trực tiếp, hằng, công thức hay lookup? | Net bằng gross trừ discount rồi áp D/C | Số tiền có vẻ đúng nhưng sai nghĩa |
| Kiểu và miền | Giá trị nào hợp lệ, độ chính xác nào? | Số nguyên minor an toàn; currency có trong hợp đồng | Chuỗi trông như số được ép kiểu ngầm |
| Cập nhật đích | Giá trị đó là hiện trạng hay chênh lệch? | Fixture chỉ tạo ảnh một lần, chưa cập nhật active | Cộng các after-image thành doanh số mới |
| Phạm vi chứng minh | Đúng trên dữ liệu nào, tại cut nào? | RULE-LAB-v1 và REF-01 | PASS bộ nhớ bị gọi thành PASS SAP |

Một nối trường đẹp trên sơ đồ chỉ thể hiện một phần quyết định thứ hai. Nó chưa trả lời bốn quyết định còn lại. Ngược lại, một bộ mã tính đúng với ba dòng không đủ chứng minh lựa chọn giao diện hoặc runtime đã được hỗ trợ.

### 2.1. Rule type không phải aggregation type

Rule type trả lời cách có giá trị trường; aggregation type liên quan cách cập nhật key figure hoặc data field ở đích. Tài liệu SAP mô tả các lựa chọn cập nhật phụ thuộc thuộc tính mô hình, trong đó có Summation, Maximum, Minimum và Overwrite ở cấu hình được nêu. Không lấy tên phép cộng trong một công thức làm bằng chứng đích phải SUM. [SAP Help: Aggregation Type](https://help.sap.com/docs/PRODUCT_ID/107a6e8a38b74ede94c833ca3b7b6f51/4a489c46826114d1e10000000a42189c.html)

Trong fixture, `gross - discount` tạo net của một dòng chứng từ. Nếu ngày mai nhận ảnh net mới của chính K đó, câu hỏi cập nhật hiện trạng vẫn cần hợp đồng nguồn–đích riêng. Oracle bài này không thực hiện activation, aggregation tại đích hoặc delta propagation. Tránh suy diễn một hàm biến đổi thuần thành cơ chế chống trùng tải.

### 2.2. Không dùng DTP filter để che lỗi quy tắc

Giả sử một dòng sai currency. Xóa nó khỏi phạm vi DTP có thể làm request bớt lỗi, nhưng cũng thay câu hỏi nguồn–đích. Trong hồ sơ bài tập, dòng không đạt phải còn một disposition và lý do; không được biến mất chỉ để tổng tiền trông hợp lý.

Nếu một phạm vi nghiệp vụ được loại có chủ đích, cần hợp đồng selection và expected cho phạm vi đó. Trường hợp sai dữ liệu không tự trở thành trường hợp ngoài phạm vi. Hai quyết định có chủ sở hữu và tiêu chí nghiệm thu khác nhau.

### 2.3. Đường kiểm chứng quy tắc trước khi kết luận

```mermaid
flowchart TD
    A["Source manifest R01–R14"] --> B["Chốt RULE-LAB-v1 và REF-01"]
    B --> C["Kiểm hợp đồng và reference"]
    C -->|"Gói hợp lệ"| D["Kiểm kiểu, miền và ngày từng dòng"]
    C -->|"Mơ hồ hoặc đổi chính sách"| E["HOLD toàn gói logic"]
    D -->|"Dòng hợp lệ"| F["Direct, constant, formula, lookup và unit"]
    D -->|"Dòng không đạt"| G["Disposition REJECT kèm ID và lý do"]
    F --> H["Kiểm K duy nhất và multiplicity"]
    H --> I["So toàn payload với expected độc lập"]
    I --> J["Đối chiếu tiền và lượng theo nhóm"]
    G --> K["Giữ đủ đường giải trình 14 ID"]
    J --> K
    K --> L["PASS logic tám target; HOLD phạm vi còn sáu lỗi"]
    L --> M["Applicability SAP vẫn chưa xác minh"]
```

Đây là sơ đồ kiểm chứng artifact, không phải sơ đồ các bước runtime SAP hoặc chỉ thị tạo Transformation. Nhánh gói mơ hồ dừng trước khi dùng reference; nhánh lỗi dòng vẫn giữ ID/lý do. Nhánh tám target đúng không xóa nghĩa vụ giải trình sáu reject, cũng không cấp quyền thực thi hoặc quyết định aggregation tại đích.

## 3. Chọn chức năng chuẩn và ghi rõ điều kiện sử dụng

SAP cung cấp các rule type như Direct Assignment, Constant, Formula, Lookup, Time và các lựa chọn khác. Initial để trường ở giá trị khởi tạo không đồng nghĩa No Transformation, vốn không ghi key figure theo ngữ cảnh được tài liệu mô tả. Công thức có thể dùng thư viện hàm chuẩn thay vì ABAP tùy biến. [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

Bảng sau là **quyết định cho RULE-LAB-v1**, không phải ma trận hỗ trợ SAP cho mọi release. Cột cuối nêu bằng chứng còn thiếu trước khi chuyển thiết kế sang công cụ thật.

| Nhu cầu của lab | Lựa chọn thiết kế ưu tiên | Điều kiện trong hợp đồng lab | Cần xác minh ngoài lab |
|---|---|---|---|
| Giữ namespace và K | Direct Assignment | Đúng kiểu chuỗi, không trim hoặc đổi case | Field/InfoObject, conversion/transfer logic liên quan |
| Gắn kịch bản thực tế | Constant `ACTUAL` | Cả batch thuộc kịch bản đó | Ý nghĩa trường và selection thật |
| Tính net có dấu | Formula | Gross/discount là magnitude cùng currency, D/C áp một lần | Hàm, kiểu và precision thực trên runtime |
| Suy kỳ lịch từ ngày | Hàm ngày chuẩn nếu phù hợp | Ngày hợp lệ; calendar month, không phải fiscal period | Hàm cụ thể, trường thời gian và lịch đích |
| Lấy đơn vị phụ trách | Lookup | REF-01 duy nhất theo namespace và ngày đọc cố định | Đối tượng lookup, full key, hiệu lực và cách đọc được hỗ trợ |
| Chuẩn hóa gram sang kilogram | Chuyển đổi đơn vị chuẩn nếu đủ điều kiện | Cùng chiều khối lượng, tỷ lệ lab rõ | Conversion type, reference và dữ liệu đơn vị thật |
| Không có dữ kiện để tính | Giữ lỗi/HOLD trong hồ sơ | Không bịa hằng số hoặc số 0 | Cơ chế lỗi được phép của luồng thật |

### 3.1. Direct Assignment vẫn cần hợp đồng trường

Trong lab, source và client là chuỗi phân biệt namespace. Chuyển `"100"` thành số 100 rồi chuyển lại không có ích; chuyển item `"001"` thành 1 làm mất biểu diễn. Chỉ giữ nguyên giá trị đã phù hợp hợp đồng. Nếu nguồn cần chuẩn hóa, đặc tả đó phải được viết riêng chứ không ẩn trong mô tả “direct”.

Không mặc định tên trường giống nhau là đủ. Một trường `AMOUNT` có thể là gross, net, tax, số tiền đã có dấu hoặc magnitude. Bài chọn tên rõ và vẫn ghi công thức; không cho phép lấy trường có tên gần giống để lấp chỗ trống.

### 3.2. Constant phải là sự thật của phạm vi, không là cách giấu thiếu dữ liệu

Hằng `ACTUAL` hợp lệ vì hợp đồng batch của lab chỉ gồm chứng từ thực tế. Nếu trộn kế hoạch vào cùng batch, hằng đó trở thành sai ngay cả khi tám dòng hiện tại vẫn qua kiểm tra. Một thay đổi selection có thể buộc xét lại rule mà không cần đổi công thức tiền.

Không dùng hằng `VND` chỉ vì đa số nguồn là VND. R05 và R06 thuộc USD; hằng đó làm số 1750 bị gán sang một đơn vị khác. Cũng không điền department `UNKNOWN` rồi coi lookup đã thành công. Nếu có chính sách UNKNOWN hợp lệ, trạng thái và ảnh hưởng báo cáo phải được thiết kế, không phải tự nảy sinh từ default.

### 3.3. Formula cần kiểm kết quả theo kiểu đích

Một biểu thức đúng đại số chưa chắc có cùng cách đánh giá giữa các kiểu đầu vào. Tài liệu Creating a Formula của SAP có ví dụ cần ép kiểu tường minh để một so sánh hoạt động trên HANA runtime. Điều rút ra cho kiểm chứng là ghi rõ kiểu trước phép toán, không dựa vào ép kiểu ngầm của một ngôn ngữ khác. [SAP Help: Creating a Formula](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/009b5790e7b24c6b8b3868993ca26ed0.html)

Oracle dùng BigInt sau khi đã kiểm Number là số nguyên an toàn. Đây là cách giữ phép tính fixture chính xác, không phải tuyên bố SAP dùng BigInt hoặc chỉ có giới hạn tương tự. Với target thật cần chứng minh precision, scale, giới hạn và làm tròn bằng metadata đúng release.

### 3.4. Lookup là một phép liên hệ có khóa và thời gian

Trong chi tiết quy tắc, SAP có lựa chọn Lookup và ánh xạ trường của đối tượng được đọc. Không bỏ qua mapping các thành phần khóa chỉ vì giao diện có đề xuất sẵn. [SAP Help: Editing Rule Details](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3dd4fc18aacf40cdaf97da0fa48b847a.html)

REF-01 dưới đây là bảng giả lập. Chính sách lab yêu cầu đúng một dòng hiệu lực ở ngày cố định 2026-07-01. Không có dòng hoặc có hai dòng đều là lỗi. Đây là lựa chọn nghiệm thu của bài, không khẳng định SAP luôn trả cùng mã lỗi hay cùng cách xử lý khi lookup thất bại.

Ngày posting của chứng từ và ngày đọc thuộc tính là hai vai trò riêng. R08 được ghi ngày 2026-06-30 nhưng tra REF-01 tại 2026-07-01. Kết quả NEW không có nghĩa posting date bị đổi hoặc dữ liệu lịch sử đã bị sửa. Nếu người dùng muốn department tại ngày phát sinh, đó là hợp đồng khác cần đánh giá cách thực hiện trên đối tượng thật.

### 3.5. Chuyển đổi đơn vị không phải chỉ đổi nhãn

SAP phân biệt conversion trong reporting và trong Transformation, đồng thời mô tả conversion type, reference và các trường hợp theo đơn vị hoặc theo InfoObject. Lưu cả số gốc lẫn số quy đổi giúp tránh mất căn cứ đối chiếu. [SAP Learning: Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb)

Lab chỉ dùng gram sang kilogram với tỷ lệ chính xác 1000 g = 1 kg. `qtyMilliKg` là số phần nghìn kilogram nên bằng magnitude gram sau áp dấu. Không sử dụng hệ số theo material, tỷ giá, đổi currency hoặc làm tròn phần lẻ. Vì vậy PASS phép tính này không chứng minh conversion type thật đã tồn tại hoặc đúng.

## 4. Release, runtime và rule group là một phần hồ sơ

### 4.1. Không lập ma trận “chạy ở mọi nơi” từ một ví dụ

SAP mô tả Transformation có ABAP runtime hoặc SAP HANA runtime và việc kiểm khả năng hỗ trợ khi đổi runtime; HANA là phương án xử lý, không thay thế mặc định cho mọi tình huống ABAP. Do đó, hồ sơ phải nêu runtime được xác nhận thay vì suy từ việc không viết routine. [SAP Learning: Identifying Runtime in Transformations](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/identifying-runtime-in-transformations_e644c38c-fad9-460d-bac8-a9cf201205c4)

Phiếu áp dụng của lab để trống bằng chứng hệ thống thật có chủ ý:

| Trường hồ sơ | Giá trị trong bài | Ý nghĩa |
|---|---|---|
| Hợp đồng | RULE-LAB-v1 | Phiên bản logic bài tập |
| Nguồn/đích SAP thật | CHƯA XÁC MINH | Không tạo technical name giả giống hệ thật |
| Release/SPS/BWMT | CHƯA XÁC MINH | Không dùng phiên bản Node thay cho SAP release |
| Runtime Transformation | CHƯA XÁC MINH | Chưa chạy consistency/runtime check SAP |
| Rule catalog và hàm thực | CHƯA XÁC MINH | Mới chốt yêu cầu chức năng |
| Ngày đọc lookup | 2026-07-01, hằng lab | Cố định để người khác tái tính được |
| Oracle | JavaScript bộ nhớ | Chỉ xác nhận yêu cầu trên fixture |
| Quyền/load/activation/performance | NOT_EXECUTED | Không nằm trong phép thử này |

Nếu một trang Help ghi release lịch sử hoặc đường dẫn `latest`, không lấy đó làm bằng chứng cài đặt đang dùng. Trong lượt rà này, nội dung chỉ mục Help hiển thị **Editing Rule Details** và **Creating a Formula** ở **2023 SPS10**, **Aggregation Type** ở **2023 SPS09**; phần nội dung động không đọc đầy đủ trực tiếp được. Các mốc đó là phạm vi nguồn tham khảo, không phải release được xác nhận của người học. Tài liệu Learning là cơ sở học tập đã đọc, không thay cho metadata và ghi nhận kiểm tra tại landscape thật.

### 4.2. Một input không mặc nhiên luôn sinh một output

SAP cho phép các rule group trong một Transformation; group bổ sung có thể biểu diễn quy tắc khác cho các characteristic liên quan. Vì vậy phải xét số đầu ra và vai trò từng group, không coi thêm group là cách trình bày vô hại. [SAP Learning: Using Rule Groups](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-rule-groups_bf446d65-f7fc-4e4a-b2f1-060918a9ce82)

RULE-LAB-v1 chốt đúng một group logic: mỗi dòng hợp lệ sinh một target record. Không có group phụ chia doanh số, hoa hồng hoặc phân bổ thời gian. Nếu một bản thiết kế sinh hai vai trò từ cùng chứng từ, expected phải mô tả hai vai trò, khóa và số tiền riêng. Không dùng tổng hai vai trò như thể chúng vẫn là cùng một chỉ tiêu.

Ví dụ phản chứng riêng: đầu vào net 100 có một dòng target net 100. Nếu thêm group thứ hai cũng đưa net 100 vào cùng measure mà không có chiều phân biệt, tập nhận có thể chứa hai đóng góp 100. Kết quả 200 không sửa được bằng cách đổi rule tính net thành chia đôi. Cần quay lại mục đích group và grain. Ví dụ 100 này độc lập với fixture chính, không cộng vào số 120000 VND.

## 5. Hợp đồng RULE-LAB-v1

### 5.1. Grain và danh tính

Một dòng nguồn là một dòng chứng từ đã được chốt trong snapshot tổng hợp. Không có delta stream, không có ảnh before/delete và không có đổi phiên bản nguồn trong bài. Mỗi ID fixture duy nhất, nhưng ID không phải khóa nghiệp vụ. Khóa đích logic là:

```text
K = [source, client, company, fiscalYear, document, item, ledger]
```

Các thành phần bắt buộc là primitive string, có miền định dạng trong oracle. Giữ source và client; `S4A/100/1000/2026/8100/001/0L` khác `S4A/100/2000/2026/8100/001/0L`. Không trim hoặc đệm mã tự động. Có K trùng trong đầu ra là lỗi batch, không chọn dòng đầu/cuối.

### 5.2. Số tiền, số lượng và ngày

- `gross`, `discount`: magnitude minor không âm, cùng currency trong mỗi dòng; discount không lớn hơn gross.
- `dc`: D tạo số dương; C tạo số âm cho cả net và lượng. Không nhân dấu thêm ở bước tổng.
- `currency`: chỉ VND hoặc USD theo phạm vi lab; VND scale 0, USD scale 2. Đây là hợp đồng bài, không là quy tắc định dạng mọi cột SAP.
- `postingDay`: YYYYMMDD, ngày Gregorian thật; `calendarMonth` là sáu ký tự YYYYMM. Không gọi nó là fiscal period.
- `costCenter`: mã lab; tra theo source/client/company/costCenter và ngày đọc cố định 20260701.
- `material`: M01 hoặc M02; `qtyGrams`: magnitude gram nguyên không âm; target giữ cả gram gốc và lượng có dấu milli-kilogram.
- `scenario`: hằng ACTUAL; ghi vào từng target để chứng minh đã áp đúng phạm vi.

Các số tiền sau công thức được biểu diễn thành chuỗi số nguyên trong oracle để giữ kết quả chính xác. Hình thức chuỗi này là thiết kế của artifact học tập, không phải kiểu vật lý aDSO. Target giữ `grossMinor` và `discountMinor` gốc để đối chiếu; `amountMinor` là net có dấu.

### 5.3. Bảng quy tắc có thể rà soát

| ID quy tắc | Đầu vào | Đầu ra | Hành vi lab | Khi không đạt |
|---|---|---|---|---|
| R-K | Bảy thành phần K | Cùng K | Chuyển nguyên chuỗi sau kiểm miền | E_KEY hoặc E_SCOPE |
| R-C | Metadata batch | scenario | Gán ACTUAL | E_CONTRACT nếu thay hằng |
| R-DATE | postingDay | calendarMonth | Kiểm ngày rồi lấy kỳ lịch | E_DATE |
| R-NET | gross, discount, dc | amountMinor | `(gross-discount) × sign` | E_AMOUNT hoặc E_DC |
| R-CUR | currency | currency | Giữ mã đã kiểm miền | E_CURRENCY |
| R-REF | namespace, costCenter, REF-01, ngày đọc | department | Đúng một dòng hiệu lực | E_LOOKUP |
| R-UOM | qtyGrams, dc | qtyMilliKg, unit | Giữ tỷ lệ chính xác; unit KG | E_QUANTITY |
| R-TRACE | id và đầu vào | Provenance trong target | Giữ id, postingDay, magnitude gốc | So toàn payload |

Mã E_* là nhãn riêng của oracle. Không dùng chúng để tìm log SAP thật hoặc nói rằng DTP sẽ trả đúng tên này. Trong triển khai có phép, mỗi lỗi cần được ánh xạ sang cơ chế xử lý và bằng chứng được hỗ trợ của luồng đó.

## 6. Fixture: tự tính expected trước khi nhìn mã

### 6.1. Namespace và bảng tham chiếu REF-01

Mặc định K có source S4A, client 100, company 1000, fiscalYear 2026, ledger 0L. Cột khác mặc định được ghi rõ trong bảng nguồn. ID là nhãn để tra bảng bài tập, không tham gia lookup department.

Khoảng hiệu lực gồm cả ngày đầu và ngày cuối. REF-01 là snapshot đã được cấp cho bài; không có hành động load/activate dữ liệu chủ.

| source | client | company | costCenter | from | to | department |
|---|---|---|---|---|---|---|
| S4A | 100 | 1000 | CC10 | 20260101 | 20260630 | OLD |
| S4A | 100 | 1000 | CC10 | 20260701 | 20261231 | NEW |
| S4A | 100 | 1000 | CC20 | 20260101 | 20261231 | OPS |
| S4A | 100 | 2000 | CC10 | 20260101 | 20261231 | WEST |
| S4A | 100 | 1000 | CC30 | 20260101 | 20261231 | INT |
| S4B | 100 | 1000 | CC20 | 20260101 | 20261231 | EXT |

Điểm cần quan sát là cùng CC10 có thể về NEW hoặc WEST vì company khác; cùng CC20 có thể về OPS hoặc EXT vì source khác. Bỏ namespace có thể giữ nguyên net toàn tập nhưng phân bổ báo cáo sai.

### 6.2. Mười bốn dòng nguồn

Các giá trị gross/discount/qty là magnitude; chỉ dc quyết định dấu. R13 cố ý có document dạng Number, không phải string. Giá trị `"1.5"` của R14 là chuỗi không hợp lệ, không phải 1,5 gram được hỗ trợ.

| ID | source | company | doc/item | postingDay | dc | gross | discount | currency | CC | material | qtyGrams |
|---|---|---|---|---|---|---:|---:|---|---|---|---:|
| R01 | S4A | 1000 | 8100/001 | 20260701 | D | 100000 | 10000 | VND | CC10 | M01 | 2500 |
| R02 | S4A | 1000 | 8100/002 | 20260702 | C | 20000 | 0 | VND | CC10 | M01 | 1000 |
| R03 | S4A | 1000 | 8101/001 | 20260703 | D | 0 | 0 | VND | CC20 | M01 | 0 |
| R04 | S4A | 2000 | 8100/001 | 20260704 | D | 12000 | 2000 | VND | CC10 | M01 | 5000 |
| R05 | S4A | 1000 | 8102/001 | 20260705 | D | 2500 | 250 | USD | CC30 | M02 | 1000 |
| R06 | S4A | 1000 | 8102/002 | 20260706 | C | 500 | 0 | USD | CC30 | M02 | 500 |
| R07 | S4B | 1000 | 8101/001 | 20260707 | D | 10000 | 0 | VND | CC20 | M01 | 2000 |
| R08 | S4A | 1000 | 8103/001 | 20260630 | D | 33000 | 3000 | VND | CC10 | M01 | 3000 |
| R09 | S4A | 1000 | 8104/001 | 20260230 | D | 1000 | 0 | VND | CC10 | M01 | 1000 |
| R10 | S4A | 1000 | 8105/001 | 20260701 | D | 1000 | 1200 | VND | CC10 | M01 | 1000 |
| R11 | S4A | 1000 | 8106/001 | 20260701 | D | 1000 | 0 | EUR | CC10 | M01 | 1000 |
| R12 | S4A | 1000 | 8107/001 | 20260701 | D | 1000 | 0 | VND | CC99 | M01 | 1000 |
| R13 | S4A | 1000 | Number(8108)/001 | 20260701 | D | 1000 | 0 | VND | CC10 | M01 | 1000 |
| R14 | S4A | 1000 | 8109/001 | 20260701 | D | 1000 | 0 | VND | CC10 | M01 | "1.5" |

Không tính tiền các dòng lỗi vào target expected. Cũng không cộng tiền nguồn của dòng lỗi vào “tổng bị mất” mà bỏ qua lý do: R10 có hợp đồng amount không hợp lệ nên chưa có net nghiệp vụ được chấp nhận. Báo riêng disposition và trường sai thay vì áp công thức cho mọi thứ rồi cộng.

### 6.3. Expected độc lập theo dòng

Bảng sau được đặc tả trước oracle. `period` viết gọn cho calendarMonth. Mỗi target còn giữ đủ K, scenario ACTUAL, postingDay, magnitude gốc, material, gram gốc và unit KG theo hợp đồng; bảng rút gọn này chỉ để người học tính tay.

| ID | disposition | department | period | amountMinor | qtyMilliKg | Lý do nếu lỗi |
|---|---|---|---|---:|---:|---|
| R01 | ACCEPT | NEW | 202607 | 90000 | 2500 | — |
| R02 | ACCEPT | NEW | 202607 | -20000 | -1000 | — |
| R03 | ACCEPT | OPS | 202607 | 0 | 0 | — |
| R04 | ACCEPT | WEST | 202607 | 10000 | 5000 | — |
| R05 | ACCEPT | INT | 202607 | 2250 | 1000 | — |
| R06 | ACCEPT | INT | 202607 | -500 | -500 | — |
| R07 | ACCEPT | EXT | 202607 | 10000 | 2000 | — |
| R08 | ACCEPT | NEW | 202606 | 30000 | 3000 | — |
| R09 | REJECT | — | — | — | — | E_DATE |
| R10 | REJECT | — | — | — | — | E_AMOUNT |
| R11 | REJECT | — | — | — | — | E_CURRENCY |
| R12 | REJECT | — | — | — | — | E_LOOKUP |
| R13 | REJECT | — | — | — | — | E_KEY |
| R14 | REJECT | — | — | — | — | E_QUANTITY |

R08 có period 202606 nhưng department NEW. Không “sửa cho đồng nhất” thành OLD: period lấy từ postingDay, department tra ở ngày đọc hằng 20260701. Nếu hai trường buộc cùng thời điểm theo yêu cầu khác, phải đổi hợp đồng và expected có phiên bản, không đổi riêng kết quả của R08.

### 6.4. Các số kiểm soát phải khớp đồng thời

| Nhóm tiền | Count | Sum minor | Cách đọc trong lab |
|---|---:|---:|---|
| VND | 6 | 120000 | 120000 đồng |
| USD | 2 | 1750 | 17,50 USD |

VND = 90000 - 20000 + 0 + 10000 + 10000 + 30000 = 120000. USD = 2250 - 500 = 1750 cent. Không tạo tổng 121750 vì không có đơn vị chung.

| department/currency | Count | Sum minor |
|---|---:|---:|
| NEW/VND | 3 | 100000 |
| OPS/VND | 1 | 0 |
| WEST/VND | 1 | 10000 |
| EXT/VND | 1 | 10000 |
| INT/USD | 2 | 1750 |

| material/unit | Count | Sum milli-KG | Lượng có dấu |
|---|---:|---:|---|
| M01/KG | 6 | 11500 | 11,5 KG |
| M02/KG | 2 | 500 | 0,5 KG |

Một tổng lượng theo KG của cả hai material chưa phải yêu cầu báo cáo của bài. Giữ nhóm material để không biến hai đối tượng đo khác nhau thành cùng một chỉ tiêu tùy ý. Một lỗi quy đổi có thể giữ tiền đúng; vì thế tiền không thay thế kiểm quantity/unit.

## 7. Oracle xác định, chỉ xử lý mảng trong bộ nhớ

Mã dưới đây diễn đạt hợp đồng riêng của bài. Nó không dùng SDK SAP, không có file hay network I/O và không sinh câu lệnh cấu hình. Các expected target được khai báo bằng literal độc lập với hàm `transform`; chúng không được tạo bằng cách gọi lại hàm đang kiểm.

`E_CONTRACT` và `E_REFERENCE` là lỗi toàn gói cấu hình/tham chiếu lab. `E_DUPLICATE_KEY` là lỗi toàn target candidate, không phải chính sách tự dedup. Các lỗi dòng được thu vào danh sách reject. Không có mutation dữ liệu nguồn hoặc REF-01. Không có khẳng định transaction, concurrency hoặc độ bền của SAP từ tính chất thuần bộ nhớ này.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (x, label) => { assert.ok(x, label); checks++; };
const eq = (a, b, label) => { assert.deepEqual(a, b, label); checks++; };
const clone = x => structuredClone(x);
const json = x => JSON.stringify(x);
const fail = code => { throw new Error(code); };
const isText = x => typeof x === "string";
const dense = (a, n) => Array.isArray(a) && a.length === n &&
  Array.from({length:n}, (_, i) => i).every(i =>
    Object.prototype.hasOwnProperty.call(a, i));
const validDay = x => {
  if (!isText(x) || !/^\d{8}$/.test(x)) return false;
  const y = +x.slice(0,4), m = +x.slice(4,6), d = +x.slice(6,8);
  if (y < 2000 || y > 2099 || m < 1 || m > 12) return false;
  const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
  const days = [31, leap ? 29 : 28,31,30,31,30,31,31,30,31,30,31];
  return d >= 1 && d <= days[m-1];
};
const keyOK = k => dense(k,7) && k.every(isText) &&
  /^S4[AB]$/.test(k[0]) && /^\d{3}$/.test(k[1]) &&
  /^\d{4}$/.test(k[2]) && /^\d{4}$/.test(k[3]) &&
  /^\d{4}$/.test(k[4]) && /^\d{3}$/.test(k[5]) && k[6] === "0L";
const row = (id, doc, item, day, dc, gross, discount, cur, cc, mat, grams,
             source="S4A", company="1000") =>
  ({id,key:[source,"100",company,"2026",doc,item,"0L"],
    postingDay:day,dc,gross,discount,currency:cur,costCenter:cc,
    material:mat,qtyGrams:grams});
const raw = [
  row("R01","8100","001","20260701","D",100000,10000,"VND","CC10","M01",2500),
  row("R02","8100","002","20260702","C",20000,0,"VND","CC10","M01",1000),
  row("R03","8101","001","20260703","D",0,0,"VND","CC20","M01",0),
  row("R04","8100","001","20260704","D",12000,2000,"VND","CC10","M01",5000,"S4A","2000"),
  row("R05","8102","001","20260705","D",2500,250,"USD","CC30","M02",1000),
  row("R06","8102","002","20260706","C",500,0,"USD","CC30","M02",500),
  row("R07","8101","001","20260707","D",10000,0,"VND","CC20","M01",2000,"S4B"),
  row("R08","8103","001","20260630","D",33000,3000,"VND","CC10","M01",3000),
  row("R09","8104","001","20260230","D",1000,0,"VND","CC10","M01",1000),
  row("R10","8105","001","20260701","D",1000,1200,"VND","CC10","M01",1000),
  row("R11","8106","001","20260701","D",1000,0,"EUR","CC10","M01",1000),
  row("R12","8107","001","20260701","D",1000,0,"VND","CC99","M01",1000),
  row("R13",8108,"001","20260701","D",1000,0,"VND","CC10","M01",1000),
  row("R14","8109","001","20260701","D",1000,0,"VND","CC10","M01","1.5")
];
const reference = [
  ["S4A","100","1000","CC10","20260101","20260630","OLD"],
  ["S4A","100","1000","CC10","20260701","20261231","NEW"],
  ["S4A","100","1000","CC20","20260101","20261231","OPS"],
  ["S4A","100","2000","CC10","20260101","20261231","WEST"],
  ["S4A","100","1000","CC30","20260101","20261231","INT"],
  ["S4B","100","1000","CC20","20260101","20261231","EXT"]
];
const contract = {version:"RULE-LAB-v1",readDay:"20260701",scenario:"ACTUAL"};
function validateContract(c, refs) {
  if (!c || c.version !== "RULE-LAB-v1" || c.readDay !== "20260701" ||
      c.scenario !== "ACTUAL") fail("E_CONTRACT");
  if (!Array.isArray(refs)) fail("E_REFERENCE");
  for (const r of refs) {
    if (!dense(r,7) || !r.every(isText) || !validDay(r[4]) ||
        !validDay(r[5]) || r[4] > r[5] || !r[6]) fail("E_REFERENCE");
  }
  for (let i=0;i<refs.length;i++) for (let j=i+1;j<refs.length;j++) {
    const a=refs[i], b=refs[j];
    if (json(a.slice(0,4))===json(b.slice(0,4)) &&
        a[4] <= b[5] && b[4] <= a[5]) fail("E_REFERENCE");
  }
}
function transform(r, c, refs) {
  if (!keyOK(r.key)) fail("E_KEY");
  if (r.key[1]!=="100" || !["1000","2000"].includes(r.key[2]) ||
      r.key[3]!=="2026") fail("E_SCOPE");
  if (!validDay(r.postingDay) || !r.postingDay.startsWith(r.key[3])) fail("E_DATE");
  if (!isText(r.dc) || !["D","C"].includes(r.dc)) fail("E_DC");
  if (![r.gross,r.discount].every(x=>Number.isSafeInteger(x) && x>=0) ||
      r.discount > r.gross) fail("E_AMOUNT");
  if (!isText(r.currency) || !["VND","USD"].includes(r.currency)) fail("E_CURRENCY");
  if (!isText(r.material) || !["M01","M02"].includes(r.material) ||
      !Number.isSafeInteger(r.qtyGrams) || r.qtyGrams<0) fail("E_QUANTITY");
  if (!isText(r.costCenter) || !/^CC\d{2}$/.test(r.costCenter)) fail("E_LOOKUP");
  const rk=[r.key[0],r.key[1],r.key[2],r.costCenter];
  const found=refs.filter(x=>json(x.slice(0,4))===json(rk) &&
    x[4]<=c.readDay && c.readDay<=x[5]);
  if (found.length!==1) fail("E_LOOKUP");
  const sign=r.dc==="D" ? 1n : -1n;
  return {id:r.id,key:r.key.slice(),postingDay:r.postingDay,
    calendarMonth:r.postingDay.slice(0,6),scenario:c.scenario,
    department:found[0][6],currency:r.currency,
    grossMinor:String(r.gross),discountMinor:String(r.discount),
    amountMinor:String(sign*(BigInt(r.gross)-BigInt(r.discount))),
    material:r.material,sourceGrams:String(r.qtyGrams),
    qtyMilliKg:String(sign*BigInt(r.qtyGrams)),unit:"KG"};
}
function run(input, c=contract, refs=reference) {
  validateContract(c,refs);
  if (!Array.isArray(input)) fail("E_INPUT");
  const accepted=[], rejected=[], ids=new Set(), keys=new Set();
  for (const r of input) {
    if (!r || !isText(r.id) || !/^R\d{2}$/.test(r.id) || ids.has(r.id)) fail("E_INPUT");
    ids.add(r.id);
    let out;
    try { out=transform(r,c,refs); }
    catch(e) { rejected.push([r.id,e.message]); continue; }
    const k=json(out.key);
    if (keys.has(k)) fail("E_DUPLICATE_KEY");
    keys.add(k); accepted.push(out);
  }
  return {accepted,rejected};
}
// Literal expected: không gọi transform hoặc đọc raw để dựng kết quả.
const expected = [
 {id:"R01",key:["S4A","100","1000","2026","8100","001","0L"],postingDay:"20260701",calendarMonth:"202607",scenario:"ACTUAL",department:"NEW",currency:"VND",grossMinor:"100000",discountMinor:"10000",amountMinor:"90000",material:"M01",sourceGrams:"2500",qtyMilliKg:"2500",unit:"KG"},
 {id:"R02",key:["S4A","100","1000","2026","8100","002","0L"],postingDay:"20260702",calendarMonth:"202607",scenario:"ACTUAL",department:"NEW",currency:"VND",grossMinor:"20000",discountMinor:"0",amountMinor:"-20000",material:"M01",sourceGrams:"1000",qtyMilliKg:"-1000",unit:"KG"},
 {id:"R03",key:["S4A","100","1000","2026","8101","001","0L"],postingDay:"20260703",calendarMonth:"202607",scenario:"ACTUAL",department:"OPS",currency:"VND",grossMinor:"0",discountMinor:"0",amountMinor:"0",material:"M01",sourceGrams:"0",qtyMilliKg:"0",unit:"KG"},
 {id:"R04",key:["S4A","100","2000","2026","8100","001","0L"],postingDay:"20260704",calendarMonth:"202607",scenario:"ACTUAL",department:"WEST",currency:"VND",grossMinor:"12000",discountMinor:"2000",amountMinor:"10000",material:"M01",sourceGrams:"5000",qtyMilliKg:"5000",unit:"KG"},
 {id:"R05",key:["S4A","100","1000","2026","8102","001","0L"],postingDay:"20260705",calendarMonth:"202607",scenario:"ACTUAL",department:"INT",currency:"USD",grossMinor:"2500",discountMinor:"250",amountMinor:"2250",material:"M02",sourceGrams:"1000",qtyMilliKg:"1000",unit:"KG"},
 {id:"R06",key:["S4A","100","1000","2026","8102","002","0L"],postingDay:"20260706",calendarMonth:"202607",scenario:"ACTUAL",department:"INT",currency:"USD",grossMinor:"500",discountMinor:"0",amountMinor:"-500",material:"M02",sourceGrams:"500",qtyMilliKg:"-500",unit:"KG"},
 {id:"R07",key:["S4B","100","1000","2026","8101","001","0L"],postingDay:"20260707",calendarMonth:"202607",scenario:"ACTUAL",department:"EXT",currency:"VND",grossMinor:"10000",discountMinor:"0",amountMinor:"10000",material:"M01",sourceGrams:"2000",qtyMilliKg:"2000",unit:"KG"},
 {id:"R08",key:["S4A","100","1000","2026","8103","001","0L"],postingDay:"20260630",calendarMonth:"202606",scenario:"ACTUAL",department:"NEW",currency:"VND",grossMinor:"33000",discountMinor:"3000",amountMinor:"30000",material:"M01",sourceGrams:"3000",qtyMilliKg:"3000",unit:"KG"}
];
const expectedErrors=[["R09","E_DATE"],["R10","E_AMOUNT"],["R11","E_CURRENCY"],
  ["R12","E_LOOKUP"],["R13","E_KEY"],["R14","E_QUANTITY"]];
function buckets(rows, keyFn, valueField) {
  const b=new Map();
  for(const r of rows) {
    const k=keyFn(r), v=b.get(k)||{count:0,sum:0n};
    v.count++; v.sum+=BigInt(r[valueField]); b.set(k,v);
  }
  return [...b].sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>[k,v.count,String(v.sum)]);
}
function compare(candidate) {
  const names=new Set(), keys=new Set();
  for(const r of candidate) {
    if(names.has(r.id)||keys.has(json(r.key))) return false;
    names.add(r.id); keys.add(json(r.key));
  }
  const a=[...candidate].sort((a,b)=>a.id.localeCompare(b.id));
  return json(a)===json(expected);
}
const before=json([raw,reference,contract]);
const result=run(raw);
eq(result.accepted,expected,"full independent payloads");
eq(result.rejected,expectedErrors,"six exact dispositions");
eq(result.accepted.length,8,"accepted count");
eq(result.rejected.length,6,"rejected count");
eq(new Set(result.accepted.map(x=>json(x.key))).size,8,"unique K");
eq(buckets(result.accepted,x=>x.currency,"amountMinor"),
  [["USD",2,"1750"],["VND",6,"120000"]],"currency controls");
eq(buckets(result.accepted,x=>x.department+"/"+x.currency,"amountMinor"),
  [["EXT/VND",1,"10000"],["INT/USD",2,"1750"],["NEW/VND",3,"100000"],
   ["OPS/VND",1,"0"],["WEST/VND",1,"10000"]],"department controls");
eq(buckets(result.accepted,x=>x.material+"/"+x.unit,"qtyMilliKg"),
  [["M01/KG",6,"11500"],["M02/KG",2,"500"]],"quantity controls");
eq(json([raw,reference,contract]),before,"original inputs immutable");
ok(compare(result.accepted),"candidate exact");
let c=clone(expected); c[0].amountMinor="90100";c[1].amountMinor="-20100";
eq(buckets(c,x=>x.currency,"amountMinor"),buckets(expected,x=>x.currency,"amountMinor"),"offset money unchanged");
eq(buckets(c,x=>x.department+"/"+x.currency,"amountMinor"),buckets(expected,x=>x.department+"/"+x.currency,"amountMinor"),"offset group unchanged");
ok(!compare(c),"offset full diff");
c=clone(expected).filter(x=>x.id!=="R03");
eq(buckets(c,x=>x.currency,"amountMinor").map(x=>[x[0],x[2]]),
  [["USD","1750"],["VND","120000"]],"zero removal money unchanged");
ok(!compare(c),"zero missing");
c=clone(expected);c[7].department="OLD";ok(!compare(c),"wrong lookup date");
c=clone(expected);c[3].key[2]="1000";ok(!compare(c),"namespace collision");
c=clone(expected);c[4].currency="VND";ok(!compare(c),"constant currency wrong");
c=clone(expected);c[0].qtyMilliKg="2500000";ok(!compare(c),"unit label not conversion");
c=clone(expected);c.push(clone(c[2]));ok(!compare(c),"duplicate zero");
c=clone(expected);c[0].scenario="PLAN";ok(!compare(c),"scenario wrong");
function badRow(label, change, code) {
  const r=clone(raw[0]);change(r);const prior=json(r);
  eq(run([r]).rejected,[["R01",code]],label);
  eq(json(r),prior,label+" immutable");
}
badRow("array currency",r=>r.currency=["VND"],"E_CURRENCY");
badRow("boxed currency",r=>r.currency=new String("VND"),"E_CURRENCY");
badRow("sparse K",r=>delete r.key[3],"E_KEY");
badRow("number client",r=>r.key[1]=100,"E_KEY");
badRow("wrong scope",r=>r.key[1]="200","E_SCOPE");
badRow("string gross",r=>r.gross="100000","E_AMOUNT");
badRow("unsafe gross",r=>r.gross=Number.MAX_SAFE_INTEGER+1,"E_AMOUNT");
badRow("negative gross",r=>r.gross=-1,"E_AMOUNT");
badRow("unknown D/C",r=>r.dc="X","E_DC");
badRow("negative quantity",r=>r.qtyGrams=-1,"E_QUANTITY");
badRow("missing material",r=>delete r.material,"E_QUANTITY");
badRow("invalid leap day",r=>r.postingDay="20260229","E_DATE");
badRow("wrong year",r=>r.postingDay="20250701","E_DATE");
badRow("missing reference",r=>r.costCenter="CC99","E_LOOKUP");
function badBatch(label, action, code) {
  let got;try { action(); }catch(e){got=e.message;}
  eq(got,code,label);
}
let refs=clone(reference);refs.push(clone(refs[1]));
badBatch("duplicate reference",()=>run(raw,contract,refs),"E_REFERENCE");
refs=clone(reference);refs[0][5]="20260701";
badBatch("overlapping reference",()=>run(raw,contract,refs),"E_REFERENCE");
refs=clone(reference);refs[1][4]="20261231";refs[1][5]="20260101";
badBatch("reversed reference",()=>run(raw,contract,refs),"E_REFERENCE");
const wrong={...contract,readDay:"20260630"};
badBatch("changed read policy",()=>run(raw,wrong),"E_CONTRACT");
badBatch("changed scenario",()=>run(raw,{...contract,scenario:"PLAN"}),"E_CONTRACT");
const dup=clone(raw[0]);dup.id="R15";
const rawPrior=json(raw);
badBatch("duplicate target K",()=>run([...raw,dup]),"E_DUPLICATE_KEY");
eq(json(raw),rawPrior,"failed batch inputs unchanged");
badBatch("duplicate source ID",()=>run([...raw,clone(raw[0])]),"E_INPUT");
eq(run(raw).accepted,expected,"deterministic repeated transform");
eq(json([raw,reference,contract]),before,"all source evidence still unchanged");
console.log(`PASS ${checks} checks; 14 inputs / 8 accepted / 6 rejected; `+
  `VND120000 / USD1750 cent; M01 11500 / M02 500 milli-KG`);
```

Chạy lại `run(raw)` chỉ tính lại cùng một ảnh đích logic. Không có thao tác ghi vào kho nên không thể suy từ đó rằng nạp lại request thật sẽ không tăng tiền. Bài này kiểm tính xác định của phép biến đổi; idempotency end-to-end còn phụ thuộc nguồn, request, mode và cập nhật đích.

## 8. Đọc kết quả như một hồ sơ, không như một dòng PASS

### 8.1. Phương trình disposition

Có 14 input ID, tách thành 8 accepted và 6 rejected theo đúng bảng. Không có dòng filtered vì lab không định nghĩa bộ lọc nghiệp vụ. Nếu một ứng viên trả 8 accepted nhưng chỉ 5 rejected, một input đã mất đường giải trình. Nếu trả 9 accepted bằng cách gán department mặc định cho R12, nó đã đổi chính sách chứ không cải thiện kết quả.

Tổng nguồn không phải số chuẩn duy nhất vì nguồn chứa dòng lỗi có chủ ý. Bằng chứng quan trọng là bảng ID → accepted payload hoặc mã lỗi. Đối chiếu chỉ bằng accepted count không phân biệt R03 bị mất rồi R12 được thêm vào nhầm.

### 8.2. Dấu và quy đổi phải đi cùng trường gốc

R02 có magnitude net 20000 và dc C nên target amount=-20000; lượng 1000 gram cũng thành -1000 milli-KG. R06 có -500 cent và -500 milli-KG. Nếu chỉ áp C cho tiền mà không áp cho lượng, báo cáo tiền có thể khớp nhưng lượng M02 thành 1500 thay vì 500. Đây là lỗi hợp đồng, không phải sai làm tròn.

Giữ grossMinor và discountMinor giúp người rà soát xác minh net. Chỉ giữ net không đủ chỉ ra người triển khai đã dùng gross 100000 hay bỏ qua discount 10000 ở R01. Ngược lại, giữ trường gốc không tự làm target an toàn để chia sẻ; khi dùng dữ liệu thật vẫn phải đúng phạm vi cần thiết và quyền người đọc.

### 8.3. Ngày đọc lookup phải xuất hiện trong evidence

REF-01 cùng ngày đọc 20260701 cho CC10/company 1000 là NEW. Thay ngày đọc thành 20260630 sẽ đổi R01/R02/R08 sang OLD nhưng không đổi tổng currency. Vì vậy, kiểm tiền không xác minh được chính sách thời gian.

Oracle chặn thay đổi đó bằng E_CONTRACT trước khi tính. Trong một yêu cầu hợp lệ khác, có thể cần phiên bản RULE-LAB-v2 với ngày đọc mới và expected mới. Không lén đổi constant để làm một ảnh báo cáo giống dữ liệu người gửi đang có.

### 8.4. Các phản chứng quan trọng

| Ứng viên sai | Tiền theo currency | Count | Điều phát hiện lỗi |
|---|---|---|---|
| R01+100, R02−100 | Vẫn đúng | Vẫn 8 | Full payload; ngay cả NEW/VND cũng vẫn đúng |
| Bỏ R03 zero | Vẫn đúng | Còn 7 | Tập K, ID và count; OPS/VND mất |
| Gán R08 department OLD | Vẫn đúng | Vẫn 8 | Ngày đọc/lookup và nhóm department |
| Đổi company R04 thành 1000 | Vẫn đúng | Có thể vẫn 8 | K trùng R01, namespace và full diff |
| Đổi USD sang VND bằng constant | Sai đơn vị | Vẫn 8 | Currency reference, không chỉ amount literal |
| Đổi nhãn gram thành KG mà không quy đổi | Tiền đúng | Vẫn 8 | Quantity/material/unit và thang đo |
| Thêm bản sao R03 zero | Vẫn đúng | Thành 9 | Uniqueness; không dùng SUM để giấu duplicate |

Các hàng này là những ca độc lập. Không cộng dồn các sai lệch để tạo một con số “tổng lỗi”. Bản chất của mỗi phép thử là chứng minh một kiểm soát có khả năng bác bỏ một ứng viên sai cụ thể.

## 9. Khi standard rule chưa đủ rõ

### 9.1. Không chọn routine chỉ vì chưa mô tả dữ kiện

Nếu không xác định được ngày lookup, viết routine không giải quyết thiếu yêu cầu. Nếu không biết tiền nguồn đã có dấu chưa, một biểu thức IF càng dễ nhân dấu hai lần. Nếu lookup có nhiều dòng, chọn MAX department không biến mơ hồ thành đúng.

Quyết định hợp lý của bài là HOLD đối với thông tin chưa đủ; chỉ đánh giá nhu cầu mở rộng sau khi có input, output, ca ngoại lệ và bằng chứng chức năng chuẩn không đáp ứng yêu cầu đã chốt. “Có thể code được” không phải lý do bỏ qua một chức năng có mô tả và đường hỗ trợ rõ.

### 9.2. Phân biệt lỗi rule với lỗi dữ liệu tham chiếu

R12 thiếu CC99 là E_LOOKUP trong dữ liệu dòng. REF-01 có hai khoảng hiệu lực chồng nhau là E_REFERENCE của gói tham chiếu. Hai vấn đề không nên được sửa bằng cùng một default. Lỗi tham chiếu có thể ảnh hưởng mọi dòng cùng K, nên oracle từ chối toàn gói reference trước khi tạo kết quả.

Điều đó không khẳng định runtime SAP phải dừng cùng cấp độ. Nó chỉ làm rõ yêu cầu cần đem ra thiết kế cơ chế error handling có phép. Nếu thực tế muốn tiếp tục phần đúng, cần chỉ ra phần nào, expected nào, người chịu trách nhiệm và điều kiện chưa đủ để phát hành báo cáo hoàn chỉnh.

### 9.3. Không biến Initial thành “giữ nguyên giá trị cũ”

Trong một mô hình cập nhật, điền giá trị khởi tạo, không cập nhật trường, loại record và giữ giá trị cũ là bốn ý định khác nhau. RULE-LAB-v1 không cần chọn giữa chúng vì chỉ tạo target candidate mới. Khi yêu cầu chuyển sang cập nhật hiện trạng, phải mô tả lại quyết định ở từng trường và từng mode, thay vì lấy NULL, blank hoặc zero thay cho từ “không đổi”.

Một ví dụ độc lập: chứng từ đang có department NEW, nguồn thiếu department trong lần sau. Chọn gán blank để “không có rule” có thể khác hoàn toàn việc giữ NEW hoặc giữ lỗi. Không thể giải bằng cách nhìn một tổng tiền. Bài không chạy bất kỳ ví dụ cập nhật thật nào và không đề nghị thay cấu hình target.

### 9.4. Đừng dùng cùng quy tắc cho các ảnh delta chưa xác minh

Fixture dùng snapshot dòng chứng từ với magnitude và chỉ báo D/C. Nó không khẳng định các field nguồn SAP luôn có cấu trúc đó. Nếu nguồn cung cấp recordmode với dấu contribution, áp thêm sign D/C như lab có thể sai. Nếu nguồn là additive, công thức net trên magnitude snapshot không chứng minh cộng dồn đúng.

Trước khi tái sử dụng đặc tả phải có hợp đồng provider/mode, trước–sau, xóa, ordering và mapping recordmode được xác nhận. Chưa có bằng chứng thì ghi chưa xác minh, không bịa một mã recordmode chung cho mọi DataSource hoặc aDSO.

## 10. Sản phẩm mẫu: hồ sơ lựa chọn quy tắc RULE-LAB-v1

### 10.1. Bối cảnh và quyết định bàn giao

Một nhóm phân tích cần đặc tả chuyển snapshot chứng từ tổng hợp thành candidate phục vụ báo cáo net theo department. Đầu vào là đủ 14 ID ở mục 6.2, REF-01 sáu dòng và contract có ngày đọc 20260701; không có metadata SAP thật. Nhóm chỉ được kết luận trên artifact lab, không chuyển quyết định đó thành thao tác cấu hình. Tám target expected ở mục 6.3 cùng literal đầy đủ trong oracle là sản phẩm chi tiết của hồ sơ, không phải một tổng đầu ra tự suy từ candidate.

| Thành phần hồ sơ | Quyết định RULE-LAB-v1 | Bằng chứng/điều kiện bàn giao |
|---|---|---|
| Danh tính | Giữ đủ bảy phần K bằng chuỗi; một group logic, một output cho mỗi accepted | Tám K duy nhất, source/company không mất sau mapping |
| Giá trị tiền | Net magnitude bằng gross trừ discount; D/C áp một lần | R01=90000, R02=-20000; giữ magnitude gốc để đối chiếu |
| Thời gian | calendarMonth theo postingDay; lookup department theo readDay cố định | R08 vẫn 202606/NEW; đủ namespace và đúng một khoảng hiệu lực |
| Đơn vị lượng | Giữ sourceGrams, tạo lượng có dấu milli-KG và unit KG | M01/KG=11500, M02/KG=500; chưa xác nhận conversion type thật |
| Disposition | Tám ACCEPT, sáu REJECT đúng mã; không có FILTERED | Mỗi R01–R14 có một đường giải trình, không ép default R11/R12 |
| Kết luận | PASS_LOGIC_FIXTURE cho kết quả đã đặc tả; HOLD phạm vi còn reject | Không nghiệm thu đầy đủ dữ liệu nguồn hoặc năng lực runtime SAP |

### 10.2. Bộ artifact và kết luận đầu-cuối

Một hồ sơ học tập phù hợp cần giữ các artifact có liên hệ, không chỉ ảnh màn hình nối trường:

1. **Rule contract:** RULE-LAB-v1 và quyết định namespace, dấu, time policy, constant, unit, disposition.
2. **Source manifest:** đủ R01–R14, mỗi ID một dòng, giữ original values và K.
3. **Reference manifest:** REF-01 sáu dòng, khoảng hiệu lực và ngày đọc hằng.
4. **Expected manifest:** tám target payload đầy đủ và sáu lý do reject, không lấy từ hàm cần kiểm.
5. **Result and diff:** candidate được so theo K/ID/payload; count và tổng nhóm đi kèm, không thay thế diff.
6. **Applicability record:** các mục release, runtime, metadata, standard rule/function names và quyền thật còn chưa xác minh.
7. **Limitations:** không có SAP load, activation, DTP error stack, benchmark hoặc kiểm tra authorization thật.

Mẫu kết luận ngắn cho dữ liệu trong bài:

```text
Contract RULE-LAB-v1; reference REF-01; read day 20260701.
14 input IDs: 8 ACCEPT, 6 REJECT đúng mã đã kê.
8 target K duy nhất; toàn bộ payload khớp expected độc lập.
Tiền: 6 dòng VND/120000; 2 dòng USD/1750 cent.
Department/currency: NEW 100000, OPS 0, WEST 10000, EXT 10000 VND; INT 1750 USD-cent.
Lượng: M01/KG 6 dòng/11500 milli; M02/KG 2 dòng/500 milli.
Không có filter; R03 zero vẫn tồn tại, R08 period 202606/department NEW.
Oracle chỉ kiểm logic fixture; SAP release/runtime/quyền/load/activation chưa xác minh.
PASS logic kết quả đã đặc tả; HOLD phát hành phạm vi đầy đủ vì còn 6 REJECT.
```

Không gọi kết luận này là biên bản nghiệm thu một hệ thống SAP thật. Nó là hồ sơ đủ rõ để người khác rà lại yêu cầu trước khi có một công việc triển khai hoặc kiểm chứng được phép riêng.

### 10.3. Vì sao thiết kế như vậy?

1. **Chọn rule theo ý định, không theo độ ngắn của công thức.** Direct giữ mã, Constant diễn đạt sự thật của batch, Formula tính net, Lookup dùng tham chiếu có thời gian; một hàm net đúng không chứng minh mọi thành phần khác đúng.
2. **Giữ hai vai trò ngày độc lập.** R08 cho thấy tháng chứng từ và ngày tra thuộc tính không buộc trùng nhau; ghi readDay/reference version để người khác tái tính được, thay vì nhận kết quả thay đổi theo ngày chạy.
3. **Giữ magnitude và đơn vị gốc bên cạnh kết quả.** Có thể xác minh discount, dấu và thang quantity, tránh một cột net đúng che số gốc sai hoặc một nhãn KG che sai hệ số 1000.
4. **Đặt expected và multiplicity ngoài hàm transform.** Literal độc lập phát hiện R01/R02 sai bù trừ, còn uniqueness và count bắt mất/trùng R03 zero; kiểm SUM không bao trùm cả hai loại lỗi.
5. **Tách cổng logic khỏi tính đầy đủ và applicability.** Tám accepted đúng không chữa sáu reject; các rule ứng viên chưa là chứng cứ ABAP/HANA hỗ trợ trên một release thật. Giữ HOLD để phần thiếu không bị biến thành tuyên bố đã đạt.

### 10.4. Ngoại lệ và tiêu chí nghiệm thu

Nếu REF-01 thêm khoảng CC10 chồng nhau, kết luận E_REFERENCE toàn gói lab, không chọn first/last và không dùng NEW mặc định. Nếu R12 vẫn thiếu CC99, giữ E_LOOKUP với ID gốc; sửa tham chiếu hoặc chính sách trong một phiên bản được phép khác rồi lập expected mới, không ghi ở đây rằng đã sửa master. Nếu đề xuất group phụ cho vai trò mới, đánh giá lại grain/K/measure/multiplicity trước khi so tổng; không chia đôi net để che việc nhân dòng.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Đủ R01–R14, REF-01 và contract v1 | Kiểm các disposition và target candidate | 14=8 ACCEPT+6 REJECT, không có FILTERED, mọi ID/lý do khớp literal |
| AC2 | Tám target chuẩn | So K và mọi payload trước khi cộng nhóm | Tám K duy nhất; R03 zero còn, R04 namespace riêng, R08=202606/NEW |
| AC3 | Net có dấu và gram gốc | Đối chiếu độc lập bucket tiền/lượng | VND6/120000, USD2/1750 cent; M01/KG6/11500, M02/KG2/500 milli; không cộng chéo currency/material |
| AC4 | Candidate R01+100/R02−100 | So từng payload và các chỉ số tổng | Tiền/count/NEW vẫn khớp nhưng hai payload lệch nên FAIL, không sửa expected |
| AC5 | Reference chồng hiệu lực hoặc contract đổi readDay | Kiểm cổng reference/contract | E_REFERENCE hoặc E_CONTRACT trước khi chấp nhận kết quả; source/reference/contract đầu vào bất biến |
| AC6 | Oracle fixture PASS, sáu REJECT và chưa có SAP evidence | Viết kết luận bàn giao | PASS_LOGIC_FIXTURE, HOLD phạm vi đầy đủ; release/runtime/quyền/load/activation chưa xác minh, không phát hành thật |

## Lỗi thường gặp và cách sửa

| Lối làm sai | Hậu quả có thể nhìn thấy trong lab | Cách sửa ở hồ sơ |
|---|---|---|
| Dùng tên trường thay nghĩa | Bỏ discount, R01 thành 100000 | Ghi input/rule/output và magnitude gốc |
| Gán constant currency theo đa số | USD bị đổi nhãn thành VND | Giữ currency theo dòng, kiểm cặp amount/currency |
| Dùng ngày chạy thay ngày đã chốt | Department đổi theo hôm chạy | Ghi time policy, reference version và expected |
| Lookup chỉ bằng costCenter | CC10/CC20 ghép nhầm namespace | Ánh xạ đủ source/client/company/CC |
| Đổi nhãn đơn vị mà không đổi số | R01 thành 2500 KG thay 2,5 KG | Giữ ratio và target scale, đối chiếu lượng |
| Cộng tất cả tiền để dễ kiểm | 121750 không có currency chung | Bucket theo currency và nhóm liên quan |
| Chỉ kiểm count/tổng | Offset R01/R02 vẫn qua | So từng K và mọi payload đã đặc tả |
| Bỏ zero vì không ảnh hưởng tiền | R03 và nhóm OPS biến mất | Kiểm existence/uniqueness riêng với amount |
| Lấy routine thay quyết định chưa rõ | Logic phức tạp nhưng thiếu chính sách lỗi | HOLD requirement, không bịa default |
| Gọi PASS JS là hỗ trợ HANA | Che release/runtime chưa kiểm | Tách logic fixture khỏi applicability thật |

Đây không phải danh sách lỗi sản phẩm. Các lỗi là sai quyết định hoặc sai hiện thực hợp đồng bài tập, dùng để kiểm khả năng đọc và thiết kế rule có bằng chứng.

## Bài thực hành

### Bài 1. Chọn rule từ ý định nghiệp vụ

**Đầu vào:** hợp đồng mục 5 và R01. Chọn loại quyết định cho K, scenario, net, calendarMonth, department và quantity. Nêu vì sao không cần viết routine chỉ để thay một thiếu sót về ngày lookup.

**Đầu ra:** bảng sáu hàng gồm rule ứng viên, điều kiện hợp lệ, lỗi cần chặn và bằng chứng SAP còn thiếu. Không tạo đối tượng thật.

### Bài 2. Tính tám target trước oracle

**Đầu vào:** REF-01, ngày đọc 20260701 và R01–R08.

**Đầu ra:** amountMinor, qtyMilliKg, calendarMonth, department cho từng ID; hai bucket currency và hai bucket material/unit. Giữ zero và dấu âm, không quy đổi USD sang VND.

### Bài 3. Phân biệt posting day với read day

**Đầu vào:** R08 và hai dòng hiệu lực CC10/company1000. Một người muốn sửa department thành OLD vì postingDay=20260630.

**Đầu ra:** kết luận theo RULE-LAB-v1, số tiền có đổi không, và tối thiểu ba mục cần có nếu muốn đề xuất chính sách thời gian khác. Không sửa expected để chiều theo kết quả ứng viên.

### Bài 4. Phản bác default “an toàn”

**Đầu vào:** R11 có currency EUR và R12 có CC99; đề xuất ép R11 về VND và gán R12 department NEW.

**Đầu ra:** disposition đúng của mỗi ID, vì sao hai default không có bằng chứng, và chỗ cần tách lỗi dòng khỏi lỗi reference chồng hiệu lực. Không giả rằng EUR không được SAP hỗ trợ; hạn chế đó chỉ là phạm vi lab.

### Bài 5. Tổng đúng nhưng rule sai

**Đầu vào:** target expected; biến thể A tăng amount R01 thêm 100 và giảm amount R02 đi 100; biến thể B bỏ R03; biến thể C gán department R08 thành OLD. Các ca độc lập.

**Đầu ra:** count, tổng currency, nhóm department và kiểm soát bắt lỗi của từng ca. Cho biết vì sao một ca còn qua cả nhóm NEW/VND.

### Bài 6. Làm rõ conversion

**Đầu vào:** R01 có qty 2500 g và R06 có qty 500 g/dc C. Một người giữ giá trị 2500 và -500 nhưng gán unit KG, không ghi scale.

**Đầu ra:** giá trị KG đúng, milli-KG đúng, magnitude gốc cần giữ và điểm phải kiểm trên conversion type thật. Không đề xuất sửa dữ liệu đơn vị hoặc nạp setting vào SAP.

### Bài 7. Quyết định về batch và group

**Đầu vào:** R01 được nhận thêm với ID R15 nhưng cùng K; một đề xuất khác thêm một group cũng ghi cùng net vào cùng measure.

**Đầu ra:** phán quyết cho mỗi đề xuất; artifact nào phải thay nếu muốn hai role hợp lệ; vì sao SUM không thay uniqueness. Không cộng ví dụ group net 100 với fixture chính.

### Bài 8. Viết biên bản bàn giao ngắn

**Đầu vào:** toàn bộ kết quả fixture, không có metadata SAP thật.

**Đầu ra:** tối đa 12 dòng, gồm contract/reference/readDay, phân loại input, target K, payload, các bucket và ít nhất bốn lớp bằng chứng chưa kiểm. Phải phân biệt PASS logic với khả năng chạy ABAP/HANA, quyền và load thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho tám bài thực hành</summary>

**Bài 1.** Một bảng ứng viên đủ sáu hàng là:

| Trường/ý định | Rule ứng viên | Điều kiện hợp lệ và lỗi phải chặn | Evidence SAP còn thiếu |
|---|---|---|---|
| K | Direct Assignment | Đủ bảy chuỗi đúng namespace/miền; chặn E_KEY/E_SCOPE | Field/InfoObject và conversion/transfer logic liên quan |
| scenario | Constant ACTUAL | Cả batch chỉ ACTUAL; thay hằng bị E_CONTRACT | Ý nghĩa trường và selection của batch thật |
| net | Formula `(gross-discount)*sign` | Magnitude nguyên an toàn, discount≤gross, D/C hợp lệ; E_AMOUNT/E_DC | Hàm, kiểu, precision/scale và runtime |
| calendarMonth | Chức năng ngày chuẩn phù hợp | Ngày thật, năm trong scope; E_DATE | Hàm thời gian, kiểu đích; không tự coi là fiscal period |
| department | Lookup | Đủ namespace/CC/readDay, đúng một dòng hiệu lực; E_LOOKUP/E_REFERENCE | Lookup object/key mapping và read-time được hỗ trợ |
| quantity | Conversion chuẩn phù hợp | Gram magnitude và dấu đúng, output milli-KG; E_QUANTITY | Conversion type/reference, đơn vị, scale và release/runtime |

Viết routine không tạo ra ngày tra còn thiếu. Những rule trên là ứng viên để xác minh, không phải bằng chứng chúng đã được cấu hình hoặc chạy trong SAP.

**Bài 2.** Theo thứ tự amountMinor; qtyMilliKg; calendarMonth; department:

| ID | amountMinor | qtyMilliKg | calendarMonth | department |
|---|---:|---:|---|---|
| R01 | 90000 | 2500 | 202607 | NEW |
| R02 | -20000 | -1000 | 202607 | NEW |
| R03 | 0 | 0 | 202607 | OPS |
| R04 | 10000 | 5000 | 202607 | WEST |
| R05 | 2250 | 1000 | 202607 | INT |
| R06 | -500 | -500 | 202607 | INT |
| R07 | 10000 | 2000 | 202607 | EXT |
| R08 | 30000 | 3000 | 202606 | NEW |

VND có 6 dòng/120000; USD có 2 dòng/1750 cent. M01/KG có 6 dòng/11500 milli, M02/KG có 2 dòng/500 milli. Không có tổng currency chung.

**Bài 3.** NEW đúng theo readDay 20260701; amount vẫn 30000 VND, period vẫn 202606. Nếu đổi chính sách, cần yêu cầu báo cáo/ngày đọc được phê duyệt, phiên bản reference/contract và expected mới, cùng bằng chứng cách lookup tương ứng được hỗ trợ. Không sửa riêng R08 về OLD để làm đẹp một tổng nhóm.

**Bài 4.** R11 nhận E_CURRENCY vì ngoài phạm vi lab, R12 nhận E_LOOKUP vì không có reference đúng. Không có chứng cứ EUR=VND hoặc CC99 thuộc NEW. Reference có khoảng chồng nhau gây E_REFERENCE toàn gói, chứ không chọn first/last để thành công. Đây là yêu cầu oracle, không là khẳng định lỗi SAP thật.

**Bài 5.** A: vẫn 8 dòng, VND 120000/USD 1750 cent; NEW/VND vẫn 100000 vì bù trừ trong cùng nhóm, nhưng hai payload sai. B: còn 7 dòng, các tổng tiền vẫn vậy, OPS/VND mất; thiếu R03/K bị phát hiện. C: vẫn 8 dòng và tiền không đổi; NEW/VND còn 70000, OLD/VND thêm 30000; lookup/time policy/full payload bắt lỗi. Không gộp ba ca.

**Bài 6.** R01=2,5 KG=2500 milli-KG; R06=-0,5 KG=-500 milli-KG. Nếu chỉ ghi 2500 KG thì lệch 1000 lần. Giữ sourceGrams và quy ước scale, sign từ dc áp đúng một lần. Conversion thật cần object/type, reference/factor, đơn vị đầu/cuối, precision và release/runtime; khả năng đổi đơn vị không được suy từ mã JS.

**Bài 7.** ID mới không làm K thành mới: R15 trùng target K gây E_DUPLICATE_KEY. Group bổ sung chỉ hợp lệ khi đã đặc tả vai trò, grain/K, measure, expected multiplicity và cách đọc tổng; không chia số tiền để che việc nhân dòng. SUM không khôi phục danh tính của các record đã bị trộn.

**Bài 8.** Một đáp án đủ các phần có thể viết:

```text
Contract RULE-LAB-v1; reference REF-01; readDay 20260701.
14 input IDs = 8 ACCEPT + 6 REJECT, từng disposition đúng bảng.
8 K đích duy nhất; mọi payload khớp expected độc lập.
VND: 6 dòng/120000; USD: 2 dòng/1750 cent, không cộng chéo.
Department: NEW 100000, OPS 0, WEST 10000, EXT 10000 VND; INT 1750 USD-cent.
Quantity: M01/KG 6 dòng/11500 milli; M02/KG 2 dòng/500 milli.
R03 zero còn; R08 period 202606 nhưng department NEW theo ngày đọc đã chốt.
Offset trong NEW vẫn bị full diff phát hiện dù tổng nhóm khớp.
Release/SPS/BWMT và field metadata SAP: CHƯA XÁC MINH.
Rule/function support và runtime ABAP/HANA: CHƯA XÁC MINH.
Authorization, load/activation, hiệu năng và độ bền: NOT_EXECUTED.
Chỉ PASS logic trên dữ liệu tổng hợp; chưa nghiệm thu hệ thống thật.
```

Hồ sơ trên mô tả kết quả đúng theo fixture; quyết định phát hành đầy đủ vẫn HOLD vì còn sáu REJECT, không được âm thầm chỉ chọn tám dòng đúng. Không ghi đã kết nối hay đã chạy DTP. Các ID và kết quả đều thuộc fixture tổng hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một Formula đúng cho net không tự quyết định aggregation type của trường đích?
2. Initial, No Transformation và loại một record có thể dùng thay nhau để diễn đạt “chưa biết” không?
3. Không có routine tùy biến có đủ để tuyên bố Transformation chạy được trên HANA runtime không?
4. Vì sao thiếu một dòng lookup và reference có khoảng hiệu lực chồng nhau là hai cấp lỗi khác nhau trong lab?
5. Lặp lại `run(raw)` cho cùng kết quả chứng minh được và chưa chứng minh được điều gì về nạp lại request?
6. Một báo cáo chỉ đọc tổng VND/USD sẽ bỏ qua những lỗi khác nhau nào trong fixture?
7. Nếu yêu cầu mới muốn department tại postingDay thay cho readDay hằng, vì sao không sửa riêng target R08?

<details>
<summary>Mở đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Formula suy một giá trị của dòng; aggregation xác định cách giá trị đó được cập nhật theo mô hình đích. Net có thể là ảnh hiện trạng hoặc đóng góp tùy nguồn/mode, nên phép trừ đúng không quyết định SUM hay Overwrite.
2. Không. Initial liên quan giá trị khởi tạo, No Transformation liên quan không ghi key figure theo ngữ cảnh tài liệu; loại record lại thay tập dòng. “Chưa biết” cần chính sách dữ liệu và bằng chứng riêng, không dùng ba cơ chế đó như default tương đương.
3. Không. Còn rule/hàm, kiểu dữ liệu, conversion, đối tượng và release/runtime được hỗ trợ. Oracle JS chỉ kiểm hợp đồng lab; không có runtime consistency check hoặc SAP execution trong bài.
4. R12 là dòng có yêu cầu lookup không tìm được giá trị ở reference hợp lệ. Khoảng chồng làm reference mơ hồ và có thể ảnh hưởng nhiều dòng; oracle chặn toàn gói E_REFERENCE trước tính. Phạm vi dừng SAP thật còn phải thiết kế riêng.
5. Chứng minh tính xác định trên cùng input và không mutation trong hàm bộ nhớ. Không có ghi kho, checkpoint bền hay xử lý request thật, nên chưa chứng minh idempotency, đồng thời hoặc phục hồi của luồng tải SAP.
6. Sai bù trừ R01/R02 còn qua cả tổng NEW; mất R03 zero vẫn đúng tiền; R08 về OLD đổi nhóm mà không đổi currency total; sai lượng cũng không đổi tiền. Cần count/tập K, uniqueness, payload, time policy và quantity/unit chứ không chỉ thêm một SUM.
7. Time policy là một phần contract dùng chung. Yêu cầu mới cần contract/reference policy và expected có phiên bản, đánh giá tác động các dòng liên quan như R01/R02 và khả năng lookup thật; sửa riêng R08 làm artifact tự mâu thuẫn.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ tách Transformation/DTP, rule type và aggregation type; chưa chọn cập nhật active hoặc delta ngầm từ công thức net.
- [ ] Từng trường có input/rule/output, kiểu/miền và lỗi; K bảy chiều giữ primitive string/namespace/số không đầu.
- [ ] Constant ACTUAL có phạm vi batch rõ; không gán currency hoặc department theo đa số để giấu thiếu dữ liệu.
- [ ] Magnitude gross/discount/grams hợp lệ; D/C áp một lần cho net và lượng; R02/R06 giữ dấu âm.
- [ ] calendarMonth lấy từ postingDay hợp lệ, khác fiscal period; readDay 20260701/reference REF-01 xuất hiện trong evidence.
- [ ] Lookup đủ source/client/company/costCenter, duy nhất và đúng hiệu lực; R08=202606/NEW, CC99 lỗi, khoảng chồng không chọn first/last.
- [ ] Có đủ 14 ID=8 ACCEPT+6 REJECT đúng mã, không có FILTERED; sáu dòng lỗi vẫn giữ HOLD phạm vi đầy đủ.
- [ ] Tám K/payload khớp expected literal độc lập; R03 zero có mặt, không duplicate, R04 và R07 giữ namespace riêng.
- [ ] Hai bucket tiền VND6/120000 và USD2/1750 cent cùng năm bucket department/currency đúng; không tạo tổng tiền chung.
- [ ] Giữ sourceGrams, unit KG và scale milli; M01/KG6/11500, M02/KG2/500 được so riêng, không lấy tiền đúng thay quantity đúng.
- [ ] Ca bù trừ/mất zero/trùng K/default/đổi ngày/ref mơ hồ được bác bỏ; source/reference/contract bất biến trong oracle.
- [ ] Kết luận phân biệt PASS logic, HOLD unresolved và SAP release/runtime/quyền/load/activation/hiệu năng chưa xác minh; không có thực thi hay phát hành thật.

## Tài liệu tham khảo

Các trang SAP hỗ trợ khái niệm và ràng buộc chức năng; RULE-LAB-v1, REF-01, mã E_*, dữ liệu và oracle là thiết kế riêng của bài. Trước áp dụng cần đối chiếu đúng release/runtime và metadata đích; không có tuyên bố đã kiểm chứng landscape thật.

1. [Creating Transformations and Data Transfer Processes](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/creating-transformations-and-data-transfer-processes_f772de2b-15ca-41ae-993d-da2e00e748b3): phân biệt suy giá trị và chuyển dữ liệu.
2. [Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): rule types, lookup/formula và điều kiện liên quan.
3. [Editing Rule Details](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3dd4fc18aacf40cdaf97da0fa48b847a.html): chi tiết lookup/ánh xạ; Help được xác minh qua nội dung chỉ mục.
4. [Creating a Formula](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/009b5790e7b24c6b8b3868993ca26ed0.html): ví dụ kiểu/ép kiểu và runtime; không phải bằng chứng đã chạy trong hệ thống.
5. [Aggregation Type](https://help.sap.com/docs/PRODUCT_ID/107a6e8a38b74ede94c833ca3b7b6f51/4a489c46826114d1e10000000a42189c.html): cập nhật dữ liệu đích phụ thuộc mô hình.
6. [Using Rule Groups](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-rule-groups_bf446d65-f7fc-4e4a-b2f1-060918a9ce82): group quy tắc và vai trò chuyển đổi.
7. [Identifying Runtime in Transformations](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/identifying-runtime-in-transformations_e644c38c-fad9-460d-bac8-a9cf201205c4): ABAP/HANA và khả năng hỗ trợ rule.
8. [Model Currency Translation and Unit Conversion](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/model-currency-translation-and-unit-conversion_fcd6c1a8-212b-4d40-9353-0409b5a299eb): conversion type, reference và giữ giá trị gốc.
