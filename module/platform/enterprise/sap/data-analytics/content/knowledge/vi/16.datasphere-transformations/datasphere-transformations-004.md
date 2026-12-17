# Viết SQL view để chuẩn hóa dấu tiền và mã công ty

> **Trọng tâm bài học:** Chuẩn hóa dấu tiền phải theo hợp đồng của đúng nguồn; một dòng Có đã âm không được đổi dấu lần thứ hai. **Nguyên tắc cốt lõi:** Giữ định danh và dữ liệu raw, chỉ tạo giá trị chuẩn khi mọi cổng dòng đạt, rồi đối chiếu khóa/payload và tổng riêng từng currency trước khi kết luận cho cả tập.

## Mục tiêu học tập

- Phân biệt amount theo độ lớn với amount đã có dấu, kể cả negative posting và quy ước chỉ tiêu đích.
- Thiết kế CASE có miền hợp lệ và trạng thái lỗi theo đúng source/client/contract, không dùng nhánh mặc định để đoán nghĩa.
- Chuẩn hóa company code dưới dạng chuỗi bằng mapping có phạm vi, phiên bản và cổng duy nhất rõ ràng.
- Tính lại kết quả 18 dòng audit, 10 READY, 8 quarantine và các tổng VND/USD độc lập.
- Phát hiện mất dòng 0, đổi dấu hai lần, mapping mơ hồ, alias collapse và hai lỗi payload bù tổng.
- Viết biên bản tách PASS của tập con tổng hợp, HOLD của batch đầy đủ và phần SQL/SAP runtime chưa kiểm.

Một dòng Có có giá trị `200000` trong một bản trích xuất có thể cần chuyển thành `-200000`. Một dòng Có khác đã có giá trị `-150000` lại phải được giữ nguyên. Viết chung `CASE WHEN DC='H' THEN -AMOUNT ELSE AMOUNT END` cho cả hai sẽ biến dòng thứ hai thành số dương. Báo cáo vẫn có đủ dòng, SQL vẫn chạy được, nhưng tác động kinh tế đã bị đảo lần nữa.

Bài thuộc chương **Biến đổi Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là xây dựng một lớp SQL có thể kiểm chứng từ chứng từ nguồn đến dữ liệu dùng cho báo cáo: giữ định danh, chọn đúng hợp đồng dấu, chuẩn hóa mã công ty bằng quy tắc được duyệt và giải thích mọi dòng chưa đủ điều kiện. Lớp này có thể cung cấp đầu vào cho mô hình Datasphere và các sản phẩm phân tích tiếp theo; nó không tự chứng nhận một báo cáo SAP Analytics Cloud hay một mô hình BW/4HANA đã đúng.

**Phạm vi thực hành:** Mọi tên hệ thống, bảng, mã, chứng từ, số tiền và phiên bản dưới đây là tổng hợp. SQL là phần thân `SELECT` minh họa cho SQL view trong **standard space**, không phải câu lệnh đã triển khai. Oracle JavaScript chỉ xử lý dữ liệu trong bộ nhớ, không gọi SAP, không kết nối cơ sở dữ liệu, không ghi bảng hay file. Bài không yêu cầu tạo connection, nạp dữ liệu, đăng chứng từ, thay cấu hình kế toán hoặc deploy lên tenant thật. Không đưa bí mật hay dữ liệu cá nhân vào bài tập.

## 1. Chốt ý nghĩa trước khi viết CASE

### 1.1 Dấu kế toán không phải định dạng hiển thị

Cần tách ba vấn đề:

| Vấn đề | Câu hỏi cần trả lời | Không được suy ra |
|---|---|---|
| Cách nguồn biểu diễn số tiền | Trường chứa độ lớn không âm hay số đã có dấu? | Không suy từ tên `Amount` hoặc chỉ báo Nợ/Có |
| Quy ước của chỉ tiêu đích | Dương nghĩa là Nợ, tăng doanh thu hay một hướng khác? | Dương kế toán không mặc nhiên là tăng doanh thu |
| Cách giao diện trình bày | Giao diện có đổi dấu, dùng ngoặc hoặc cột Nợ/Có riêng không? | Dấu trên màn hình không tự là dấu của trường trích xuất |

Trong bài, chỉ tiêu chuẩn hóa chọn **Nợ dương, Có âm theo hợp đồng của từng bản trích xuất**. Đây là quy ước cho lớp dữ liệu, chưa phải quy tắc trình bày doanh thu. Nếu báo cáo sau đó muốn doanh thu Có hiển thị dương, đó là một phép biến đổi chỉ tiêu riêng, có tên, tài liệu và kiểm soát riêng; không sửa lại cột dấu chuẩn âm thầm.

SAP có những tình huống negative posting mà cách thể hiện số tiền và chỉ báo Nợ/Có không thể diễn giải bằng một phép nhân dấu chung. KBA công khai về posting API minh họa các kết hợp phụ thuộc kiểu bút toán; KBA về ACDOCA/BSEG còn ghi nhận chỉ báo có thể khác nhau giữa hai lớp trong điều kiện negative posting. Vì vậy, bài không lấy quy tắc của một payload hoặc màn hình áp thẳng cho mọi bảng/CDS. [SAP: Negative Posting Check for Posting APIs](https://userapps.support.sap.com/sap/support/knowledge/en/3641505), [SAP: Debit/Credit indicator mismatch between ACDOCA and BSEG tables](https://userapps.support.sap.com/sap/support/knowledge/en/2543121).

### 1.2 Một hợp đồng nguồn tối thiểu

Trước khi nhận một trường vào quy tắc dấu, hồ sơ nguồn cần nêu rõ:

- Hệ thống, client, object/CDS/bản xuất và phiên bản hợp đồng.
- Grain và đủ trường khóa, có ledger nếu object phân biệt ledger.
- Tên trường tiền và currency tương ứng; tiền giao dịch khác tiền công ty hoặc tiền tập đoàn.
- Đơn vị số học: đơn vị tiền chính, đơn vị nhỏ, hay dạng lưu nội bộ cần giải mã.
- Trường tiền đã có dấu hay chỉ là độ lớn; ý nghĩa của chỉ báo Nợ/Có.
- Cách biểu diễn negative posting, reversal và dòng điều chỉnh.
- Mốc dữ liệu và phiên bản mapping; cách xử lý NULL, giá trị ngoài miền hoặc thiếu bằng chứng.
- Quy ước dấu đích và người chịu trách nhiệm xác nhận.

Chỉ có tên `SHKZG`, `DRCRK`, `AmountInTransactionCurrency` hoặc một ảnh mẫu chưa đủ thay hồ sơ này. Kết luận “giữ nguyên” cũng cần bằng chứng, không phải lựa chọn mặc định khi chưa biết semantics.

### 1.3 Ba hợp đồng tổng hợp dùng trong bài

Bảng sau là **thiết kế của lab**, không phải schema chuẩn SAP hay khẳng định hành vi mặc định của ba loại kết nối.

| Hệ thống/client | CONTRACT_ID | RULE_MODE | Miền được chấp nhận | Phép tính SIGNED_MINOR |
|---|---|---|---|---|
| S4_A/100 | FI_ABS_V1 | ABS_DC | AMOUNT_MINOR không âm; DC là S/H; NEG là N | S giữ nguyên; H đổi dấu một lần |
| S4_A/100 | FI_SIGNED_V2 | SIGNED | AMOUNT_MINOR đã có dấu; DC là S/H; NEG là N/Y | Giữ nguyên AMOUNT_MINOR, không nhân lại theo DC |
| LEGACY_B/200 | LEGACY_DC_V1 | ABS_DC | AMOUNT_MINOR không âm; DC là S/H; NEG là N | S giữ nguyên; H đổi dấu một lần |

`FI_ABS_V1` và `FI_SIGNED_V2` mô phỏng hai hợp đồng khác nhau. Không đọc tên đó như một chỉ dẫn chọn tùy ý cho cùng dòng: adapter nguồn đã xác nhận dòng nào thuộc hợp đồng nào. Trong fixture, chúng chứa các khóa chứng từ độc lập. Nếu hai object thực tế là hai biểu diễn của cùng một bút toán, không được hợp nhất bằng `UNION ALL` rồi coi là hai giao dịch; phải thiết kế quan hệ/chọn nguồn ở ngoài phạm vi bài.

Với `SIGNED`, cờ NEG được giữ để giải thích nghiệp vụ, nhưng không dùng để đổi dấu thêm. Với `ABS_DC`, NEG=Y bị giữ lại vì hợp đồng này chưa mô tả negative posting. Không tự thêm `*-1` hoặc `ABS()` để làm dòng đó “hợp lệ”.

## 2. Mã công ty là định danh, không phải một số cần tính

SAP định nghĩa company code bằng mã gồm bốn ký tự chữ và số. Do đó `0010` không được chuyển sang số 10, và mã có chữ như `A100` không phải lỗi số học. [SAP: Company Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/621c00a46ed247ffa5a2a311de7e3535/c5c2dc53b5ef424de10000000a174cb4.html).

### 2.1 Chỉ làm sạch điều hợp đồng cho phép

Trong lab, `COMPANY_RAW` là `NVARCHAR(30)`, không phải INTEGER. Chỉ cho phép bỏ ký tự khoảng trắng thông thường ở **hai đầu**, bằng `TRIM`. Không bỏ khoảng trắng ở giữa, không bỏ dấu gạch nối, không tự viết hoa, không chuyển Unicode tùy ý và không đệm số 0 theo phỏng đoán.

- `" 0010 "` thành `"0010"` vì hợp đồng cho phép trim hai đầu.
- `"10"` vẫn là `"10"`; chỉ thành `"0010"` khi có một dòng mapping được duyệt cho đúng nguồn/client/hợp đồng.
- `"VN-01"` được ánh xạ sang `"A100"` trong lab nhờ mapping, không phải vì có hàm chuẩn hóa phổ quát.
- `"00 10"` không được tự đổi thành `"0010"`.
- NULL, chuỗi rỗng và chuỗi chỉ có khoảng trắng đều là thiếu định danh, không phải công ty `0000`.

`TRIM` chỉ giải quyết một quy ước cụ thể. Nếu dữ liệu có tab hoặc non-breaking space, cần phát hiện và làm rõ hợp đồng; không coi oracle xử lý khoảng trắng rộng hơn là bằng chứng SQL tương đương. JavaScript bên dưới cố ý chỉ trim ký tự U+0020 để khớp giả định lab.

SAP HANA Cloud cung cấp kiểu chuỗi Unicode `NVARCHAR`; phép `CAST` chuyển kiểu theo kiểu đích được chỉ định. Giữ mã ở dạng chuỗi ngay từ đầu tốt hơn chuyển sang số rồi cố khôi phục số 0. [SAP: Character String Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/character-string-data-types), [SAP: CAST Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/cast-function-data-type-conversion).

### 2.2 Mapping M1 có phạm vi rõ ràng

`L_LAB_COMPANY_MAP` chứa snapshot mapping **M1**, đã được phê duyệt riêng cho tình huống. Các cột đều là chuỗi; không có ngầm định theo tên công ty.

| SOURCE_SYSTEM | CLIENT | CONTRACT_ID | COMPANY_CLEAN | CANONICAL_COMPANY | MAP_VERSION |
|---|---|---|---|---|---|
| S4_A | 100 | FI_ABS_V1 | 0010 | 0010 | M1 |
| S4_A | 100 | FI_SIGNED_V2 | 0010 | 0010 | M1 |
| S4_A | 100 | FI_SIGNED_V2 | A100 | A100 | M1 |
| LEGACY_B | 200 | LEGACY_DC_V1 | 10 | 0010 | M1 |
| LEGACY_B | 200 | LEGACY_DC_V1 | VN-01 | A100 | M1 |

Khóa tra cứu mapping gồm **source system + client + contract + company clean + map version**. Chỉ join theo `COMPANY_CLEAN` là thiếu điều kiện: giá trị `10` của một hệ thống khác có thể thuộc pháp nhân khác.

Mỗi khóa mapping phải có đúng một dòng. Hai dòng trùng hệt cũng không được âm thầm hợp thức hóa bằng DISTINCT. Hai dòng khác đích càng không được chọn tùy tiện bằng MIN/MAX hoặc “dòng mới nhất” khi chưa có quy tắc hiệu lực. SQL dưới đây tổng hợp số dòng để **phát hiện** mapping mơ hồ, không dùng MIN để quyết định đích trong trường hợp mơ hồ.

M1 là mapping snapshot cố định, không phải mô hình lịch sử hiệu lực theo ngày. Nếu một alias đổi pháp nhân theo thời gian, cần thêm valid-from/valid-to và kiểm tra khoảng hiệu lực không chồng lấn; không dùng mã M1 của bài để phủ toàn bộ lịch sử.

## 3. Bộ chứng từ để tự tính trước khi chạy

### 3.1 Schema đầu vào và giới hạn đơn vị

`L_LAB_SIGN_SOURCE` là object **giả định**, đã qua adapter được chủ nguồn xác nhận:

| Cột | Kiểu/ý nghĩa trong lab |
|---|---|
| ROW_ID | Nhãn đối chiếu, không phải khóa nghiệp vụ |
| SOURCE_SYSTEM, CLIENT, CONTRACT_ID | Chuỗi định danh hợp đồng, giữ nguyên |
| LEDGER | Chuỗi `0L` trong fixture |
| COMPANY_RAW | Chuỗi nguồn chưa trim, có thể NULL |
| FISCAL_YEAR | Số năm; fixture dùng 2026 |
| DOCUMENT, ITEM | Chuỗi; số 0 đầu phải được giữ |
| CURRENCY | Chuỗi VND hoặc USD theo whitelist của fixture |
| AMOUNT_MINOR | DECIMAL(19,0), có thể NULL; đơn vị nhỏ đã được adapter xác nhận |
| DC_RAW | S hoặc H trong các dòng hợp lệ |
| NEG | N hoặc Y theo hợp đồng |

Trong **riêng fixture**, VND có scale 0, USD có scale 2: `12345` là 12.345 VND nếu currency=VND, nhưng là 123,45 USD nếu currency=USD. Không suy quy tắc đó cho mọi currency hoặc trường SAP thật. Bài không đọc giá trị lưu nội bộ ABAP, không thực hiện currency conversion và không áp dụng thêm một lần scaling mặc định từ tên currency. Đơn vị và số chữ số thập phân phải được xác nhận ở adapter nguồn trước lớp SQL này.

Khóa đầu ra trong lab là `(SOURCE_SYSTEM, CLIENT, CONTRACT_ID, LEDGER, COMPANY_CODE, FISCAL_YEAR, DOCUMENT, ITEM)`. Với khóa đầu vào, thay COMPANY_CODE bằng COMPANY_CLEAN. Các trường định danh không được NULL hoặc chỉ có khoảng trắng. Một company alias khác có thể cùng ánh xạ vào một company chuẩn; vì vậy phải kiểm trùng khóa **sau** mapping, không chỉ trước mapping.

### 3.2 Mười tám dòng đầu vào

Tất cả dùng LEDGER=`0L`, FISCAL_YEAR=`2026`, ITEM=`001` trừ R02 dùng ITEM=`002`. Ký hiệu `∅` nghĩa là SQL NULL, không phải một giá trị văn bản. Dấu ngoặc kép ở cột công ty chỉ để nhìn thấy khoảng trắng; không nằm trong giá trị.

| Nhãn | Hệ thống/client | Hợp đồng | COMPANY_RAW | DOCUMENT | AMOUNT_MINOR | Currency | DC | NEG |
|---|---|---|---|---|---:|---|---|---|
| R01 | S4_A/100 | FI_ABS_V1 | " 0010 " | 0000001001 | 1200000 | VND | S | N |
| R02 | S4_A/100 | FI_ABS_V1 | "0010" | 0000001001 | 200000 | VND | H | N |
| R03 | S4_A/100 | FI_SIGNED_V2 | "0010" | 0000001002 | -150000 | VND | H | N |
| R04 | S4_A/100 | FI_SIGNED_V2 | "0010" | 0000001003 | -50000 | VND | S | Y |
| R05 | S4_A/100 | FI_SIGNED_V2 | "A100" | 0000001004 | 12345 | USD | S | N |
| R06 | S4_A/100 | FI_SIGNED_V2 | "A100" | 0000001005 | -345 | USD | H | N |
| R07 | LEGACY_B/200 | LEGACY_DC_V1 | "10" | L00001 | 75000 | VND | S | N |
| R08 | LEGACY_B/200 | LEGACY_DC_V1 | "VN-01" | L00002 | 250 | USD | H | N |
| R09 | S4_A/100 | FI_ABS_V1 | "0010" | 0000001006 | 0 | VND | H | N |
| R10 | LEGACY_B/200 | LEGACY_DC_V1 | "10" | L00003 | 25000 | VND | H | N |
| R11 | LEGACY_B/200 | LEGACY_DC_V1 | "0010" | L00004 | 999 | VND | S | N |
| R12 | S4_A/100 | FI_ABS_V1 | "0010" | 0000001007 | -100 | VND | H | N |
| R13 | S4_A/100 | FI_ABS_V1 | "0010" | 0000001008 | 500 | VND | X | N |
| R14 | S4_A/100 | FI_SIGNED_V2 | "0010" | 0000001009 | ∅ | VND | H | N |
| R15 | S4_A/100 | FI_SIGNED_V2 | "0010" | 0000001010 | 1000 | ∅ | H | N |
| R16 | S4_A/100 | FI_ABS_V1 | "0010" | 0000001011 | 200 | VND | S | Y |
| R17 | S4_A/100 | FI_SIGNED_V2 | "   " | 0000001012 | 700 | VND | S | N |
| R18 | S4_A/100 | UNKNOWN | "0010" | 0000001013 | 100 | VND | S | N |

Người học nên tự đánh dấu dòng được chuẩn hóa, dòng phải giữ lại và tổng từng currency trước khi đọc kết quả. Đặc biệt, không sửa R11 thành hợp lệ chỉ vì alias `0010` nhìn giống mã đích; mapping của LEGACY_B chỉ công nhận `10` và `VN-01` trong snapshot M1.

### 3.3 Kết quả độc lập cần đạt

Mười dòng R01–R10 đủ điều kiện ở cấp dòng. Các giá trị SIGNED_MINOR theo thứ tự là:

| Nhãn | COMPANY_CODE | SIGNED_MINOR | Giải thích |
|---|---|---:|---|
| R01 | 0010 | 1200000 | ABS_DC, Nợ dương |
| R02 | 0010 | -200000 | ABS_DC, Có âm |
| R03 | 0010 | -150000 | Đã có dấu, giữ nguyên |
| R04 | 0010 | -50000 | SIGNED với NEG=Y; không đảo thêm |
| R05 | A100 | 12345 | SIGNED, tương đương 123,45 USD |
| R06 | A100 | -345 | SIGNED, tương đương -3,45 USD |
| R07 | 0010 | 75000 | Alias 10 được M1 xác nhận |
| R08 | A100 | -250 | Alias VN-01; Có theo ABS_DC |
| R09 | 0010 | 0 | Dòng bằng 0 vẫn phải hiện diện |
| R10 | 0010 | -25000 | Có theo ABS_DC |

Tổng kiểm soát không được trộn tiền tệ:

| Phạm vi nhóm | Số dòng | SIGNED_MINOR | Giá trị diễn giải |
|---|---:|---:|---|
| S4_A/100, FI_ABS_V1, 0010, VND | 3 | 1000000 | 1.000.000 VND |
| S4_A/100, FI_SIGNED_V2, 0010, VND | 2 | -200000 | -200.000 VND |
| S4_A/100, FI_SIGNED_V2, A100, USD | 2 | 12000 | 120,00 USD |
| LEGACY_B/200, LEGACY_DC_V1, 0010, VND | 2 | 50000 | 50.000 VND |
| LEGACY_B/200, LEGACY_DC_V1, A100, USD | 1 | -250 | -2,50 USD |
| Toàn bộ dòng hợp lệ, 0010, VND | 7 | 850000 | 850.000 VND |
| Toàn bộ dòng hợp lệ, A100, USD | 3 | 11750 | 117,50 USD |

Phép cộng cuối chỉ là tổng kiểm soát của các khóa tổng hợp được quy định là độc lập trong fixture, chưa phải hợp nhất pháp nhân hay báo cáo tài chính. Không có tỷ giá, phương pháp hợp nhất hoặc điều chỉnh nội bộ nào trong bài.

Tám dòng còn lại có ít nhất một lỗi:

| Nhãn | Cổng không đạt | Cách giữ bằng chứng |
|---|---|---|
| R11 | UNMAPPED_COMPANY | Giữ alias 0010 và đúng LEGACY_B/200/M1; không đoán từ mã đích |
| R12 | ABS_NEGATIVE | Giữ số -100; không dùng ABS để che vi phạm hợp đồng |
| R13 | BAD_DC | Giữ X; không xem mọi giá trị khác H đều là S |
| R14 | MISSING_AMOUNT | Giữ NULL; không thay bằng 0 |
| R15 | BAD_CURRENCY | Giữ currency NULL; không gán VND mặc định |
| R16 | UNSUPPORTED_NEGATIVE_POSTING | NEG=Y chưa được hợp đồng ABS_DC hỗ trợ |
| R17 | MISSING_COMPANY | Chuỗi chỉ có khoảng trắng thành thiếu định danh |
| R18 | UNMAPPED_COMPANY và UNKNOWN_RULE | Hai phát hiện riêng; không chỉ ghi một lỗi rồi quên lỗi còn lại |

`READY` ở cấp dòng chỉ nghĩa là vượt các cổng của phép chuẩn hóa này. Cả batch ban đầu vẫn **HOLD** cho yêu cầu chuẩn hóa đầy đủ 18 dòng vì còn tám dòng chưa giải quyết; không được công bố 10 dòng còn lại như một bản sao đầy đủ mà không thỏa thuận rõ phạm vi.

## 4. Viết SQL view có cổng chất lượng và đường truy vết

### Luồng quyết định của lớp chuẩn hóa

```mermaid
flowchart TD
    A["Chốt hợp đồng nguồn và đơn vị tiền"] --> B["Giữ raw và đầy đủ khóa dòng"]
    B --> C["Tra mode dấu và mapping đúng snapshot"]
    C --> D{"Các cổng của dòng đều đạt?"}
    D -- Không --> E["QUARANTINE: giữ raw và lý do riêng"]
    D -- Có --> F["Tạo company canonical và signed minor"]
    E --> G["Đối chiếu audit đủ từng dòng đầu vào"]
    F --> G
    G --> H["Kiểm khóa sau mapping và payload theo oracle"]
    H --> I["So tổng riêng currency và nhóm hợp đồng"]
    I --> J{"Tập được yêu cầu đã đủ và đúng?"}
    J -- Chưa --> K["HOLD: ghi ngoại lệ và owner xác minh"]
    J -- Có --> L["PASS riêng phạm vi mô phỏng đã kiểm"]
    K --> M["Bàn giao hồ sơ có giới hạn runtime"]
    L --> M
```

Luồng này không mặc định loại mọi quarantine rồi ký PASS. Đối với batch đầy đủ 18 dòng, nhánh K vẫn áp dụng khi R11–R18 còn mở; nhánh L chỉ có thể dùng cho tập con 10 dòng theo phạm vi đã ghi rõ. Đây là cách đọc hồ sơ tổng hợp, không phải lệnh thực thi SAP.

SAP Datasphere cho phép dùng SQL View editor để định nghĩa truy vấn `SELECT`; cú pháp được hỗ trợ là một tập con của SQL SAP HANA Cloud. Do đó không nên dán nguyên cú pháp từ một hệ quản trị khác vào rồi mặc định tương thích. [SAP: Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md), [SAP: SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md).

### 4.1 Lớp AUDIT giữ đủ 18 dòng

Dùng tên thiết kế `V_LAB_SIGN_AUDIT`. Đây là **phần thân SELECT minh họa**, với ba loại biểu thức:

1. Lớp S giữ dữ liệu gốc, tạo COMPANY_CLEAN và nhận diện RULE_MODE từ đúng bộ nguồn/client/hợp đồng.
2. Lớp B nối mapping M1 có thống kê số dòng và tạo từng cổng độc lập.
3. Lớp ngoài chỉ trả SIGNED_MINOR và COMPANY_CODE khi **tất cả** cổng dòng đạt; nếu không thì giữ NULL ở cột chuẩn hóa và vẫn giữ nguyên cột raw cùng nguyên nhân.

Không dùng WHERE để loại dòng lỗi ở lớp audit. Cột `MAP_CANDIDATE` chỉ dùng chẩn đoán; với MAP_COUNT khác 1, nó không có giá trị quyết định dù MIN trả về một mã nhìn hợp lệ.

```sql
SELECT
    B."ROW_ID", B."SOURCE_SYSTEM", B."CLIENT", B."CONTRACT_ID",
    B."LEDGER", B."FISCAL_YEAR", B."DOCUMENT", B."ITEM",
    B."COMPANY_RAW", B."COMPANY_CLEAN", B."MAP_COUNT",
    B."MAP_CANDIDATE", B."MAP_VERSION",
    B."CURRENCY", B."AMOUNT_MINOR", B."DC_RAW", B."NEG",
    B."RULE_MODE", B."KEY_STATUS", B."COMPANY_STATUS",
    B."AMOUNT_STATUS", B."CURRENCY_STATUS",
    CASE
      WHEN B."KEY_STATUS" = 'OK' AND B."COMPANY_STATUS" = 'OK'
       AND B."AMOUNT_STATUS" = 'OK' AND B."CURRENCY_STATUS" = 'OK'
      THEN 'READY' ELSE 'QUARANTINE'
    END AS "QUALITY_STATUS",
    CASE
      WHEN B."KEY_STATUS" = 'OK' AND B."COMPANY_STATUS" = 'OK'
       AND B."AMOUNT_STATUS" = 'OK' AND B."CURRENCY_STATUS" = 'OK'
      THEN CAST(B."MAP_CANDIDATE" AS NVARCHAR(4))
      ELSE CAST(NULL AS NVARCHAR(4))
    END AS "COMPANY_CODE",
    CASE
      WHEN B."KEY_STATUS" = 'OK' AND B."COMPANY_STATUS" = 'OK'
       AND B."AMOUNT_STATUS" = 'OK' AND B."CURRENCY_STATUS" = 'OK'
      THEN CAST(
        CASE
          WHEN B."RULE_MODE" = 'SIGNED' THEN B."AMOUNT_MINOR"
          WHEN B."RULE_MODE" = 'ABS_DC' AND B."DC_RAW" = 'S'
            THEN B."AMOUNT_MINOR"
          WHEN B."RULE_MODE" = 'ABS_DC' AND B."DC_RAW" = 'H'
            THEN -B."AMOUNT_MINOR"
          ELSE NULL
        END AS DECIMAL(19,0))
      ELSE CAST(NULL AS DECIMAL(19,0))
    END AS "SIGNED_MINOR",
    CASE B."CURRENCY" WHEN 'VND' THEN 0 WHEN 'USD' THEN 2
      ELSE NULL END AS "CURRENCY_SCALE"
FROM (
    SELECT
        S."ROW_ID", S."SOURCE_SYSTEM", S."CLIENT", S."CONTRACT_ID",
        S."LEDGER", S."FISCAL_YEAR", S."DOCUMENT", S."ITEM",
        S."COMPANY_RAW", S."COMPANY_CLEAN", S."CURRENCY",
        S."AMOUNT_MINOR", S."DC_RAW", S."NEG", S."RULE_MODE",
        M."MAP_COUNT", M."MAP_CANDIDATE", 'M1' AS "MAP_VERSION",
        CASE
          WHEN S."SOURCE_SYSTEM" IS NULL
            OR LENGTH(TRIM(S."SOURCE_SYSTEM")) = 0
            OR S."CLIENT" IS NULL OR LENGTH(TRIM(S."CLIENT")) = 0
            OR S."CONTRACT_ID" IS NULL OR LENGTH(TRIM(S."CONTRACT_ID")) = 0
            OR S."LEDGER" IS NULL OR LENGTH(TRIM(S."LEDGER")) = 0
            OR S."FISCAL_YEAR" IS NULL
            OR S."DOCUMENT" IS NULL OR LENGTH(TRIM(S."DOCUMENT")) = 0
            OR S."ITEM" IS NULL OR LENGTH(TRIM(S."ITEM")) = 0
          THEN 'BAD_KEY' ELSE 'OK'
        END AS "KEY_STATUS",
        CASE
          WHEN S."COMPANY_CLEAN" IS NULL OR LENGTH(S."COMPANY_CLEAN") = 0
            THEN 'MISSING_COMPANY'
          WHEN M."MAP_COUNT" IS NULL THEN 'UNMAPPED_COMPANY'
          WHEN M."MAP_COUNT" <> 1 THEN 'AMBIGUOUS_COMPANY'
          WHEN M."MAP_CANDIDATE" IS NULL OR LENGTH(M."MAP_CANDIDATE") <> 4
            THEN 'BAD_TARGET_COMPANY'
          ELSE 'OK'
        END AS "COMPANY_STATUS",
        CASE
          WHEN S."RULE_MODE" IS NULL THEN 'UNKNOWN_RULE'
          WHEN S."AMOUNT_MINOR" IS NULL THEN 'MISSING_AMOUNT'
          WHEN S."DC_RAW" IS NULL OR S."DC_RAW" NOT IN ('S', 'H')
            THEN 'BAD_DC'
          WHEN S."NEG" IS NULL OR S."NEG" NOT IN ('N', 'Y')
            THEN 'BAD_NEG_FLAG'
          WHEN S."RULE_MODE" = 'ABS_DC' AND S."NEG" <> 'N'
            THEN 'UNSUPPORTED_NEGATIVE_POSTING'
          WHEN S."RULE_MODE" = 'ABS_DC' AND S."AMOUNT_MINOR" < 0
            THEN 'ABS_NEGATIVE'
          ELSE 'OK'
        END AS "AMOUNT_STATUS",
        CASE
          WHEN S."CURRENCY" IS NULL OR S."CURRENCY" NOT IN ('VND', 'USD')
            THEN 'BAD_CURRENCY' ELSE 'OK'
        END AS "CURRENCY_STATUS"
    FROM (
        SELECT
            R."ROW_ID", R."SOURCE_SYSTEM", R."CLIENT", R."CONTRACT_ID",
            R."LEDGER", R."FISCAL_YEAR", R."DOCUMENT", R."ITEM",
            R."COMPANY_RAW", TRIM(R."COMPANY_RAW") AS "COMPANY_CLEAN",
            R."CURRENCY", R."AMOUNT_MINOR", R."DC_RAW", R."NEG",
            CASE
              WHEN R."SOURCE_SYSTEM" = 'S4_A' AND R."CLIENT" = '100'
               AND R."CONTRACT_ID" = 'FI_ABS_V1' THEN 'ABS_DC'
              WHEN R."SOURCE_SYSTEM" = 'S4_A' AND R."CLIENT" = '100'
               AND R."CONTRACT_ID" = 'FI_SIGNED_V2' THEN 'SIGNED'
              WHEN R."SOURCE_SYSTEM" = 'LEGACY_B' AND R."CLIENT" = '200'
               AND R."CONTRACT_ID" = 'LEGACY_DC_V1' THEN 'ABS_DC'
              ELSE NULL
            END AS "RULE_MODE"
        FROM "L_LAB_SIGN_SOURCE" R
    ) S
    LEFT JOIN (
        SELECT
            "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "COMPANY_CLEAN",
            COUNT(*) AS "MAP_COUNT",
            MIN("CANONICAL_COMPANY") AS "MAP_CANDIDATE"
        FROM "L_LAB_COMPANY_MAP"
        WHERE "MAP_VERSION" = 'M1'
        GROUP BY "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "COMPANY_CLEAN"
    ) M
      ON S."SOURCE_SYSTEM" = M."SOURCE_SYSTEM"
     AND S."CLIENT" = M."CLIENT"
     AND S."CONTRACT_ID" = M."CONTRACT_ID"
     AND S."COMPANY_CLEAN" = M."COMPANY_CLEAN"
) B
```

Các tên bảng/cột và kiểu là hợp đồng lab. Nếu source chưa có các cột typed tương ứng, đoạn SQL này không tự tạo chúng. Không lấy một bảng SAP thật rồi đổi tên cột tùy tiện để gọi là cùng hợp đồng. Không thêm DDL, INSERT hoặc thao tác sửa nguồn để chạy ví dụ.

### 4.2 Vì sao không CAST mã trước khi kiểm tra?

Nếu một alias dài bị ép ngay về NVARCHAR(4), giá trị có thể bị cắt hoặc không còn đủ bằng chứng để phân biệt lỗi. Lớp S giữ COMPANY_RAW và COMPANY_CLEAN đủ chiều dài. Chỉ khi mapping có đúng một đích bốn ký tự mới trả COMPANY_CODE kiểu NVARCHAR(4).

Điều kiện LENGTH=4 không tự chứng minh đích đó tồn tại và được phép dùng. Tính tồn tại, chữ/số hợp lệ, hiệu lực và phê duyệt đã là điều kiện của snapshot mapping M1. Với mapping do người dùng tự nạp chưa kiểm, cần một cổng kiểm chứng master data riêng; SQL của bài không thay thế cổng đó.

AMOUNT_MINOR đã là DECIMAL(19,0), không phải chuỗi định dạng `1.234,56`. Vì thế CASE không che một phép CAST dữ liệu bẩn sang số. Nếu raw amount là text, phải có một adapter riêng với quy ước dấu/thập phân, miền giá trị và lỗi rõ ràng; không dựa vào giả định CASE luôn ngăn đánh giá một biểu thức chuyển kiểu có thể lỗi.

### 4.3 Lớp READY có phạm vi hẹp hơn batch

Phần thân của `V_LAB_SIGN_READY` chỉ phục vụ phân tích nhóm dòng đủ điều kiện, chưa được xem là bản chuẩn hóa đầy đủ của batch còn quarantine:

```sql
SELECT
    A."ROW_ID", A."SOURCE_SYSTEM", A."CLIENT", A."CONTRACT_ID",
    A."LEDGER", A."COMPANY_CODE", A."FISCAL_YEAR", A."DOCUMENT", A."ITEM",
    A."CURRENCY", A."CURRENCY_SCALE", A."SIGNED_MINOR",
    A."COMPANY_RAW", A."COMPANY_CLEAN", A."AMOUNT_MINOR",
    A."DC_RAW", A."NEG", A."MAP_VERSION"
FROM "V_LAB_SIGN_AUDIT" A
WHERE A."QUALITY_STATUS" = 'READY'
```

Không đổi thành `WHERE SIGNED_MINOR <> 0`: điều đó loại R09. Không dùng `COALESCE(SIGNED_MINOR,0)` để đưa quarantine vào tổng; số 0 có nghĩa là giá trị xác định bằng 0, khác hoàn toàn với chưa biết số tiền hoặc chưa có quy tắc.

## 5. Kiểm chứng dữ liệu, không chỉ kiểm cú pháp

### 5.1 Định danh và số lượng

Đầu tiên, audit phải có 18 dòng và giữ quan hệ một đầu vào–một đầu ra. Mười READY và tám QUARANTINE phải cộng lại đúng 18. ROW_ID chỉ là nhãn fixture giúp đọc bằng chứng; trong môi trường thật cần khóa hoặc định danh dòng ổn định theo hợp đồng, không dựa vào thứ tự kết quả truy vấn.

Tiếp theo, kiểm tính duy nhất khóa đầu ra sau chuẩn hóa. Khai báo cột là key trong mô hình không tự sửa duplicate do alias collapse hoặc join sai. Một truy vấn chẩn đoán chỉ đọc:

```sql
SELECT
    "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "LEDGER",
    "COMPANY_CODE", "FISCAL_YEAR", "DOCUMENT", "ITEM",
    COUNT(*) AS "ROW_COUNT"
FROM "V_LAB_SIGN_READY"
GROUP BY
    "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "LEDGER",
    "COMPANY_CODE", "FISCAL_YEAR", "DOCUMENT", "ITEM"
HAVING COUNT(*) <> 1
```

Với fixture gốc, kết quả kỳ vọng rỗng. Nếu hai alias cùng map sang 0010 rồi cùng document/item, lớp audit có thể vẫn cho từng dòng READY nhưng cổng duy nhất của tập sẽ FAIL. Vì vậy **READY dòng không thay cho PASS tập**.

### 5.2 Kiểm tiền theo chiều đủ nhỏ

Nhóm tối thiểu theo nguồn, client, hợp đồng, công ty, currency và kỳ nghiệp vụ phù hợp. Đối với fixture chỉ có một ledger/năm, truy vấn dưới vẫn giữ chúng để không quên grain khi mở rộng:

```sql
SELECT
    "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "LEDGER",
    "COMPANY_CODE", "FISCAL_YEAR", "CURRENCY", "CURRENCY_SCALE",
    COUNT(*) AS "ROW_COUNT",
    SUM("SIGNED_MINOR") AS "TOTAL_SIGNED_MINOR"
FROM "V_LAB_SIGN_READY"
GROUP BY
    "SOURCE_SYSTEM", "CLIENT", "CONTRACT_ID", "LEDGER",
    "COMPANY_CODE", "FISCAL_YEAR", "CURRENCY", "CURRENCY_SCALE"
```

Không cộng 850000 VND-minor với 11750 USD-minor thành một “tổng tiền”. Không nhân 100 thêm cho USD khi upstream đã giao đơn vị nhỏ. Nếu báo cáo cần số thập phân, dùng scale đã xác nhận để trình bày ở lớp tiêu thụ, đồng thời giữ cột số gốc và currency cho đối chiếu.

### 5.3 Count và tổng đúng vẫn có thể sai

Hai phản ví dụ độc lập:

- Xóa R09: số tiền không đổi nhưng thiếu một khóa bằng 0; count giảm từ 10 xuống 9.
- Đổi R03 từ -150000 thành -140000 và R04 từ -50000 thành -60000: count, tập khóa và tổng VND đều không đổi; hai payload theo khóa sai mỗi dòng 10000.

Do đó cần một oracle theo khóa với COMPANY_CODE, SIGNED_MINOR và CURRENCY, cộng thêm các tổng nhóm. Oracle không được dựng lại bằng chính công thức SQL có khả năng sai rồi coi việc khớp là chứng minh độc lập. Trong bài, bảng kỳ vọng R01–R10 được viết riêng; JavaScript tính theo quy tắc và so với bảng đó.

## 6. Oracle JavaScript trong bộ nhớ

Đoạn sau tự chứa fixture và bảng kỳ vọng. Các số tiền dùng chuỗi thập phân nguyên rồi chuyển sang BigInt; không sử dụng số thực để cộng tiền. Nó kiểm mô hình ngữ nghĩa của lab, **không** parse hoặc thực thi SQL HANA, không chứng minh optimizer, kiểu trả về, quyền, hiệu năng hoặc kết quả tenant thực.

Các cổng được thiết kế tương ứng SQL: KEY_STATUS, COMPANY_STATUS, AMOUNT_STATUS, CURRENCY_STATUS; một cổng có một mã ưu tiên, nhưng các cổng độc lập đều được giữ. Vì thế R18 báo đồng thời UNMAPPED_COMPANY và UNKNOWN_RULE. Nếu muốn liệt kê nhiều lỗi bên trong cùng cổng, cần mở rộng hợp đồng; không suy từ mã ưu tiên rằng các thuộc tính khác đã được xác nhận đúng.

```javascript
// SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
const assert = (v, m) => { if (!v) throw new Error(m); };
const eq = (a, b, m) => assert(a === b, `${m}: ${a} != ${b}`);
const trimSpace = x => x == null ? null : x.replace(/^ +| +$/g, '');
const nonempty = x => typeof x === 'string' && trimSpace(x).length > 0;
const mappings = [
  ['S4_A','100','FI_ABS_V1','0010','0010','M1'],
  ['S4_A','100','FI_SIGNED_V2','0010','0010','M1'],
  ['S4_A','100','FI_SIGNED_V2','A100','A100','M1'],
  ['LEGACY_B','200','LEGACY_DC_V1','10','0010','M1'],
  ['LEGACY_B','200','LEGACY_DC_V1','VN-01','A100','M1']
];
const data = [
  ['R01','S4_A','100','FI_ABS_V1',' 0010 ','0000001001','001','1200000','VND','S','N'],
  ['R02','S4_A','100','FI_ABS_V1','0010','0000001001','002','200000','VND','H','N'],
  ['R03','S4_A','100','FI_SIGNED_V2','0010','0000001002','001','-150000','VND','H','N'],
  ['R04','S4_A','100','FI_SIGNED_V2','0010','0000001003','001','-50000','VND','S','Y'],
  ['R05','S4_A','100','FI_SIGNED_V2','A100','0000001004','001','12345','USD','S','N'],
  ['R06','S4_A','100','FI_SIGNED_V2','A100','0000001005','001','-345','USD','H','N'],
  ['R07','LEGACY_B','200','LEGACY_DC_V1','10','L00001','001','75000','VND','S','N'],
  ['R08','LEGACY_B','200','LEGACY_DC_V1','VN-01','L00002','001','250','USD','H','N'],
  ['R09','S4_A','100','FI_ABS_V1','0010','0000001006','001','0','VND','H','N'],
  ['R10','LEGACY_B','200','LEGACY_DC_V1','10','L00003','001','25000','VND','H','N'],
  ['R11','LEGACY_B','200','LEGACY_DC_V1','0010','L00004','001','999','VND','S','N'],
  ['R12','S4_A','100','FI_ABS_V1','0010','0000001007','001','-100','VND','H','N'],
  ['R13','S4_A','100','FI_ABS_V1','0010','0000001008','001','500','VND','X','N'],
  ['R14','S4_A','100','FI_SIGNED_V2','0010','0000001009','001',null,'VND','H','N'],
  ['R15','S4_A','100','FI_SIGNED_V2','0010','0000001010','001','1000',null,'H','N'],
  ['R16','S4_A','100','FI_ABS_V1','0010','0000001011','001','200','VND','S','Y'],
  ['R17','S4_A','100','FI_SIGNED_V2','   ','0000001012','001','700','VND','S','N'],
  ['R18','S4_A','100','UNKNOWN','0010','0000001013','001','100','VND','S','N']
].map(([id,sys,client,contract,company,doc,item,amount,cur,dc,neg]) =>
  ({id,sys,client,contract,company,doc,item,amount,cur,dc,neg,ledger:'0L',year:2026}));

function modeOf(r) {
  if (r.sys === 'S4_A' && r.client === '100') {
    if (r.contract === 'FI_ABS_V1') return 'ABS_DC';
    if (r.contract === 'FI_SIGNED_V2') return 'SIGNED';
  }
  if (r.sys === 'LEGACY_B' && r.client === '200' && r.contract === 'LEGACY_DC_V1')
    return 'ABS_DC';
  return null;
}
function normalize(r, map = mappings) {
  const clean = trimSpace(r.company), mode = modeOf(r);
  const hits = map.filter(m => m[0] === r.sys && m[1] === r.client &&
    m[2] === r.contract && m[3] === clean && m[5] === 'M1');
  const keyStatus = [r.sys,r.client,r.contract,r.ledger,r.doc,r.item].every(nonempty)
    && r.year != null ? 'OK' : 'BAD_KEY';
  const companyStatus = clean == null || clean.length === 0 ? 'MISSING_COMPANY' :
    hits.length === 0 ? 'UNMAPPED_COMPANY' :
    hits.length !== 1 ? 'AMBIGUOUS_COMPANY' :
    hits[0][4] == null || hits[0][4].length !== 4 ? 'BAD_TARGET_COMPANY' : 'OK';
  // Typed-input adapter check: SQL AMOUNT_MINOR is already DECIMAL(19,0).
  assert(r.amount == null || /^-?\d+$/.test(r.amount), 'fixture amount is not an integer');
  const value = r.amount == null ? null : BigInt(r.amount);
  const amountStatus = mode == null ? 'UNKNOWN_RULE' :
    value == null ? 'MISSING_AMOUNT' :
    !['S','H'].includes(r.dc) ? 'BAD_DC' :
    !['N','Y'].includes(r.neg) ? 'BAD_NEG_FLAG' :
    mode === 'ABS_DC' && r.neg !== 'N' ? 'UNSUPPORTED_NEGATIVE_POSTING' :
    mode === 'ABS_DC' && value < 0n ? 'ABS_NEGATIVE' : 'OK';
  const currencyStatus = ['VND','USD'].includes(r.cur) ? 'OK' : 'BAD_CURRENCY';
  const statuses = {keyStatus,companyStatus,amountStatus,currencyStatus};
  const errors = Object.values(statuses).filter(x => x !== 'OK');
  const ready = errors.length === 0;
  const signed = !ready ? null : mode === 'SIGNED' || r.dc === 'S' ? value : -value;
  return {...r, clean,mode,statuses,errors,quality:ready?'READY':'QUARANTINE',
    companyCode:ready?hits[0][4]:null,signed,
    scale:r.cur==='VND'?0:r.cur==='USD'?2:null};
}
const key = r => JSON.stringify([r.sys,r.client,r.contract,r.ledger,
  r.companyCode,r.year,r.doc,r.item]);
function duplicates(rows) {
  const counts = new Map();
  for (const r of rows) counts.set(key(r),(counts.get(key(r))??0)+1);
  return [...counts.entries()].filter(([,n])=>n!==1);
}
const total = (rows,cur) => rows.filter(r=>r.cur===cur).reduce((a,r)=>a+r.signed,0n);
const fingerprint = r => JSON.stringify([r.companyCode,r.cur,r.signed.toString()]);
function mismatches(observed, expected) {
  assert(duplicates(observed).length === 0, 'duplicate observed canonical key');
  assert(duplicates(expected).length === 0, 'duplicate expected canonical key');
  const a = new Map(observed.map(r=>[key(r),fingerprint(r)]));
  const b = new Map(expected.map(r=>[key(r),fingerprint(r)]));
  return {
    missing:[...b.keys()].filter(k=>!a.has(k)),
    extra:[...a.keys()].filter(k=>!b.has(k)),
    changed:[...b.keys()].filter(k=>a.has(k)&&a.get(k)!==b.get(k))
  };
}
const audit = data.map(r=>normalize(r));
const ready = audit.filter(r=>r.quality==='READY');
const rejected = audit.filter(r=>r.quality==='QUARANTINE');
eq(audit.length,18,'audit row preservation');
eq(ready.length,10,'ready count'); eq(rejected.length,8,'quarantine count');
eq(duplicates(ready).length,0,'canonical uniqueness');
// Independent expected values: not calculated from normalize().
const expectedValues = [
  ['R01','0010','1200000'],['R02','0010','-200000'],['R03','0010','-150000'],
  ['R04','0010','-50000'],['R05','A100','12345'],['R06','A100','-345'],
  ['R07','0010','75000'],['R08','A100','-250'],['R09','0010','0'],['R10','0010','-25000']
];
const expected = expectedValues.map(([id,companyCode,v])=>
  ({...data.find(r=>r.id===id),companyCode,signed:BigInt(v)}));
const baseDiff = mismatches(ready,expected);
eq(baseDiff.missing.length+baseDiff.extra.length+baseDiff.changed.length,0,'oracle readback');
eq(total(ready,'VND'),850000n,'VND total');
eq(total(ready,'USD'),11750n,'USD total');
const expectedGroups = new Map([
  ['S4_A|100|FI_ABS_V1|0010|VND',[3,1000000n]],
  ['S4_A|100|FI_SIGNED_V2|0010|VND',[2,-200000n]],
  ['S4_A|100|FI_SIGNED_V2|A100|USD',[2,12000n]],
  ['LEGACY_B|200|LEGACY_DC_V1|0010|VND',[2,50000n]],
  ['LEGACY_B|200|LEGACY_DC_V1|A100|USD',[1,-250n]]
]);
const groups = new Map();
for (const r of ready) {
  const k = [r.sys,r.client,r.contract,r.companyCode,r.cur].join('|');
  const [n,v] = groups.get(k)??[0,0n]; groups.set(k,[n+1,v+r.signed]);
}
eq(groups.size,expectedGroups.size,'group count');
for (const [k,[n,v]] of expectedGroups) {
  eq(groups.get(k)?.[0],n,`count ${k}`); eq(groups.get(k)?.[1],v,`sum ${k}`);
}
const expectedErrors = {
  R11:['UNMAPPED_COMPANY'],R12:['ABS_NEGATIVE'],R13:['BAD_DC'],
  R14:['MISSING_AMOUNT'],R15:['BAD_CURRENCY'],R16:['UNSUPPORTED_NEGATIVE_POSTING'],
  R17:['MISSING_COMPANY'],R18:['UNMAPPED_COMPANY','UNKNOWN_RULE']
};
for (const r of rejected) {
  eq([...r.errors].sort().join('|'),[...expectedErrors[r.id]].sort().join('|'),`errors ${r.id}`);
  eq(r.signed,null,`no normalized money ${r.id}`);
}
// N1: universal H flip is wrong for already-signed amounts.
const doubleSigned = ready.map(r=>({...r,signed:r.dc==='H'?-BigInt(r.amount):BigInt(r.amount)}));
const n1 = mismatches(doubleSigned,expected);
eq(n1.changed.length,2,'double sign rows R03/R06');
eq(total(doubleSigned,'VND'),1150000n,'wrong VND');
eq(total(doubleSigned,'USD'),12440n,'wrong USD');
// N2: duplicate map is detected without making the audit row fan out.
const dupMap = [...mappings,[...mappings[0]]];
const n2 = data.map(r=>normalize(r,dupMap));
eq(n2.length,18,'duplicate mapping does not fan out');
eq(n2.find(r=>r.id==='R01').statuses.companyStatus,'AMBIGUOUS_COMPANY','map duplicate');
eq(n2.find(r=>r.id==='R01').signed,null,'no arbitrary MIN winner');
// N3: a new approved alias may collapse a business key after normalization.
const aliasMap = [...mappings,['LEGACY_B','200','LEGACY_DC_V1','010','0010','M1']];
const aliasRow = {...data.find(r=>r.id==='R07'),id:'X_ALIAS',company:'010'};
const n3 = [...ready,normalize(aliasRow,aliasMap)];
eq(duplicates(n3).length,1,'alias collision is a dataset failure');
// N4: losing a zero row leaves all money totals unchanged.
const n4 = ready.filter(r=>r.id!=='R09');
eq(total(n4,'VND'),850000n,'zero loss invisible in total');
eq(mismatches(n4,expected).missing.length,1,'zero row missing key');
// N5: compensating payload errors pass count, keys and group totals.
const n5 = ready.map(r=>({...r,signed:r.id==='R03'?-140000n:r.id==='R04'?-60000n:r.signed}));
eq(n5.length,10,'compensating count'); eq(total(n5,'VND'),850000n,'compensating total');
const d5 = mismatches(n5,expected);
eq(d5.missing.length+d5.extra.length,0,'compensating keys');
eq(d5.changed.length,2,'per-key payload still wrong');
// N6: whitespace and NULL are not automatically repaired.
eq(normalize({...data[0],company:'00 10'}).statuses.companyStatus,'UNMAPPED_COMPANY','inner space');
eq(normalize({...data[0],company:'\t0010\t'}).statuses.companyStatus,'UNMAPPED_COMPANY','tab not trimmed');
eq(normalize({...data[0],doc:null}).statuses.keyStatus,'BAD_KEY','null document');
eq(normalize({...data[0],amount:null}).signed,null,'unknown is not zero');
// N7: a mapping from a different client cannot be borrowed.
eq(normalize({...data[6],client:'201'}).statuses.companyStatus,'UNMAPPED_COMPANY','client scope');
eq(normalize({...data[6],client:'201'}).statuses.amountStatus,'UNKNOWN_RULE','rule scope');
console.log('ALL_SYNTHETIC_ASSERTIONS_PASSED');
console.log('audit=18 ready=10 quarantine=8; VND_minor=850000 USD_minor=11750');
console.log('negative_cases=N1,N2,N3,N4,N5,N6,N7; SAP_runtime=NOT_EXECUTED');
```

### 6.1 Cách đọc kết quả

Nếu mọi assert đạt, đầu ra mong đợi gồm `ALL_SYNTHETIC_ASSERTIONS_PASSED`, số dòng 18/10/8 và tổng VND/USD như bảng. N1 xác nhận quy tắc đổi dấu chung làm sai R03/R06. N2 phát hiện mapping trùng, N3 phát hiện alias collapse, N4 bắt mất dòng 0 và N5 bắt lỗi bù nhau. N6/N7 giữ ranh giới làm sạch và phạm vi nguồn.

Trong N1, tổng VND sai là `1150000`, cao hơn chuẩn `300000`; tổng USD sai là `12440`, cao hơn chuẩn `690`. Phần USD đúng của toàn fixture là `11750`, trong đó nhóm S4_A/A100 là `12000` và nhóm LEGACY_B/A100 là `-250`. Không nhầm tổng nhóm sai `12690` của riêng S4_A với tổng sai `12440` của toàn fixture.

N2/N3 dùng các bản sao mapping M1 giả định chỉ trong bộ nhớ để thử cổng lỗi; không cập nhật snapshot M1 đã chốt. Không có việc sửa dữ liệu nguồn trong các ca âm. Mỗi biến thể được dựng độc lập từ fixture gốc trong bộ nhớ; không cộng dồn N1 rồi N2 rồi N3. Kết quả PASS chỉ chứng minh các giả định và ca của oracle, chưa đủ chứng nhận toàn bộ miền DECIMAL(19,0), xử lý chuỗi Unicode hoặc engine HANA.

## 7. Sản phẩm mẫu: bộ SQL view và hồ sơ LAB-SIGN-COMPANY-M1

Nhóm xây dựng sản phẩm dữ liệu nhận 18 dòng ở mục 3 và mapping M1 gồm năm khóa đã duyệt. Yêu cầu là tạo lớp chuẩn hóa Nợ dương/Có âm của **đúng từng hợp đồng**, giữ company code có số 0 đầu và công khai các dòng chưa xử lý được. Sản phẩm đầu ra gồm SELECT audit/READY ở mục 4, hai truy vấn kiểm soát ở mục 5, oracle tự chứa ở mục 6 và phiếu kết luận ở mục 7.3; không có object SAP thật được tạo trong bài.

Chuỗi đầu-cuối là: chốt ba hợp đồng và M1 → giữ đủ raw → tra mapping có count → tính dấu cho các dòng vượt mọi cổng → kiểm audit 18=10+8 → kiểm canonical key và payload độc lập → so năm nhóm tiền → lập phiếu PASS tập con/HOLD batch. Nhờ đó người nhận biết cả kết quả có thể tái lập lẫn phần chưa đủ điều kiện, thay vì chỉ nhận một SELECT không có chuẩn đối chiếu.

### 7.1 Chuẩn bị trước khi mở editor

Chuẩn bị hợp đồng nguồn, snapshot mapping M1, danh sách cột được phép đọc, mốc dữ liệu và bảng expected độc lập. Chỉ dùng space và dữ liệu trong phạm vi được giao. Nếu không có quyền đọc metadata hoặc nguồn, nhờ người có quyền cung cấp bằng chứng phù hợp; không mở rộng quyền, dùng tài khoản khác hoặc bỏ cổng để thực hành cho xong.

Trên môi trường học tập được cấp phép riêng, người học có thể dùng Data Builder và SQL View editor để đưa phần thân SELECT vào một object mới, kiểm danh sách cột và kiểu đầu ra. Đây là mô tả runbook, **không phải yêu cầu chạy hoặc deploy** trong bài. Tham chiếu hướng dẫn tạo SQL view để đối chiếu tên nút với release đang dùng. [SAP: Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md).

Không nhầm Save với kiểm chứng dữ liệu. Tài liệu SAP phân biệt định nghĩa design-time được lưu trong repository và phiên bản runtime được tạo khi deploy. Bản SQL đã lưu không tự chứng minh người tiêu thụ đang dùng cùng phiên bản. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md).

### 7.2 Sáu lớp bằng chứng

| Lớp | Bằng chứng cần có | Giới hạn nếu chỉ có lớp này |
|---|---|---|
| Hợp đồng | Nguồn/object, mode dấu, đơn vị, grain, NEG và mapping M1 được duyệt | Chưa biết SQL triển khai có tuân theo không |
| Thiết kế | SQL, alias, danh sách cột, kiểu dữ liệu và phiên bản | Chưa biết runtime hoặc dữ liệu thật |
| Cú pháp/kiểu | Kết quả validate/kiểm cột trên môi trường hợp lệ | Không chứng minh dấu hoặc mapping đúng nghiệp vụ |
| Dòng | Raw→clean→canonical, SIGNED_MINOR, trạng thái từng cổng theo khóa | Chưa chứng minh đầy đủ tập nếu chỉ lấy mẫu |
| Tập/nhóm | 18/10/8, khóa trùng, thiếu/thừa, nhóm currency và payload diff | Cần cùng baseline và phạm vi nguồn |
| Tiêu thụ | Đúng object/version, mốc, currency/unit và quyền đọc cuối | Không suy từ preview của người modeler |

Nếu chỉ đọc preview một số dòng, ghi rõ đó là mẫu quan sát. Tất cả cổng bắt buộc của batch không được ký PASS từ một ảnh màn hình vài dòng. Với quy mô lớn, có thể thiết kế truy vấn chỉ đọc ở nơi quản lý dữ liệu để so khóa hai phía và tổng nhóm; không cần kéo toàn bộ dữ liệu nhạy cảm về máy cá nhân.

### 7.3 Phiếu kết luận tổng hợp

```text
Artifact: LAB-SIGN-COMPANY-M1
Evidence scope: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Source baseline: 18 rows as specified in lesson
Contracts: S4_A/100/FI_ABS_V1; S4_A/100/FI_SIGNED_V2;
           LEGACY_B/200/LEGACY_DC_V1
Mapping: M1; 5 scoped keys, each with one row
Audit rows: 18
Row status: READY=10; QUARANTINE=8
Ready normalized-key duplicates: 0
Expected/readback diff in ready subset: missing=0; extra=0; changed=0
Control: 0010/VND = 7 rows / 850000 minor
Control: A100/USD = 3 rows / 11750 minor
Unresolved labels: R11,R12,R13,R14,R15,R16,R17,R18
Conclusion: PASS for the synthetic 10-row normalization subset;
            HOLD for the complete original 18-row batch.
SAP SQL validation / runtime / downstream readback: NOT_EXECUTED
Next: resolve each exception under approved source/mapping contract;
      create new evidence version; rerun all mandatory controls.
```

Không thay lịch sử phiếu HOLD bằng một phiếu PASS cùng mã mà không ghi đã đổi gì. Ví dụ, bổ sung alias LEGACY_B/0010 sau khi chủ nguồn xác nhận sẽ tạo mapping M2 và một lần đối chiếu mới; không làm M1 bỗng có hiệu lực ngược trong bằng chứng đã chốt.

### 7.4 Vì sao chọn cấu trúc này?

| Lựa chọn thiết kế | Lý do | Trường hợp buộc giữ lại |
|---|---|---|
| Mode dấu gắn với source/client/contract | Tránh lấy semantics của nguồn khác hoặc đổi dấu hai lần | Bộ nguồn không có hợp đồng được xác nhận |
| Raw và normalized cùng tồn tại | Cho phép truy từ báo cáo về cách nguồn cung cấp | Raw đã mất số 0 hoặc mất dấu trước khi tới view |
| LEFT JOIN mapping có count theo khóa | Không làm mất dòng chưa map và không nhân dòng khi mapping trùng | MAP_COUNT khác 1 hoặc đích chưa được phê duyệt |
| Tách READY dòng và PASS tập | Một dòng hợp lệ vẫn có thể trùng khóa sau mapping; batch còn quarantine | Alias collapse, thiếu khóa, sai payload hoặc ngoại lệ chưa đóng |
| Tiền giữ số nguyên theo đơn vị xác nhận | Tách dấu khỏi định dạng và phép quy đổi currency | Chưa biết scale hoặc nguồn còn text không có quy tắc parse |

### 7.5 Tiêu chí nghiệm thu và nhánh ngoại lệ

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| 18 dòng gốc, ba hợp đồng đúng phạm vi và mapping M1 | Tạo audit rồi kiểm từng nhãn nguồn | Audit 18; READY 10; quarantine 8; không mất dòng vì chưa map |
| Tập READY R01–R10 và expected độc lập | So canonical key, currency và SIGNED_MINOR | Không thiếu/thừa/lặp/sai payload; VND=850000, USD=11750 minor theo hai nhóm company tương ứng |
| R03/R06 đã có dấu theo FI_SIGNED_V2 | Thử quy tắc sai H thì đổi dấu | Phát hiện hai payload sai, VND cao 300000 và USD-minor cao 690; không chấp nhận tổng mới |
| Một khóa mapping M1 có hai bản | Tra mapping qua lớp count trước join | Audit không fan-out; các dòng liên quan quarantine AMBIGUOUS_COMPANY, không chọn MIN làm quyết định |
| Alias được duyệt mới hội tụ cùng khóa R07 | Kiểm duy nhất sau canonical mapping | Dòng có thể READY nhưng tập FAIL do trùng khóa; không tự xóa bản bằng DISTINCT |
| Oracle PASS nhưng chưa có tenant/SQL validation, tám ngoại lệ còn mở | Lập phiếu bàn giao | PASS riêng 10 dòng tổng hợp; HOLD batch 18; SQL HANA/runtime/downstream vẫn NOT_EXECUTED |

**Ngoại lệ và cách đóng cổng:** Nếu owner chưa xác nhận một alias hoặc hợp đồng negative posting, giữ nguyên raw và mã lỗi, không lấy hình thức mã hay dấu tiền để đoán. Nếu owner xác nhận sửa, lập snapshot/hợp đồng và bằng chứng phiên bản mới, chạy lại mọi kiểm soát trên đúng baseline rồi liên kết với hồ sơ M1 cũ. Nếu trước view đã mất số 0 đầu hoặc đã ép số tiền NULL thành 0, trả phần thiếu bằng chứng về chủ nguồn; bản SQL không thể tự chứng minh khôi phục thông tin đó. Không gọi việc đủ mười READY là đã giải quyết tám ngoại lệ hoặc đã kiểm engine SAP.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Phép kiểm và cách sửa |
|---|---|---|
| H thì đổi dấu cho mọi dòng | R03/R06 chuyển âm thành dương | So theo khóa; chọn mode theo hợp đồng, giữ SIGNED nguyên trạng |
| ABS mọi amount trước khi xét DC | R04 mất ý nghĩa số âm ở SIGNED/NEG=Y | Giữ raw, kiểm negative posting theo hợp đồng, không sửa dấu tự động |
| ELSE của CASE mặc định là amount dương | R13 DC=X bị coi là Nợ | Cổng BAD_DC, normalized=NULL và owner xác minh |
| CAST mã công ty sang INTEGER | 0010 mất số 0; A100 không còn miền hợp lệ | Dùng chuỗi, đối chiếu raw/clean/map và giữ mã canonical bốn ký tự |
| LPAD mọi mã ngắn thành bốn chữ số | Một alias chưa duyệt bị gán nhầm pháp nhân | Chỉ map bằng snapshot đủ phạm vi; thiếu mapping thì HOLD |
| Join mapping chỉ theo company | Lấy mapping của client hoặc source khác | Khóa join đủ source/client/contract/company/version |
| Join trực tiếp bảng mapping chưa kiểm uniqueness | Tăng dòng và tiền khi có hai bản mapping | Đếm mapping, giữ một audit row/source row, reject ambiguity |
| Dùng MIN để chọn đích khi mapping mơ hồ | SQL cho một mã nhưng quyết định không có căn cứ | MIN chỉ là candidate chẩn đoán; count khác 1 phải quarantine |
| NULL amount/currency thành 0/VND | Dữ liệu chưa biết thành dữ liệu có vẻ hợp lệ | Cổng độc lập, giữ NULL raw và nguyên nhân |
| Loại dòng 0 hoặc DISTINCT đầu ra | Mất R09 hoặc che hai giao dịch hợp lệ bằng nhau | So khóa đầy đủ, count và payload; không dedup theo amount |
| Chỉ so tổng VND toàn công ty | Không thấy hai payload bù nhau ở R03/R04 | So giá trị theo khóa và nhóm đủ chiều |
| Gọi kết quả oracle là SAP đã chạy | Người đọc tin nhầm bằng chứng runtime | Ghi rõ IN_MEMORY, ghi NOT_EXECUTED cho phần chưa quan sát |

## Bài thực hành

Các bài độc lập. Không làm thay đổi fixture gốc, không thao tác SAP thật và không tạo bằng chứng runtime giả. Có thể tính trên giấy hoặc dùng các hàm của oracle trong bộ nhớ.

### Bài 1. Đọc đúng hợp đồng dấu

**Đầu vào:** R02, R03, R04 và R06. **Đầu ra cần nộp:** bảng gồm mode, số nguồn, SIGNED_MINOR, currency và lý do không hoặc có đổi dấu. Tính tác động sai nếu dùng quy tắc H thì đổi dấu cho R03/R06. Không tự diễn giải negative posting của mọi nguồn theo R04.

### Bài 2. Điều tra mapping chưa đủ

**Đầu vào:** R07 và R11, mapping M1. Một người đề xuất đổi mọi `0010` và `10` về cùng mã bằng CAST sang INTEGER rồi LPAD. **Đầu ra:** kết luận cho từng dòng, trường khóa mapping cần dùng, lý do không chấp nhận đề xuất và bằng chứng cần có để xử lý R11 mà không sửa M1 đã chốt.

### Bài 3. Bắt lỗi mà tổng tiền không thấy

**Đầu vào:** Mười dòng READY. Ca A bỏ R09. Ca B giữ đủ dòng nhưng thay R03=-140000 và R04=-60000. **Đầu ra:** count, tổng VND/USD, số khóa thiếu/thừa và số payload sai của từng ca; giải thích cổng nào phát hiện và tại sao các ca không được cộng dồn.

### Bài 4. Hai loại nhân dòng khác nhau

**Đầu vào:** Ca C thêm bản sao đúng hệt dòng mapping đầu tiên vào M1. Ca D giữ M1 gốc, bổ sung một alias M1 được duyệt `LEGACY_B/200/LEGACY_DC_V1/010→0010`, rồi thêm một dòng giống R07 nhưng COMPANY_RAW=010 và ROW_ID=X_ALIAS. **Đầu ra:** so sánh audit row preservation, trạng thái R01 hoặc X_ALIAS và cổng lỗi ở cấp mapping/tập khóa. Không dùng DISTINCT để gọi là đã giải quyết.

### Bài 5. Viết biên bản giới hạn bằng chứng

**Đầu vào:** Oracle gốc PASS; chưa có tenant, chưa validate SQL HANA, còn tám quarantine. **Đầu ra:** biên bản 5–8 dòng nêu phạm vi, mốc/mapping, 18/10/8, hai tổng theo currency, giới hạn và điều kiện nghiệm thu lại. Phải phân biệt PASS của phần tổng hợp trong bộ nhớ với HOLD của batch đầy đủ.

<details>
<summary>Đáp án gợi ý cho các bài thực hành</summary>

**Bài 1.** R02 ABS_DC: 200000 VND-minor→-200000; R03 SIGNED: -150000 giữ nguyên; R04 SIGNED/NEG=Y: -50000 giữ nguyên; R06 SIGNED: -345 USD-minor giữ nguyên. Đổi dấu theo H cho R03 làm tăng VND 300000; cho R06 làm tăng USD-minor 690. Vì R03/R06 đã có dấu, DC chỉ là thông tin cần giữ theo hợp đồng, không là lệnh nhân dấu lần nữa.

**Bài 2.** R07 READY/0010, R11 UNMAPPED_COMPANY trong đúng nguồn LEGACY_B/200/hợp đồng/M1. CAST/LPAD làm mất phân biệt alias gốc và không chứng minh alias được duyệt. Cần xác nhận mapping từ owner, tính tồn tại/hiệu lực/phê duyệt đích và uniqueness đủ khóa; nếu được chấp nhận thì lập M2, chạy lại trên baseline ghi rõ, không sửa lịch sử M1. Chưa có xác nhận thì R11 tiếp tục quarantine.

**Bài 3.** A: 9 dòng, VND=850000, USD=11750; thiếu 1 khóa R09, thừa 0, payload sai 0. B: 10 dòng, VND=850000, USD=11750; thiếu/thừa 0/0 nhưng payload sai 2. A cần kiểm hiện diện khóa, B cần so payload theo khóa. Các ca độc lập dùng cùng chuẩn R01–R10 nên xác định được phép kiểm nào phát hiện lỗi nào.

**Bài 4.** C: audit vẫn 18 dòng do mapping được nhóm trước join, R01 COMPANY_STATUS=AMBIGUOUS_COMPANY và SIGNED_MINOR=NULL; các dòng ABS_DC/0010 liên quan cũng bị chặn, không được chọn MIN làm đích hợp lệ. D: audit có 19 dòng nếu thêm dòng vào batch gốc, X_ALIAS đạt cổng dòng nhưng trùng khóa canonical với R07; cổng tập khóa FAIL. Lỗi C là số bản mapping theo một khóa, D là hai dòng nguồn hội tụ về cùng khóa đích. DISTINCT có thể che vấn đề mà không giải thích dòng nào là giao dịch hợp lệ.

**Bài 5.** Ví dụ: “LAB-SIGN-COMPANY-M1; fixture tổng hợp 18 dòng, mapping M1. Audit 18, READY 10, quarantine 8. READY có 0 khóa trùng và khớp oracle độc lập. 0010/VND=850000 minor; A100/USD=11750 minor. PASS riêng phép chuẩn hóa 10 dòng trong bộ nhớ; HOLD batch đầy đủ. SQL HANA/runtime/downstream chưa thực hiện. Owner xử lý ngoại lệ theo hợp đồng, lập phiên bản bằng chứng mới rồi đối chiếu lại đủ dòng/khóa/payload/currency.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng đều DC=H có thể cần hai cách xử lý dấu khác nhau?
2. Cần biết gì trước khi gọi một số âm với DC=S là lỗi?
3. Mã `0010` đã bị chuyển thành số 10 trước khi tới view. Có được khẳng định khôi phục bằng LPAD là đúng không?
4. Vì sao mapping count=1 và target dài bốn ký tự vẫn chưa thay phê duyệt master data?
5. READY dòng có bảo đảm khóa canonical duy nhất và batch đầy đủ không?
6. Tại sao so payload độc lập cần thiết ngay cả khi count/tập khóa/tổng nhóm đều khớp?
7. Oracle PASS chưa chứng minh những lớp nào của SQL view và báo cáo tiêu thụ?

<details>
<summary>Gợi ý trả lời</summary>

1. Một nguồn chứa độ lớn, nguồn khác đã chứa số có dấu; phải chọn theo hợp đồng nguồn/client/object/phiên bản chứ không theo DC riêng lẻ.
2. Cần field tiền nào, semantics đã ký, cờ negative posting, loại bút toán và quy tắc của đúng nguồn; không áp minh họa của payload hoặc một bảng cho mọi object.
3. Không. Thông tin đã mất và có thể có alias khác nhau; cần nguồn gốc/master mapping được xác nhận, không chỉ hình thức bốn chữ số.
4. Chiều dài và số dòng không chứng minh mã tồn tại, thuộc đúng pháp nhân, đúng hiệu lực hoặc được phép dùng. M1 trong bài đã giả định có xác nhận riêng; môi trường thật phải có bằng chứng đó.
5. Không. Alias collapse gây duplicate sau mapping; batch vẫn có tám quarantine. Cần các cổng tập, phạm vi và ngoại lệ riêng.
6. R03/R04 có thể sai bù nhau. Tổng đúng không chỉ ra từng bút toán đã được chuẩn hóa đúng dấu hoặc giữ đúng số tiền.
7. Chưa validate SQL HANA, kiểu output thực, quyền, hiệu năng, bản deploy, dữ liệu thật và đường đọc cuối. Chỉ có bằng chứng mô hình và phép tính tổng hợp trong bộ nhớ.

</details>

## Checklist nghiệm thu

- [ ] Có hợp đồng cho đúng nguồn/client/object/phiên bản và xác nhận nguồn tiền/currency/đơn vị.
- [ ] Quy ước dấu đích được viết rõ, không lẫn với cách trình bày doanh thu.
- [ ] ABS_DC và SIGNED là hai nhánh có miền dữ liệu, negative posting và ngoại lệ rõ ràng.
- [ ] COMPANY_RAW không bị cast sang số; COMPANY_CLEAN chỉ áp dụng phép làm sạch được duyệt.
- [ ] Mapping có snapshot, đủ khóa, uniqueness, đích hợp lệ và bằng chứng phê duyệt.
- [ ] Audit giữ đủ dòng và raw; mỗi cổng có trạng thái riêng, NULL không bị thay bằng dữ liệu đoán.
- [ ] Khóa canonical giữ nguồn/client/hợp đồng/ledger/company/năm/chứng từ/dòng đúng grain.
- [ ] Đã kiểm alias collapse sau mapping và không gộp hai giao dịch chỉ vì cùng số tiền.
- [ ] Đã đối chiếu dòng 0, số âm, negative posting và giá trị chưa biết.
- [ ] Đã so count/khóa/payload và tổng nhóm theo từng currency, không chỉ một tổng cuối.
- [ ] Tám ngoại lệ có nhãn, lý do và người xử lý; batch đầy đủ còn HOLD khi chưa giải quyết.
- [ ] Phiếu ghi rõ IN_MEMORY/NOT_EXECUTED; không tự mở downstream, triển khai hoặc tuyên bố đã nghiệm thu SAP thật.

## Tài liệu tham khảo

Các nguồn SAP chính thức được đối chiếu ngày **17/12/2026**. Nội dung sản phẩm chỉ được dùng trong phạm vi mô tả; fixture, mapping, ngưỡng và mã oracle là thiết kế học tập. Khi áp dụng thật, kiểm lại tài liệu đúng release, space type, object nguồn và quyền được cấp.

1. [Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md): bối cảnh editor, phần thân SQL và giới hạn loại space.
2. [SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md): tập cú pháp SQL Datasphere và biểu thức CASE.
3. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt định nghĩa design-time với bản runtime.
4. [Company Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/621c00a46ed247ffa5a2a311de7e3535/c5c2dc53b5ef424de10000000a174cb4.html): bản chất mã công ty bốn ký tự chữ/số.
5. [Character String Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/character-string-data-types): NVARCHAR trong SAP HANA Cloud.
6. [CAST Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/cast-function-data-type-conversion): chuyển kiểu tường minh, không phải khôi phục thông tin định danh đã mất.
7. [3641505 — Negative Posting Check for Posting APIs](https://userapps.support.sap.com/sap/support/knowledge/en/3641505): ví dụ đặc thù về số tiền, chỉ báo và negative posting; bài không thực hiện API posting hay thay cấu hình.
8. [2543121 — Debit/Credit indicator mismatch between ACDOCA and BSEG](https://userapps.support.sap.com/sap/support/knowledge/en/2543121): phần preview công khai ghi nhận điều kiện khác biệt chỉ báo; không dùng như tài liệu đầy đủ để tự suy công thức cho mọi bảng.
