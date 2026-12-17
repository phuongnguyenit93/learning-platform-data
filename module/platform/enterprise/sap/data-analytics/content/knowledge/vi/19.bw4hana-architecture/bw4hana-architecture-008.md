# Lập ánh xạ trường nguồn với InfoObject hoặc trường đích

> **Trọng tâm bài học:** Đặc tả ánh xạ từ dòng chứng từ nguồn tới InfoObject hoặc trường đích bằng grain, namespace, định dạng, dấu và tham chiếu tiền tệ/đơn vị có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chỉ tái sử dụng ngữ nghĩa khi có bằng chứng tương đương; phải đối chiếu từng khóa và payload trước khi dùng tổng tiền để kết luận mapping đúng.

## Mục tiêu học tập

- Phân biệt trường nguồn, trường đích, InfoObject, ý nghĩa nghiệp vụ và định dạng lưu trữ.
- Viết một dòng mapping có đủ grain, namespace, chuyển đổi, tham chiếu tiền tệ/đơn vị, xử lý thiếu dữ liệu và phép kiểm.
- Quyết định có lý do khi nào tái sử dụng InfoObject và khi nào giữ một trường độc lập.
- Giữ đúng khóa, dấu, độ chính xác và ngày khi ánh xạ dữ liệu từ nhiều hệ thống nguồn.
- Dùng fixture trong bộ nhớ để chứng minh một hợp đồng ánh xạ, kể cả ca bị từ chối, mà không gọi SAP.
- Nêu rõ phần nào mới được kiểm tra logic và phần nào còn cần xác minh trên metadata, transformation và runtime của landscape thật.

## 1. Bối cảnh và phạm vi

Một đường nối từ `CUSTOMER` sang một InfoObject khách hàng chỉ cho biết hai đầu của ánh xạ. Nó chưa trả lời khách hàng thuộc hệ thống nào, số `123` có đồng nhất với `0000000123` không, số tiền là tiền chứng từ hay tiền công ty, hoặc một dòng có ngày rỗng sẽ đi đâu. Một ánh xạ đủ dùng phải trả lời được những câu hỏi ấy bằng quy tắc và kết quả kiểm chứng.

Bài này thuộc phần Kiến trúc BW/4HANA của SAP Data Analytics. Điểm xuất phát là bản ghi trích xuất từ chứng từ SAP; điểm kết thúc là đặc tả trường đích đủ rõ để triển khai và đối chiếu trước khi đưa vào báo cáo. Mọi nguồn dữ liệu, mã đối tượng `Z*`, tên trường và con số trong tình huống đều là giả lập. Không có giả định rằng chúng tồn tại trong Business Content của một hệ thống cụ thể.

Phạm vi thực hành là một tập dòng chứng từ ở trạng thái snapshot. Không cấu hình DataSource, ADSO, transformation, DTP hoặc kết nối. Không chạy ABAP, SQL, SAP HANA, truy vấn BW, activate, transport hay triển khai. Chương trình JavaScript bên dưới chỉ chạy trên dữ liệu nhúng trong bộ nhớ. Nó không phải bản giả lập đầy đủ conversion exit, persistence, master data, cơ chế delta hay quyền truy cập BW.

## 2. Ánh xạ là một hợp đồng, không phải bảng đổi tên

### 2.1. Bốn lớp thông tin không được trộn

| Lớp | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Nghiệp vụ | Đại lượng hoặc thực thể này thực sự là gì? | Giá trị dòng chứng từ theo tiền chứng từ, không phải doanh thu đã ghi nhận |
| Định danh | Trong phạm vi nào một mã là duy nhất? | Khách hàng theo hệ thống nguồn và client |
| Biểu diễn | Dữ liệu được mã hóa thế nào? | Mã số dạng chuỗi, số tiền thập phân ở định dạng bên ngoài |
| Xử lý | Chuyển đổi, loại lỗi và cập nhật đích ra sao? | Chuẩn hóa mã số, áp dấu một lần, chặn ngày không hợp lệ |

`CHAR(10)` chỉ là một phần của lớp biểu diễn. Hai trường cùng `CHAR(10)` có thể lần lượt là khách hàng và nhà cung cấp. Ngược lại, hai biểu diễn `123` và `0000000123` có thể là cùng một khách hàng nếu hợp đồng nguồn xác nhận đó là mã số được phép chuẩn hóa trong cùng namespace.

SAP mô tả một quy tắc transformation bằng trường nguồn, loại quy tắc, trường đích, cách cập nhật key figure và xử lý tiền tệ/đơn vị. Direct Assignment, Constant, Formula, lookup và routine là các lựa chọn khác nhau; chọn được một lựa chọn chưa chứng minh ý nghĩa nghiệp vụ. Tài liệu cũng lưu ý Formula không tự kiểm tra kiểu kết quả với kiểu trường đích. Vì thế cần kiểm tra đặc tả và dữ liệu, không chỉ nhìn đường nối. [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf).

### 2.2. Mẫu một dòng mapping có thể kiểm thử

Một dòng mapping nên có các thông tin sau, dù được quản lý trong bảng hay công cụ mô hình hóa:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| ID quy tắc và phiên bản | Mã ổn định để liên kết ca kiểm thử, thay đổi và lỗi |
| Nguồn có định danh | Hệ thống, client, đối tượng trích xuất, tên và phiên bản trường |
| Đích có định danh | Đối tượng đích, tên trường, InfoObject nếu có |
| Định nghĩa nghiệp vụ | Ý nghĩa, grain, điều kiện áp dụng, chủ sở hữu xác nhận |
| Kiểu và miền | Độ dài, precision, scale, bộ mã, chữ hoa/thường |
| Quy tắc | Direct/constant/derive/lookup; công thức không mơ hồ |
| Phụ thuộc | Tiền tệ, đơn vị, khóa compound, ngày hiệu lực của lookup |
| Thiếu và lỗi | Phân biệt NULL, rỗng, initial, zero; chặn hay chấp nhận có cờ |
| Kiểm chứng | Đầu vào, kết quả đúng, điều kiện sai phải bị phát hiện |
| Truy vết | Khóa nguồn, dữ liệu thô được giữ ở đâu, phiên bản mapping |

Không chấp nhận câu “chuyển đổi theo chuẩn SAP” nếu chưa biết metadata, định dạng đầu vào và conversion routine thực tế. Câu đó chưa đủ để hai người triển khai cho cùng kết quả.

### 2.3. Grain trước, trường sau

Trong tình huống này, một dòng hợp lệ là **một dòng của một chứng từ, trong một năm tài chính, một công ty, một client và một hệ thống nguồn**. Khóa logic được giữ thành sáu thành phần:

```text
(sourceSystem, client, companyCode, fiscalYear, documentNumberInternal, item)
```

Không bỏ công ty hoặc năm chỉ vì fixture hiện tại ít dòng. Không dùng mỗi mã chứng từ. Không dùng ID dòng fixture `R01` làm khóa nghiệp vụ. ID đó chỉ giúp người học truy vết bài kiểm.

Một phép nối master data hay một quy tắc tách dòng có thể thay đổi số bản ghi. Bài này không có lookup, tách hay gộp: mỗi dòng được chấp nhận phải sinh đúng một dòng đích; mỗi dòng bị từ chối sinh đúng một kết quả lỗi và không sinh dòng đích. Nếu đổi hợp đồng sang một-nhiều, phải đổi kiểm chứng cardinality chứ không giữ tiêu chí một-một cũ.

### 2.4. Luồng kiểm chứng hợp đồng

```mermaid
flowchart TD
  A["Fixture nguồn và hợp đồng M008-v1"] --> B["Chốt grain và namespace"]
  B --> C["Đối chiếu ngữ nghĩa và metadata đích"]
  C --> D{"Bằng chứng tái sử dụng đủ?"}
  D -->|Có| E["Ghi ứng viên InfoObject và reference"]
  D -->|Chưa| F["Giữ field logic và điểm chưa xác minh"]
  E --> G["Áp quy tắc M01 đến M16 trong bộ nhớ"]
  F --> G
  G --> H{"Dòng đúng miền và đủ trường?"}
  H -->|Không| I["Giữ raw và mã lỗi xác định"]
  H -->|Có| J["So từng payload và khóa duy nhất"]
  J --> K["So bucket currency và material-unit"]
  K --> L["Bàn giao đặc tả cùng giới hạn chứng minh"]
  I --> L
```

Hai nhánh lựa chọn đích cùng chịu một hợp đồng nghiệp vụ; chọn field không miễn kiểm reference metadata. Sơ đồ mô tả quy trình rà soát logic, không phải pipeline đã được cấu hình hay chạy trên SAP. Kiểm batch trùng khóa ở J có thể chặn cả gói dù từng dòng riêng lẻ đúng miền.

## 3. Chọn InfoObject hoặc trường đích độc lập

### 3.1. Điều gì quyết định việc tái sử dụng?

Một InfoObject là ứng viên tốt khi nhóm dữ liệu cần ngữ nghĩa dùng chung và các thuộc tính mô hình BW phù hợp: mã và text thống nhất, thuộc tính master data, hierarchy, compounding, cách hiển thị hoặc các yêu cầu phân tích liên quan. Một trường độc lập có thể thích hợp cho dữ liệu thô, mã cục bộ chưa hài hòa hoặc thông tin kỹ thuật chưa có ngữ nghĩa chung. Đây là quyết định thiết kế của tình huống, không phải quy tắc bắt buộc mọi trường phải trở thành InfoObject.

Không tái sử dụng `0CUSTOMER` chỉ vì nhãn trường là Customer. Cần kiểm tra metadata thật và phạm vi nghiệp vụ: sold-to, payer và bên thụ hưởng không tự động là cùng một vai trò. Cũng không tự tạo một InfoObject mới cho mỗi alias nếu cùng một thực thể, cùng namespace và cùng chính sách master data đã được xác nhận.

| Câu hỏi | Nếu chưa có bằng chứng |
|---|---|
| Cùng thực thể và cùng vai trò nghiệp vụ? | Không gán chỉ theo tên gần giống |
| Cùng phạm vi duy nhất của khóa? | Giữ namespace, chưa gộp master data |
| Cùng định dạng nội bộ và conversion routine? | Lập ca kiểm tra cả đầu vào và giá trị sau chuyển đổi |
| Cùng chính sách chữ hoa/thường? | Không tự uppercase để cho vừa đích |
| Cùng ý nghĩa tiền, lượng và thời gian? | Tách trường cho đến khi xác nhận được |
| Các thuộc tính dùng chung có phù hợp? | Không mặc định inheritance kỹ thuật giải quyết bất đồng nghiệp vụ |

SAP phân biệt thuộc tính kỹ thuật được kế thừa từ reference InfoObject với các thiết lập ngữ nghĩa vận hành; cùng tham chiếu không có nghĩa mọi ý nghĩa sử dụng của hai trường là một. Đây là cơ sở để kiểm tra riêng tính tương thích kỹ thuật và sự tương đương nghiệp vụ. [SAP Help: Reference InfoObjects](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/04d9b11df00142b9b7a5e80ed2779df8.html).

### 3.2. Hai phương án biểu diễn cùng hợp đồng

Các tên `Z*` bên dưới chỉ là tên đề xuất cho bài tập; không phải hướng dẫn tạo đối tượng.

| Thành phần hợp đồng | Phương án InfoObject đề xuất | Phương án field-based | Điều phải giữ nguyên |
|---|---|---|---|
| Hệ thống nguồn | `ZSRC_SYS` | `SOURCE_SYSTEM` | Bộ mã nguồn rõ ràng |
| Client | `ZSRC_CLNT` | `SOURCE_CLIENT` | Không làm mất `100` và `200` |
| Công ty | `ZCOMPANY` | `COMPANY_CODE` | Không thay bằng tên công ty |
| Khách hàng cục bộ | `ZCUST_LOC`, nhận diện cùng nguồn/client | `CUSTOMER_LOCAL` cùng các trường namespace | Không khẳng định đã hài hòa khách hàng toàn doanh nghiệp |
| Vật tư | `ZMAT_LOC`, có chính sách phân biệt hoa/thường | `MATERIAL_LOCAL` | `a-01` khác `A-01` trong fixture |
| Ngày hạch toán | Time characteristic phù hợp sau xác minh | `POSTING_DAY` | Ngày hạch toán, không phải ngày chứng từ |
| Giá trị tiền chứng từ có dấu | `ZDOC_AMT` cùng tham chiếu currency phù hợp | `DOC_AMOUNT` và `DOC_CURRENCY` | Không gán nhãn tiền công ty hoặc tiền báo cáo |
| Số lượng có dấu | `ZDOC_QTY` cùng tham chiếu unit phù hợp | `DOC_QUANTITY` và `DOC_UNIT` | Không bỏ đơn vị |
| Truy vết mapping | Trường kỹ thuật hoặc mô hình thích hợp | `MAPPING_VERSION`, khóa nguồn | Không dùng text hiển thị làm khóa |

Compounding là cơ chế có thể cần để định danh duy nhất một characteristic. Việc chọn parent nào phải dựa trên namespace thật. Một chuỗi ghép tùy ý trong chương trình kiểm thử không chứng minh đã cấu hình compounding trong BW. Tài liệu General Settings cũng mô tả chính sách phân biệt chữ hoa/thường; cần kiểm tra chính sách của InfoObject ứng viên trước khi gán. [SAP Help: Editing General Settings](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/88a51330c046426091f3730d0c42c0de.html?version=latest).

Ở phương án field-based, giữ `DOC_AMOUNT` và một cột currency là cần nhưng chưa đủ: metadata tham chiếu và tính tương thích báo cáo phải được xác minh. SAP mô tả quan hệ key figure với currency/unit khi dùng InfoObject và các điều kiện tương thích cho field-based như cặp `CURR`/`CUKY`, `QUAN`/`UNIT` cùng tham chiếu và aggregation phù hợp. Không suy từ kiểu số JavaScript bên dưới sang khai báo kiểu vật lý của ADSO. [SAP Help: Currency Translation and Unit Conversion, SAP BW/4HANA 2023 SPS10, mục 3.4.3.4](https://help.sap.com/doc/24b2b055b00143c5bb552edff7cc57c4/2023.10/en-US/SAP_BW4HANA_en.pdf#page=155).

### 3.3. Không nhầm ba loại “tham chiếu”

- **Reference InfoObject:** chia sẻ các thuộc tính theo cơ chế mô hình của BW.
- **Trường tham chiếu tiền tệ/đơn vị:** cho biết số tiền hoặc số lượng đi với mã nào.
- **Khóa tham chiếu để lookup:** chỉ ra một bản ghi master data hoặc bảng ánh xạ nghiệp vụ.

Một amount có currency reference không có nghĩa đã thực hiện currency conversion. Một customer dùng reference InfoObject không có nghĩa đã được crosswalk giữa hai hệ thống. Một trường được association với InfoObject không chứng minh dữ liệu nguồn đã đúng định dạng nội bộ hoặc đã có master data hợp lệ.

## 4. Hợp đồng nguồn của tình huống M008

### 4.1. Dữ liệu và những giả định đã chốt

Nhóm phân tích nhận một bản xuất **giả lập** dòng chứng từ. Chỉ ba namespace được phép: `S4A/100`, `S4A/200`, `S4B/100`. Mã nguồn là nhãn fixture, không đại diện kết nối thật. Các dòng cùng nội dung ở hai nguồn vẫn là hai giao dịch độc lập; bài này không có cross-system deduplication.

Hợp đồng `M008-v1` quy định:

1. `company` là bốn chữ số dạng chuỗi; `fiscalYear` bốn chữ số, giữ nguyên từ nguồn. Không suy năm tài chính từ năm lịch.
2. `doc` là một đến mười chữ số. Chuẩn hóa thành chuỗi mười chữ số bằng đệm trái `0`. `item` là đúng ba chữ số. Không đổi sang kiểu số rồi làm mất định dạng.
3. `customer` là một đến mười chữ số, không NULL. Chuẩn hóa thành mười chữ số trong chính namespace. Không trim, uppercase hay đoán mã bị thiếu.
4. `material` là một mã có phân biệt hoa/thường, tối đa mười ký tự, chỉ chữ Latin, số và dấu gạch nối trong fixture. Không tự sửa `a-01` thành `A-01`.
5. `amount` là độ lớn không âm theo **đơn vị tiền đầy đủ ở định dạng bên ngoài**, dùng dấu chấm thập phân, không dấu phân cách hàng nghìn. `currency` bắt buộc. Không phải số CURR nội bộ chưa diễn giải của SAP.
6. `currency` phải là chuỗi mã thuộc bộ USD/EUR với tối đa hai số lẻ, JPY không có số lẻ, KWD tối đa ba số lẻ. Không nhận mảng hay object có thể bị JavaScript ép thành tên mã. Đây là bảng scale cố định cho fixture, không phải bản sao bảng customizing của landscape.
7. `quantity` là độ lớn không âm, tối đa ba số lẻ, đi cùng `unit` thuộc `KG` hoặc `EA`. Fixture cho phép phân số ở cả hai mã; nếu sản phẩm thật chỉ cho phép EA nguyên thì phải bổ sung quy tắc nghiệp vụ, không suy từ tên mã.
8. `dc` chỉ nhận `D` hoặc `C`. Trong **hợp đồng giả lập này**, D giữ dấu dương, C đổi dấu cả amount và quantity. Đây không phải khẳng định phổ quát về mọi extractor SAP hay mọi chỉ tiêu kế toán.
9. `postingDate` bắt buộc là ngày Gregory hợp lệ dạng `YYYYMMDD`, năm 1900–9999. `documentDate` cùng định dạng nếu có; chỉ NULL được phép biểu diễn “chưa có dữ liệu”. Chuỗi rỗng không tương đương NULL.
10. Snapshot không có delta/delete/before image, không có luồng replay vào persistence và không có conversion tỷ giá hoặc quy đổi đơn vị. Một batch có khóa nghiệp vụ lặp bị chặn để người sở hữu xử lý, không tự cộng hoặc chọn dòng cuối.

Thông tin giả định phải đi cùng mapping. Nếu nguồn thật trả số tiền đã có dấu, hợp đồng ở mục 8 không còn áp dụng nguyên trạng. Nếu nguồn thật trả định dạng nội bộ, phải xác minh conversion và currency shift của đường truyền thực tế trước khi so sánh.

### 4.2. Đặc tả nguồn rút gọn

| Trường | Miền nguồn của fixture | Vai trò |
|---|---|---|
| `id` | Nhãn như R01 | Chỉ để đối chiếu ca kiểm, không phải khóa chứng từ |
| `source`, `client` | Ba cặp được phép ở trên | Namespace |
| `company` | Chuỗi bốn chữ số | Thành phần khóa |
| `fiscalYear` | Chuỗi bốn chữ số | Thành phần khóa; không phải năm suy từ ngày |
| `doc`, `item` | Chuỗi số theo độ dài quy định | Thành phần khóa |
| `customer` | Mã số cục bộ | Định danh trong namespace |
| `material` | Mã phân biệt hoa/thường | Định danh cục bộ |
| `postingDate` | Ngày bắt buộc | Trục thời gian hạch toán |
| `documentDate` | Ngày hoặc NULL | Ngày chứng từ, khác ngày hạch toán |
| `amount`, `currency` | Chuỗi thập phân và mã tiền | Giá trị tiền chứng từ |
| `quantity`, `unit` | Chuỗi thập phân và đơn vị | Số lượng dòng |
| `dc` | D/C | Áp dấu theo hợp đồng đã chốt |

Một trường phải có một định nghĩa đủ cụ thể. Nhãn chung “Amount” không đủ để xác nhận dữ liệu phục vụ SAC, Datasphere, Business Data Cloud hay một BW Query. Đổi nơi tiêu thụ không tự chữa được việc mapping nhầm ngữ nghĩa ở tầng này.

## 5. Ma trận mapping M008-v1

### 5.1. Quy tắc chính

| Rule | Nguồn → đích logic | Quy tắc xác định | Lỗi và phép kiểm |
|---|---|---|---|
| M01 | `source`, `client` → `source`, `client` | Giữ nguyên nếu cặp thuộc allowlist | Ngoài allowlist: `E_SOURCE_NAMESPACE`; R16 |
| M02 | `company` → `company` | Giữ chuỗi đúng bốn chữ số | Sai miền: `E_COMPANY`; probe riêng |
| M03 | `fiscalYear` → `fiscalYear` | Giữ chuỗi đúng bốn chữ số | Sai miền: `E_FISCAL_YEAR`; không tự derive từ postingDate |
| M04 | `doc` → `doc` | Kiểm 1–10 chữ số, đệm trái đến 10 | `E_DOCUMENT`; đối chiếu khóa R01/R03 |
| M05 | `item` → `item` | Giữ đúng ba chữ số | `E_ITEM`; không bỏ leading zero |
| M06 | `customer` → `customer` | Bắt buộc; 1–10 chữ số, đệm trái đến 10 | `E_CUSTOMER_REQUIRED` hoặc `E_CUSTOMER_FORMAT`; R08/R15 |
| M07 | `material` → `material` | Giữ mã và case; không làm sạch ngầm | `E_MATERIAL`; R01 và R04 giữ khác nhau |
| M08 | `postingDate` → `postingDay` | Kiểm ngày thực, giữ YYYYMMDD | `E_POSTING_DATE`; R10 |
| M09 | `documentDate` → `documentDay`, `documentDateState` | NULL → NULL/UNKNOWN; ngày hợp lệ → ngày/KNOWN | Rỗng: `E_DOCUMENT_DATE_EMPTY`; sai ngày: `E_DOCUMENT_DATE`; R05/R12 |
| M10 | `currency` → `currency` | Bắt buộc, có trong bảng scale | `E_CURRENCY_REQUIRED` hoặc `E_CURRENCY_CODE`; R11 |
| M11 | `amount`, `currency`, `dc` → `amountMinor` | Parse chính xác theo scale rồi áp dấu một lần | `E_AMOUNT_FORMAT`, `E_AMOUNT_SCALE`, `E_DC`; R02/R06/R09/R14 |
| M12 | `quantity`, `unit`, `dc` → `qtyMilli`, `unit` | Parse tối đa 3 số lẻ, giữ unit, áp cùng dấu | `E_UNIT`, `E_QUANTITY_FORMAT`, `E_QUANTITY_SCALE`; R13 |
| M13 | Sáu trường khóa → `businessKey` | Tuple không mất thành phần | Không ghép tùy tiện bằng ký tự có thể xuất hiện trong mã |
| M14 | Namespace và customer → `customerKey` | Tuple `(source,client,customer)` | R01/R02 cùng customerKey; R03/R04 khác |
| M15 | Constant → `mappingVersion` | Chuỗi `M008-v1` | Kiểm ở mọi payload đích |
| M16 | Tập dòng hợp lệ → batch kiểm chứng | Không cho hai dòng cùng businessKey | `E_DUPLICATE_BUSINESS_KEY`; không silently overwrite |

`amountMinor` và `qtyMilli` là biểu diễn **dành cho oracle trong bộ nhớ**: tiền theo đơn vị nhỏ nhất của bảng fixture, lượng theo phần nghìn. Đây không phải định nghĩa trường tiền hoặc quantity nên tạo trực tiếp trên BW. Khi triển khai thật, phải chốt kiểu số và reference metadata của target, giới hạn giá trị và chuyển đổi giữa biểu diễn kiểm thử với giá trị được BW lưu/hiển thị.

### 5.2. Thứ tự kiểm tra và xử lý lỗi

Oracle kiểm tra một dòng theo thứ tự M01 đến M12; chỉ trả lỗi đầu tiên. Điều này làm kết quả xác định khi một dòng có nhiều sai sót. Trong fixture R08–R16, mỗi dòng được thiết kế chỉ gây một nguyên nhân chính để người học dễ cô lập lỗi. Một giải pháp thực tế có thể trả nhiều lỗi, nhưng phải công bố hợp đồng khác thay vì so sánh trực tiếp danh sách lỗi của hai cách.

Nếu một dòng lỗi, không tạo một phần payload hợp lệ. Kết quả lỗi giữ `id`, `code`, và đối tượng `raw` ban đầu để kiểm tra. Bài dùng dữ liệu giả không nhạy cảm; đối với dữ liệu thật, log lỗi và vùng cách ly phải tuân theo quyền truy cập, che giấu thông tin và thời hạn lưu phù hợp. Không đưa toàn bộ khách hàng hoặc số chứng từ thật vào log công khai.

Kiểm tra trùng khóa diễn ra sau mapping các dòng hợp lệ và trước khi coi batch đủ điều kiện bàn giao. Batch trùng bị chặn toàn bộ ở lớp kiểm chứng này. Bài không tự quyết định đây là hai bản ghi delta, hai lần gửi cùng giao dịch hay xung đột nguồn. Dấu D/C cũng không được dùng để đoán record mode.

### 5.3. NULL, blank, initial và zero

| Giá trị | Ý nghĩa trong fixture | Cách xử lý |
|---|---|---|
| `customer: null` | Thiếu khách hàng bắt buộc | Từ chối |
| `documentDate: null` | Chưa có ngày chứng từ | Chấp nhận, giữ trạng thái UNKNOWN |
| `documentDate: ""` | Sai hợp đồng đầu vào | Từ chối, không đổi thành NULL |
| `postingDate: "00000000"` | Không phải ngày hợp lệ trong hợp đồng này | Từ chối |
| `amount: "0.00"` | Giá trị tiền bằng không hợp lệ với USD | Chấp nhận và giữ dòng |
| `quantity: "0.000"` | Lượng bằng không | Chấp nhận và giữ dòng |
| Chuỗi `"0"` trong mã số | Một mã số theo miền đã chốt | Chuẩn hóa, không coi là thiếu chỉ vì truthy/falsy |

Bài không khẳng định NULL sẽ được lưu hoặc hiển thị nguyên vẹn trong mọi InfoObject/time characteristic. Đích logic `documentDay: null` ở oracle phải được ánh xạ sang chính sách đích đã xác nhận: giữ trường staging nullable, dùng cờ trạng thái riêng, hoặc phương án khác được chấp thuận. Không tự dùng ngày `19000101`, ngày hiện tại hay giá trị initial để che dữ liệu thiếu.

## 6. Fixture: 16 dòng để chứng minh và phản chứng

### 6.1. Đọc dữ liệu trước khi xem kết quả

Bảy dòng R01–R07 hợp lệ theo hợp đồng. R08–R16 là các ca lỗi có chủ đích. Các dòng lỗi là bản biến thể của R01 với số chứng từ riêng để không vô tình tạo lỗi trùng khóa. Dữ liệu đầy đủ nằm trong chương trình ở mục 8; hai bảng sau giúp tự tính bằng tay.

Các trường mặc định nếu không ghi khác: `source=S4A`, `client=100`, `company=1000`, `fiscalYear=2026`, `item=001`, `postingDate=20261215`, `documentDate=20261214`, `material=a-01`. Không dùng bảng rút gọn thay cho fixture đầy đủ khi chạy test.

| ID | Khác biệt namespace/khóa | Customer nguồn | Amount | Currency | Quantity | Unit | D/C |
|---|---|---|---:|---|---:|---|---|
| R01 | doc 900001 | 123 | 100.25 | USD | 2.500 | KG | D |
| R02 | doc 900001, item 002 | 0000000123 | 20.25 | USD | 0.500 | KG | C |
| R03 | S4B/100, doc 900001 | 123 | 100.25 | USD | 2.500 | KG | D |
| R04 | S4A/200, doc 900001, material A-01 | 123 | 50.00 | EUR | 1.000 | EA | D |
| R05 | doc 900002, fiscalYear 2024, postingDate 20240229, documentDate NULL, material A-01 | 99 | 500 | JPY | 3.000 | EA | D |
| R06 | doc 900003 | 100 | 1.125 | KWD | 0.125 | KG | C |
| R07 | doc 900004 | 100 | 0.00 | USD | 0.000 | KG | D |

| ID | Thay đổi so với bản nền R01 | Mục đích |
|---|---|---|
| R08 | doc 900008; customer NULL | Không tạo mã khách hàng giả |
| R09 | doc 900009; amount 12.345, USD | Không làm tròn ngầm |
| R10 | doc 900010; postingDate 20260229 | Độ dài đúng nhưng ngày không tồn tại |
| R11 | doc 900011; currency NULL | Không suy currency từ công ty |
| R12 | doc 900012; documentDate chuỗi rỗng | Phân biệt blank và NULL |
| R13 | doc 900013; unit NULL | Quantity không được mất đơn vị |
| R14 | doc 900014; amount -7.00 | Không nhận độ lớn âm rồi áp dấu lần hai |
| R15 | doc 900015; customer 12345678901 | Không cắt mã quá dài |
| R16 | doc 900016; source S4X | Namespace ngoài hợp đồng |

### 6.2. Cách tự dự đoán trước khi đối chiếu

Trước khi đọc mục 7, ghi riêng tập ID accepted/rejected, khóa của R01–R04, trạng thái ngày của R05 và các bucket tiền/lượng. Bài thực hành 1 ở cuối bài yêu cầu đúng sản phẩm tính tay đó; các câu hỏi tự kiểm tra giúp kiểm lại lý do. Đừng lấy đầu ra mapper để sinh đáp án cho chính mapper.

## 7. Đáp án độc lập và các bất biến

### 7.1. Kết quả từng dòng, không chỉ tổng

Các giá trị `amountMinor` bên dưới là số nguyên theo currency của chính dòng; `qtyMilli` là phần nghìn đơn vị. Khách hàng và document sau chuẩn hóa vẫn là chuỗi.

| ID | Customer nội bộ | Document nội bộ | Posting day | Document day / trạng thái | Amount minor | Currency | Qty milli | Material / Unit |
|---|---|---|---|---|---:|---|---:|---|
| R01 | 0000000123 | 0000900001 | 20261215 | 20261214 / KNOWN | 10025 | USD | 2500 | a-01 / KG |
| R02 | 0000000123 | 0000900001 | 20261215 | 20261214 / KNOWN | -2025 | USD | -500 | a-01 / KG |
| R03 | 0000000123 | 0000900001 | 20261215 | 20261214 / KNOWN | 10025 | USD | 2500 | a-01 / KG |
| R04 | 0000000123 | 0000900001 | 20261215 | 20261214 / KNOWN | 5000 | EUR | 1000 | A-01 / EA |
| R05 | 0000000099 | 0000900002 | 20240229 | NULL / UNKNOWN | 500 | JPY | 3000 | A-01 / EA |
| R06 | 0000000100 | 0000900003 | 20261215 | 20261214 / KNOWN | -1125 | KWD | -125 | a-01 / KG |
| R07 | 0000000100 | 0000900004 | 20261215 | 20261214 / KNOWN | 0 | USD | 0 | a-01 / KG |

| ID bị từ chối | Mã lỗi đầu tiên phải nhận |
|---|---|
| R08 | E_CUSTOMER_REQUIRED |
| R09 | E_AMOUNT_SCALE |
| R10 | E_POSTING_DATE |
| R11 | E_CURRENCY_REQUIRED |
| R12 | E_DOCUMENT_DATE_EMPTY |
| R13 | E_UNIT |
| R14 | E_AMOUNT_FORMAT |
| R15 | E_CUSTOMER_FORMAT |
| R16 | E_SOURCE_NAMESPACE |

Kiểm tra R01: businessKey là tuple `S4A,100,1000,2026,0000900001,001`; customerKey là `S4A,100,0000000123`. R02 chỉ khác item trong businessKey và vẫn cùng customerKey. R03 khác source; R04 khác client. Không có cơ sở trong bài để gộp ba customerKey này thành một khách hàng toàn doanh nghiệp.

### 7.2. Các tổng kiểm soát tách theo ý nghĩa

| Currency | Số dòng hợp lệ | Tổng minor | Giá trị tiền đầy đủ |
|---|---:|---:|---:|
| USD | 4 | 18025 | 180.25 USD |
| EUR | 1 | 5000 | 50.00 EUR |
| JPY | 1 | 500 | 500 JPY |
| KWD | 1 | -1125 | -1.125 KWD |

| Material / Unit | Số dòng hợp lệ | Tổng milli | Lượng theo unit |
|---|---:|---:|---:|
| a-01 / KG | 5 | 4375 | 4.375 KG |
| A-01 / EA | 2 | 4000 | 4.000 EA |

Tổng USD: `10025 - 2025 + 10025 + 0 = 18025`. Tổng lượng a-01/KG: `2500 - 500 + 2500 - 125 + 0 = 4375`. Hai tổng này là kiểm soát của fixture, không phải chứng minh chỉ tiêu doanh thu hoặc tồn kho có thể cộng trên mọi chiều phân tích.

Không có một “grand total tiền” bằng cách cộng bốn dòng currency. Không gộp hai material chỉ vì uppercase cho ra cùng chuỗi. Nếu cần báo cáo một currency chung, phải bổ sung loại tỷ giá, ngày tỷ giá, nguồn tỷ giá, chính sách thiếu tỷ giá và rounding, đồng thời giữ giá trị tiền chứng từ ban đầu. Đổi nhãn USD thành EUR không phải conversion.

### 7.3. Bộ bất biến phải cùng đúng

- Có đúng 16 kết quả phân loại: 7 accepted và 9 rejected; không mất hoặc sinh thêm ID.
- Mỗi ID xuất hiện đúng một lần trong tập đầu vào và tập kết quả.
- Mọi payload accepted đúng toàn bộ trường, không chỉ amount.
- Mỗi rejected có đúng mã lỗi dự kiến, còn nguyên raw đầu vào và không có payload đích.
- Mọi businessKey accepted duy nhất trong batch; mọi thành phần namespace còn nguyên.
- R07 tồn tại dù các số đều bằng zero.
- R05 giữ NULL và UNKNOWN, không rơi vào nhóm ngày hạch toán của 2026.
- Dấu được áp đúng một lần; KWD giữ ba chữ số thập phân, JPY không bị chia 100.
- Từng bucket tiền và từng bucket material/unit đúng số dòng và tổng.
- Đầu vào không bị sửa khi mapping; raw có thể truy vết về đúng fixture.

Một tổng đúng có thể che hai sai sót bù trừ. Đổi amount của R01 tăng 100 minor và R03 giảm 100 minor giữ tổng USD, nhưng payload-by-ID phải thất bại. Bỏ R07 giữ nguyên mọi tổng nhưng làm sai tập khóa và số dòng. Vì thế không bỏ qua đối chiếu cấp dòng.

## 8. Oracle xác định chạy hoàn toàn trong bộ nhớ

### 8.1. Cách dùng và cách đọc

Đoạn JavaScript sau tự chứa, dùng JavaScript hiện đại có `BigInt`. Có thể chạy nguyên khối trong một môi trường Node.js đã được cho phép hoặc một sandbox JavaScript tương thích. Không cần package ngoài, không có network, file I/O, credential, SAP endpoint hoặc câu SQL. Đầu ra `PASS` chỉ chứng minh fixture và hợp đồng logic ở bài này, không chứng minh transformation SAP đã chạy.

Có ba phần tách biệt: fixture nguồn, hàm mapping và expected literal. Expected literal được ghi độc lập theo bảng ở mục 7, không gọi lại mapper để tự sinh đáp án. Các kiểm thử phản chứng cố ý thay kết quả hoặc dữ liệu để bảo đảm phép kiểm bắt được lỗi thường gặp.

```javascript
// M008_ORACLE_BEGIN
"use strict";
const fail = code => { throw new Error(code); };
const check = (ok, code) => { if (!ok) fail(code); };
const stable = value => {
  if (typeof value === "bigint") return "bigint(" + value.toString() + ")";
  if (Array.isArray(value)) return "[" + value.map(stable).join(",") + "]";
  if (value !== null && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(k =>
      JSON.stringify(k) + ":" + stable(value[k])).join(",") + "}";
  }
  return JSON.stringify(value);
};
const same = (got, expected, code) => check(stable(got) === stable(expected), code);
const throwsCode = (fn, code) => {
  try { fn(); } catch (error) { same(error.message, code, "WRONG_ERROR_" + code); return; }
  fail("MISSING_ERROR_" + code);
};
const base = {
  source:"S4A", client:"100", company:"1000", fiscalYear:"2026",
  doc:"900001", item:"001", customer:"123", material:"a-01",
  postingDate:"20261215", documentDate:"20261214",
  amount:"100.25", currency:"USD", quantity:"2.500", unit:"KG", dc:"D"
};
const row = (id, changes = {}) => ({...base, id, ...changes});
const fixture = [
  row("R01"),
  row("R02", {item:"002", customer:"0000000123", amount:"20.25", quantity:"0.500", dc:"C"}),
  row("R03", {source:"S4B"}),
  row("R04", {client:"200", amount:"50.00", currency:"EUR", quantity:"1.000", unit:"EA", material:"A-01"}),
  row("R05", {doc:"900002", fiscalYear:"2024", customer:"99", postingDate:"20240229",
    documentDate:null, amount:"500", currency:"JPY", quantity:"3.000", unit:"EA", material:"A-01"}),
  row("R06", {doc:"900003", customer:"100", amount:"1.125", currency:"KWD", quantity:"0.125", dc:"C"}),
  row("R07", {doc:"900004", customer:"100", amount:"0.00", quantity:"0.000"}),
  row("R08", {doc:"900008", customer:null}),
  row("R09", {doc:"900009", amount:"12.345"}),
  row("R10", {doc:"900010", postingDate:"20260229"}),
  row("R11", {doc:"900011", currency:null}),
  row("R12", {doc:"900012", documentDate:""}),
  row("R13", {doc:"900013", unit:null}),
  row("R14", {doc:"900014", amount:"-7.00"}),
  row("R15", {doc:"900015", customer:"12345678901"}),
  row("R16", {doc:"900016", source:"S4X"})
];
const before = stable(fixture);
const scales = {USD:2, EUR:2, JPY:0, KWD:3};
const namespaces = new Set(["S4A/100", "S4A/200", "S4B/100"]);
const digits = (v, n, code) => {
  check(typeof v === "string" && new RegExp("^[0-9]{" + n + "}$").test(v), code);
  return v;
};
const padded = (v, size, code) => {
  check(typeof v === "string" && new RegExp("^[0-9]{1," + size + "}$").test(v), code);
  return v.padStart(size, "0");
};
function validDay(v) {
  if (typeof v !== "string" || !/^[0-9]{8}$/.test(v)) return false;
  const y = Number(v.slice(0,4)), m = Number(v.slice(4,6)), d = Number(v.slice(6,8));
  if (y < 1900 || y > 9999 || m < 1 || m > 12) return false;
  const leap = y % 400 === 0 || (y % 4 === 0 && y % 100 !== 0);
  const days = [31, leap ? 29 : 28, 31,30,31,30,31,31,30,31,30,31];
  return d >= 1 && d <= days[m-1];
}
function magnitude(v, scale, prefix) {
  check(typeof v === "string" && /^[0-9]+(?:\.[0-9]+)?$/.test(v), prefix + "_FORMAT");
  const [whole, fraction = ""] = v.split(".");
  check(fraction.length <= scale, prefix + "_SCALE");
  const integer = BigInt(whole) * (10n ** BigInt(scale));
  return integer + BigInt(fraction.padEnd(scale, "0") || "0");
}
const businessKey = t => JSON.stringify([t.source,t.client,t.company,t.fiscalYear,t.doc,t.item]);
const customerKey = t => JSON.stringify([t.source,t.client,t.customer]);
function mapOne(r) {
  check(typeof r.source === "string" && typeof r.client === "string" &&
    namespaces.has(r.source + "/" + r.client), "E_SOURCE_NAMESPACE");
  const company = digits(r.company, 4, "E_COMPANY");
  const fiscalYear = digits(r.fiscalYear, 4, "E_FISCAL_YEAR");
  const doc = padded(r.doc, 10, "E_DOCUMENT");
  const item = digits(r.item, 3, "E_ITEM");
  check(r.customer !== null && r.customer !== undefined, "E_CUSTOMER_REQUIRED");
  const customer = padded(r.customer, 10, "E_CUSTOMER_FORMAT");
  check(typeof r.material === "string" && /^[A-Za-z0-9-]{1,10}$/.test(r.material), "E_MATERIAL");
  check(validDay(r.postingDate), "E_POSTING_DATE");
  check(r.documentDate !== "", "E_DOCUMENT_DATE_EMPTY");
  check(r.documentDate === null || validDay(r.documentDate), "E_DOCUMENT_DATE");
  check(r.currency !== null && r.currency !== undefined && r.currency !== "", "E_CURRENCY_REQUIRED");
  check(typeof r.currency === "string" && Object.prototype.hasOwnProperty.call(scales, r.currency), "E_CURRENCY_CODE");
  const amount = magnitude(r.amount, scales[r.currency], "E_AMOUNT");
  check(r.dc === "D" || r.dc === "C", "E_DC");
  check(r.unit === "KG" || r.unit === "EA", "E_UNIT");
  const qty = magnitude(r.quantity, 3, "E_QUANTITY");
  const sign = r.dc === "D" ? 1n : -1n;
  const t = {
    id:r.id, source:r.source, client:r.client, company, fiscalYear, doc, item, customer,
    material:r.material, postingDay:r.postingDate, documentDay:r.documentDate,
    documentDateState:r.documentDate === null ? "UNKNOWN" : "KNOWN",
    amountMinor:amount * sign, currency:r.currency, qtyMilli:qty * sign,
    unit:r.unit, mappingVersion:"M008-v1"
  };
  return {...t, businessKey:businessKey(t), customerKey:customerKey(t)};
}
function classify(rows) {
  check(new Set(rows.map(r => r.id)).size === rows.length, "E_DUPLICATE_FIXTURE_ID");
  return rows.map(raw => {
    try { return {id:raw.id, kind:"accepted", target:mapOne(raw)}; }
    catch (error) {
      if (!/^E_/.test(error.message)) throw error;
      return {id:raw.id, kind:"rejected", code:error.message, raw:{...raw}};
    }
  });
}
function uniqueBusinessKeys(targets) {
  check(new Set(targets.map(t => t.businessKey)).size === targets.length, "E_DUPLICATE_BUSINESS_KEY");
}
const expected = [
  {id:"R01",source:"S4A",client:"100",company:"1000",fiscalYear:"2026",doc:"0000900001",item:"001",customer:"0000000123",material:"a-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:10025n,currency:"USD",qtyMilli:2500n,unit:"KG",mappingVersion:"M008-v1",businessKey:'["S4A","100","1000","2026","0000900001","001"]',customerKey:'["S4A","100","0000000123"]'},
  {id:"R02",source:"S4A",client:"100",company:"1000",fiscalYear:"2026",doc:"0000900001",item:"002",customer:"0000000123",material:"a-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:-2025n,currency:"USD",qtyMilli:-500n,unit:"KG",mappingVersion:"M008-v1",businessKey:'["S4A","100","1000","2026","0000900001","002"]',customerKey:'["S4A","100","0000000123"]'},
  {id:"R03",source:"S4B",client:"100",company:"1000",fiscalYear:"2026",doc:"0000900001",item:"001",customer:"0000000123",material:"a-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:10025n,currency:"USD",qtyMilli:2500n,unit:"KG",mappingVersion:"M008-v1",businessKey:'["S4B","100","1000","2026","0000900001","001"]',customerKey:'["S4B","100","0000000123"]'},
  {id:"R04",source:"S4A",client:"200",company:"1000",fiscalYear:"2026",doc:"0000900001",item:"001",customer:"0000000123",material:"A-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:5000n,currency:"EUR",qtyMilli:1000n,unit:"EA",mappingVersion:"M008-v1",businessKey:'["S4A","200","1000","2026","0000900001","001"]',customerKey:'["S4A","200","0000000123"]'},
  {id:"R05",source:"S4A",client:"100",company:"1000",fiscalYear:"2024",doc:"0000900002",item:"001",customer:"0000000099",material:"A-01",postingDay:"20240229",documentDay:null,documentDateState:"UNKNOWN",amountMinor:500n,currency:"JPY",qtyMilli:3000n,unit:"EA",mappingVersion:"M008-v1",businessKey:'["S4A","100","1000","2024","0000900002","001"]',customerKey:'["S4A","100","0000000099"]'},
  {id:"R06",source:"S4A",client:"100",company:"1000",fiscalYear:"2026",doc:"0000900003",item:"001",customer:"0000000100",material:"a-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:-1125n,currency:"KWD",qtyMilli:-125n,unit:"KG",mappingVersion:"M008-v1",businessKey:'["S4A","100","1000","2026","0000900003","001"]',customerKey:'["S4A","100","0000000100"]'},
  {id:"R07",source:"S4A",client:"100",company:"1000",fiscalYear:"2026",doc:"0000900004",item:"001",customer:"0000000100",material:"a-01",postingDay:"20261215",documentDay:"20261214",documentDateState:"KNOWN",amountMinor:0n,currency:"USD",qtyMilli:0n,unit:"KG",mappingVersion:"M008-v1",businessKey:'["S4A","100","1000","2026","0000900004","001"]',customerKey:'["S4A","100","0000000100"]'}
];
const expectedErrors = [
  ["R08","E_CUSTOMER_REQUIRED"],["R09","E_AMOUNT_SCALE"],["R10","E_POSTING_DATE"],
  ["R11","E_CURRENCY_REQUIRED"],["R12","E_DOCUMENT_DATE_EMPTY"],["R13","E_UNIT"],
  ["R14","E_AMOUNT_FORMAT"],["R15","E_CUSTOMER_FORMAT"],["R16","E_SOURCE_NAMESPACE"]
];
const result = classify(fixture);
const accepted = result.filter(r => r.kind === "accepted").map(r => r.target);
const rejected = result.filter(r => r.kind === "rejected");
function assertPayloads(targets) {
  const sorted = [...targets].sort((a,b) => a.id.localeCompare(b.id));
  same(sorted, expected, "E_PAYLOAD_MISMATCH");
}
function buckets(targets, keyFn, valueField) {
  const out = {};
  for (const t of targets) {
    const key = keyFn(t);
    if (!Object.prototype.hasOwnProperty.call(out, key)) out[key] = {count:0, sum:0n};
    out[key].count += 1;
    out[key].sum += t[valueField];
  }
  return out;
}
same(result.map(r => r.id), fixture.map(r => r.id), "RESULT_ID_COVERAGE");
same([accepted.length,rejected.length], [7,9], "CLASSIFICATION_COUNTS");
assertPayloads(accepted);
same(rejected.map(r => [r.id,r.code]), expectedErrors, "ERRORS_BY_ID");
for (const r of rejected) {
  same(r.raw, fixture.find(f => f.id === r.id), "RAW_PRESERVATION_" + r.id);
  check(!Object.prototype.hasOwnProperty.call(r, "target"), "REJECT_HAS_TARGET");
}
uniqueBusinessKeys(accepted);
const currencyBuckets = ts => buckets(ts, t => t.currency, "amountMinor");
same(currencyBuckets(accepted), {
  USD:{count:4,sum:18025n},EUR:{count:1,sum:5000n},
  JPY:{count:1,sum:500n},KWD:{count:1,sum:-1125n}
}, "CURRENCY_BUCKETS");
same(buckets(accepted, t => JSON.stringify([t.material,t.unit]), "qtyMilli"), {
  '["a-01","KG"]':{count:5,sum:4375n},
  '["A-01","EA"]':{count:2,sum:4000n}
}, "MATERIAL_UNIT_BUCKETS");
same(stable(fixture), before, "INPUT_MUTATED");
// Phản chứng 1: hai sai số bù nhau vẫn qua tổng USD, nhưng không qua payload.
const offset = accepted.map(t => ({...t}));
offset[0].amountMinor += 100n;
offset[2].amountMinor -= 100n;
same(currencyBuckets(offset), currencyBuckets(accepted), "OFFSET_SHOULD_KEEP_BUCKETS");
throwsCode(() => assertPayloads(offset), "E_PAYLOAD_MISMATCH");
// Phản chứng 2: bỏ dòng zero giữ tổng số tiền, nhưng sai tập dòng.
const withoutZero = accepted.filter(t => t.id !== "R07");
same(currencyBuckets(withoutZero).USD.sum, 18025n, "ZERO_SHOULD_KEEP_SUM");
throwsCode(() => assertPayloads(withoutZero), "E_PAYLOAD_MISMATCH");
// Phản chứng kiểu: chuỗi nhìn giống BigInt vẫn không phải số tiền hợp lệ.
const wrongType = accepted.map(t => ({...t}));
wrongType[0].amountMinor = "10025n";
throwsCode(() => assertPayloads(wrongType), "E_PAYLOAD_MISMATCH");
// Phản chứng 3: thêm bản sao giao dịch, dù ID fixture khác, vẫn bị chặn.
const duplicate = classify([fixture[0], {...fixture[0],id:"COPY"}]);
throwsCode(() => uniqueBusinessKeys(duplicate.map(r => r.target)), "E_DUPLICATE_BUSINESS_KEY");
// Các probe miền: không dựa vào coercion, parseFloat hoặc Date tự sửa ngày.
throwsCode(() => mapOne({...fixture[0], company:"100"}), "E_COMPANY");
throwsCode(() => mapOne({...fixture[0], fiscalYear:"26"}), "E_FISCAL_YEAR");
throwsCode(() => mapOne({...fixture[0], doc:"12345678901"}), "E_DOCUMENT");
throwsCode(() => mapOne({...fixture[0], item:"1"}), "E_ITEM");
throwsCode(() => mapOne({...fixture[0], material:"a 01"}), "E_MATERIAL");
throwsCode(() => mapOne({...fixture[0], customer:" 123"}), "E_CUSTOMER_FORMAT");
throwsCode(() => mapOne({...fixture[0], documentDate:undefined}), "E_DOCUMENT_DATE");
throwsCode(() => mapOne({...fixture[0], documentDate:"20260431"}), "E_DOCUMENT_DATE");
throwsCode(() => mapOne({...fixture[0], postingDate:"00000000"}), "E_POSTING_DATE");
throwsCode(() => mapOne({...fixture[0], amount:"1e3"}), "E_AMOUNT_FORMAT");
throwsCode(() => mapOne({...fixture[0], amount:"1,000.00"}), "E_AMOUNT_FORMAT");
throwsCode(() => mapOne({...fixture[0], currency:"XXX"}), "E_CURRENCY_CODE");
throwsCode(() => mapOne({...fixture[0], currency:["USD"]}), "E_CURRENCY_CODE");
throwsCode(() => mapOne({...fixture[0], currency:new String("USD")}), "E_CURRENCY_CODE");
throwsCode(() => mapOne({...fixture[0], amount:"1.0", currency:"JPY"}), "E_AMOUNT_SCALE");
throwsCode(() => mapOne({...fixture[0], dc:"X"}), "E_DC");
throwsCode(() => mapOne({...fixture[0], quantity:"-1.000"}), "E_QUANTITY_FORMAT");
throwsCode(() => mapOne({...fixture[0], quantity:"1.0001"}), "E_QUANTITY_SCALE");
throwsCode(() => classify([fixture[0],fixture[0]]), "E_DUPLICATE_FIXTURE_ID");
check(validDay("20000229") && !validDay("19000229"), "LEAP_CENTURY");
same(mapOne({...fixture[0],customer:"0"}).customer, "0000000000", "ZERO_ID_IS_NOT_NULL");
same(mapOne({...fixture[0],dc:"C",amount:"0.00",quantity:"0.000"}).amountMinor, 0n, "ZERO_SIGN");
console.log("PASS M008-v1 | 16 rows | accepted=7 | rejected=9 | payloads, keys, buckets, probes");
// M008_ORACLE_END
```

Đầu ra mong đợi chính xác:

```text
PASS M008-v1 | 16 rows | accepted=7 | rejected=9 | payloads, keys, buckets, probes
```

### 8.2. Vì sao thiết kế oracle như vậy?

`BigInt` tránh dùng số chấm động nhị phân cho phép cộng tiền. Parser không dùng `parseFloat`, không nhận ký pháp khoa học, dấu phẩy, dấu âm hoặc phần đuôi không hiểu được. Nó kiểm scale rồi mới chuyển sang số nguyên. Nhờ vậy `12.345 USD` không bị lặng lẽ làm tròn thành `12.35 USD`. Một hợp đồng có rounding được phê duyệt sẽ cần expected riêng cho tie-breaking và thứ tự làm tròn; bài này chọn từ chối để giữ phạm vi rõ.

Hàm ngày tự kiểm số ngày trong tháng và quy tắc năm nhuận. Nó không tạo đối tượng ngày theo múi giờ máy chạy và không để thư viện tự dời ngày không hợp lệ sang tháng sau. `20240229` là ngày hợp lệ; `20260229` không hợp lệ. Ngày chứng từ không bị thay bằng ngày hạch toán, dù hai trường thường gần nhau trong một số tập dữ liệu.

Tuple được serialize bằng JSON để so sánh khóa trong bộ nhớ. Đây chỉ là kỹ thuật tạo key cho test; không phải cấu trúc vật lý BW và không dùng để quyết định naming convention của InfoObject. Nếu đưa vào persistence thật, ưu tiên giữ các thành phần khóa và ràng buộc phù hợp thay vì dựa vào chuỗi hiển thị.

So sánh payload dùng tập khóa thuộc tính được sắp xếp để khác thứ tự khai báo object không tạo lỗi giả. Với miền dữ liệu fixture, cả kiểu, giá trị và trường thừa/thiếu đều được kiểm tra. Hàm này không phải thư viện canonicalization cho mọi kiểu dữ liệu JavaScript; không dùng nó để ký số, xử lý đối tượng bất kỳ hoặc thay kiểm soát dữ liệu sản xuất.

Kiểm kiểu phải diễn ra cả ở đầu vào: chỉ kiểm `hasOwnProperty(scales, currency)` sẽ ép `['USD']` hoặc một String object thành khóa `USD` và nhận nhầm. Guard chuỗi cùng hai probe sai kiểu ngăn trường hợp đó; việc khóa tra được trong bảng không đủ để chứng minh dữ liệu đúng miền.

Bảng expected viết dài có chủ đích: nếu expected gọi `mapOne()` hoặc dùng chính các hàm chuẩn hóa để tạo cả hai phía, một lỗi trong mapper có thể tự xác nhận mình. Việc ghi literal khiến thay đổi một quy tắc phải được xem xét đồng thời ở đặc tả, ví dụ và expected.

### 8.3. Giới hạn chứng minh của kết quả PASS

PASS chưa chứng minh được:

- InfoObject thật có đúng độ dài, case setting, conversion routine, compounding và master data.
- Mã currency/unit được cấu hình và diễn giải đúng trên toàn đường trích xuất–transform–report.
- Một transformation ABAP hoặc SAP HANA cho cùng hành vi với parser JavaScript.
- Target nhận NULL như oracle, hoặc một giá trị initial trong BW có cùng nghĩa với UNKNOWN.
- Precision/scale vật lý đủ lớn, không overflow, và lượng dữ liệu thực có thể xử lý trong SLA.
- Aggregation, activation, delta, record mode, replay, authorization hoặc SAC hiển thị đã đúng.

Parser dùng BigInt không có giới hạn precision của một cột DEC cụ thể. Trước triển khai, cần ca biên đúng kiểu target và ngưỡng overflow thực tế. Không dùng việc một số nguyên rất lớn chạy được ở oracle để kết luận target BW chứa được nó.

## Lỗi thường gặp và cách sửa

### “Hai trường cùng kiểu nên cứ Direct Assignment”

Một trường nguồn `LOCAL_AMOUNT` và đích `DOCUMENT_AMOUNT` có thể cùng kiểu số và scale nhưng khác currency role. Test vài dòng có cùng local currency và document currency sẽ không phát hiện. Cần ít nhất một ca hai currency khác nhau và một định nghĩa nghiệp vụ được nguồn xác nhận. Nếu chưa biết vai trò tiền, không đổi tên trường cho khớp báo cáo.

Với customer, sự tương thích độ dài cũng không xác nhận payer bằng sold-to. Nên giữ tên vai trò cụ thể trong mapping, không gom tất cả vào một cột Customer mơ hồ. Nếu đích có nhiều vai trò dùng cùng một reference InfoObject, vẫn cần các trường và quy tắc gán riêng.

### “ALPHA nghĩa là thêm zero cho mọi mã”

Trong fixture, `padded()` chỉ phục vụ **miền chữ số** đã nêu. Nó không được đặt tên hoặc quảng bá là triển khai conversion exit ALPHA đầy đủ. Mã chữ–số, ký tự đặc biệt, khoảng trắng và chuỗi quá dài có quy tắc khác cần xác minh. Không áp dụng đệm zero cho `a-01`; không cắt `12345678901` còn mười ký tự.

SAP cho phép khai báo định dạng và conversion routine của trường DataSource, đồng thời có cơ chế đề xuất InfoObject khi tạo transformation. Vì vậy phải xác định dữ liệu đang ở external hay internal format và conversion đã chạy ở bước nào; đề xuất tự động không phải phê duyệt nghiệp vụ. [SAP Help: Editing the Field List and Field Properties](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/2ecc32cf53614be7b3eb43b46d83f208.html?version=latest).

### “NULL và zero đều hiển thị trống nên như nhau”

R07 là một dòng hợp lệ, có khóa và customer, cần tồn tại để đối chiếu completeness. R08 thiếu customer bắt buộc nên bị từ chối. R05 thiếu documentDate nhưng không thiếu postingDate, được chấp nhận kèm trạng thái UNKNOWN. Nếu một công cụ báo cáo hiển thị cả ba thành ô trống, cần kiểm lại metadata và cách trình bày, không sửa dữ liệu để giống giao diện.

**Sửa cụ thể:** Bỏ mọi quy tắc dùng một giá trị mặc định chung cho ba trường hợp; giữ R07 trong accepted, R08 trong rejected với `E_CUSTOMER_REQUIRED`, và R05 với cặp NULL/UNKNOWN. Thêm ba expected riêng này để một thay đổi cách hiển thị không làm mất dòng hoặc tạo ngày giả.

### “Chỉ cần tổng khớp là mapping đúng”

Hai dòng USD bị phân phối nhầm khách hàng có thể vẫn cho tổng USD đúng. Hai ngày bị đổi chỗ vẫn giữ tổng tháng. Thêm một dòng bằng zero không đổi số tiền. Đối chiếu phải đi từ tập khóa và payload đến tổng theo bucket, không lấy một tổng cuối báo cáo thay mọi kiểm soát.

**Sửa cụ thể:** Dùng expected literal theo ID, số dòng mỗi bucket và phép kiểm khóa duy nhất cùng với tổng. Chạy hai phản chứng offset và bỏ R07; một bộ kiểm còn báo đạt ở hai ca này phải bị từ chối, dù tổng tiền vẫn khớp.

### “Mã giống nhau giữa hai nguồn là cùng thực thể”

R01 và R03 cùng customer `123`, cùng company, cùng document và cùng item nhưng khác source. R04 lại khác client. Không có crosswalk thì chỉ có thể nói các mã **trông giống nhau**, không nói cùng thực thể. Nếu dự án cần enterprise customer, thêm một bảng ánh xạ đã được phê duyệt với namespace, mã local, mã enterprise, ngày hiệu lực và chính sách khi có nhiều ứng viên. Không bỏ source/client trước khi lookup.

Nếu lookup trả hai dòng, phép nối có thể nhân đôi số tiền. Mapping phải nêu rõ cardinality mong đợi và lỗi khi không duy nhất. Fixture hiện tại cố ý không có lookup; không lấy PASS của nó làm bằng chứng rằng crosswalk sẵn sàng.

### “Dấu âm có nghĩa delete hoặc reversal trong mọi ngữ cảnh”

R02/R06 âm là do quy tắc D/C của bài. Điều đó không biến chúng thành delete image. Một luồng delta có thể cần thông tin thay đổi và record mode riêng. Khi tiếp nhận nguồn thật, phải đọc hợp đồng extractor và đối tượng đích, không suy cơ chế update chỉ từ dấu amount hoặc cờ reversal. Bài không mô phỏng delta và không cấp chứng nhận idempotency khi nạp lại.

**Sửa cụ thể:** Trong M008-v1 vẫn giữ cả hai dòng là bản ghi snapshot có số tiền/lượng âm. Nếu xuất hiện nguồn có delta, mở hợp đồng và ca kiểm riêng cho từng image/update; không tự sửa thành thao tác xóa hay dùng trị tuyệt đối để làm dữ liệu “hợp lệ”.

## 9. Từ đặc tả logic tới một mapping có thể bàn giao

### 9.1. Gói bàn giao tối thiểu

Người triển khai và người nghiệm thu cần nhận cùng một phiên bản:

| Thành phần | Nội dung của bài | Điều còn cần ở landscape thật |
|---|---|---|
| Phạm vi và grain | Snapshot một dòng chứng từ; khóa sáu thành phần | Xác nhận grain extractor/view thực tế |
| Từ điển nguồn | Các trường và miền giả lập M008 | Metadata thật, external/internal format, phiên bản |
| Quyết định đích | Hai phương án InfoObject/field | Metadata và thuộc tính của đối tượng được chọn |
| Ma trận mapping | M01–M16 | Rule type/runtime và trường reference thực tế |
| Fixture/expected | 16 dòng, 7 accepted, 9 rejected | Dữ liệu kiểm thử được phép dùng, có ca biên nguồn thật |
| Kiểm chứng | Payload, khóa, bucket, negative probes | Bằng chứng thực thi transformation và đối chiếu nguồn |
| Ngoại lệ | Lỗi bắt buộc, thiếu ngày cho phép có trạng thái | Cách lưu lỗi, phân quyền, quy trình sửa và chạy lại |
| Giới hạn | Không conversion tỷ giá/đơn vị, không delta | Các hạng mục bổ sung trước khi mở rộng phạm vi |

Phiên bản mapping không chỉ là nhãn để trang trí. Nếu đổi `customer` từ namespace cục bộ sang enterprise ID hoặc đổi ý nghĩa amount, phải cập nhật định nghĩa và xem tác động đến dữ liệu lịch sử, phép nối, tiêu chí nghiệm thu và người tiêu thụ. Đổi nhãn trường không phải bằng chứng thay đổi đã được quản lý.

### 9.2. Các câu hỏi cần giải quyết trước khi dùng trên SAP thật

Đây là danh sách yêu cầu bằng chứng, không phải các bước thao tác kết nối hay cấu hình:

1. Đối tượng nguồn và trường nào thực sự cung cấp các giá trị? Có annotation/reference nào mô tả currency, unit, vai trò ngày và mã không?
2. Giá trị đến BW đang ở external hay internal format? Có bước conversion hoặc shift nào đã diễn ra trước transformation?
3. InfoObject đích ứng viên có đúng loại, độ dài, miền, conversion, lowercase/case, compounding và reference không?
4. Bản ghi thiếu optional date được giữ dưới dạng nào mà vẫn phân biệt với một ngày thật? Có mất trạng thái ở tầng báo cáo không?
5. Amount là độ lớn kèm cờ dấu hay đã có dấu? Quantity có thực sự theo cùng quy tắc dấu không?
6. Việc cập nhật target là gì theo grain và hợp đồng nguồn? Có nguồn delta hoặc nhiều loại image ngoài phạm vi snapshot không?
7. Những lookup nào có hiệu lực theo ngày? Dùng ngày hạch toán, ngày chứng từ hay ngày khác để đọc đúng bản ghi?
8. Những trường nào là nhạy cảm hoặc authorization-relevant? Ai được xem raw và vùng lỗi? Mapping không tự cấp quyền cho người dùng báo cáo.
9. Có evidence per-key/payload và per-currency/unit từ một môi trường thử được phép không? Kết quả có được người phụ trách số liệu nguồn chấp nhận không?

Nếu một trong các câu liên quan chưa có câu trả lời, ghi nó như một phần chưa được xác minh của mapping. Không biến điều chưa biết thành constant, ngày mặc định, mã giả hoặc rounding âm thầm.

### 9.3. Tiêu chí chấp nhận cho bản đặc tả M008-v1

Bản đặc tả đạt mục tiêu bài học khi một người khác, chỉ đọc tài liệu này, có thể:

- Tái tạo fixture, expected accepted và rejected mà không cần truy cập hệ thống nguồn.
- Giải thích được lý do giữ source/client trong khóa, và không gộp customer giữa các namespace.
- Tính tay R02/R06, các bucket currency và material/unit; nêu rõ không có tổng chung tiền tệ.
- Chỉ ra khác biệt ngày chứng từ/ngày hạch toán và bảo toàn trạng thái thiếu ngày ở R05.
- Chạy oracle cho đúng chuỗi PASS, đồng thời thấy payload test bắt được hai lỗi bù nhau và dòng zero bị bỏ.
- Liệt kê đúng giới hạn của test; không mô tả PASS như bằng chứng đã activate hoặc chạy SAP.

Đó là tiêu chí cho **hợp đồng logic**. Tiêu chí cho triển khai thật phải có thêm metadata, cấu hình được phê duyệt và bằng chứng thực thi phù hợp; bài này không cung cấp những bằng chứng đó.

## 10. Sản phẩm mẫu: hồ sơ bàn giao M008-v1

### 10.1. Kịch bản và quyết định đích

Nhóm phân tích cần bàn giao đặc tả cho một snapshot gồm đúng 16 dòng ở mục 6, trước khi chọn metadata vật lý BW. Ba namespace được phép là S4A/100, S4A/200, S4B/100; không có crosswalk enterprise, tỷ giá, lookup hoặc chứng cứ runtime thật. Yêu cầu là bảo toàn dòng chứng từ và giải thích được vì sao một dòng đi vào accepted hoặc rejected, không phải tạo một báo cáo doanh thu.

**Quyết định của hồ sơ:** Dùng phương án field logic ở mục 3.2 làm hợp đồng bàn giao hiện tại. Danh sách InfoObject là ứng viên cần xác minh, chưa được tuyên bố tương đương hoặc đã tạo. Hồ sơ hoàn chỉnh gồm từ điển nguồn ở mục 4, ma trận M01–M16 ở mục 5, fixture/expected ở mục 6–7 và nguyên khối oracle ở mục 8; các thành phần đó cùng mang phiên bản `M008-v1`.

| Hạng mục chốt trong hồ sơ | Đầu ra xác định | Điểm kiểm trước khi chấp nhận logic |
|---|---|---|
| Grain và danh tính | Một dòng chứng từ; tuple source/client/company/fiscalYear/doc/item | Bảy businessKey khác nhau sau chuẩn hóa; fixture ID không thay khóa |
| Đích logic | Các field và reference role ở mục 3.2, payload đầy đủ ở mục 7.1 | Không đổi tiền chứng từ thành doanh thu, không gộp namespace customer |
| Chuyển đổi | M01–M16, currency scale cố định, dấu D/C của fixture | Literal từng ID khớp cả kiểu, giá trị và trường thừa/thiếu |
| Phân loại | R01–R07 accepted; R08–R16 rejected với mã lỗi ở mục 7.1 | 16 kết quả, không target cho dòng lỗi, raw không bị sửa |
| Kiểm soát tiền | USD 18025 minor; EUR 5000; JPY 500; KWD -1125 | Mỗi bucket đúng cả số dòng; không có tổng chéo currency |
| Kiểm soát lượng | a-01/KG: 5 dòng, 4375 milli; A-01/EA: 2 dòng, 4000 milli | Phân biệt case và unit; không biến kết quả thành tồn kho đã chứng nhận |
| Dòng optional/zero | R05 NULL/UNKNOWN và ngày hạch toán 20240229; R07 vẫn có mặt | Không tạo ngày giả hoặc bỏ dòng vì các số bằng zero |
| Bằng chứng bàn giao | Chuỗi PASS ở mục 8, kết quả phản chứng, danh sách chưa xác minh ở mục 8.3/9.2 | Chỉ đánh dấu logic fixture đạt; metadata và runtime SAP vẫn chưa kiểm thử |

Đây là nội dung hồ sơ mẫu trong bài, không phải một biên bản ký duyệt của khách hàng hoặc một bằng chứng triển khai. Người phụ trách nghiệp vụ xác nhận định nghĩa và ngoại lệ; người mô hình hóa xác minh metadata đích; người kiểm thử đối chiếu expected độc lập khi công việc thực tế được phê duyệt riêng.

### 10.2. Bốn lý do thiết kế

1. **Giữ field logic trước khi gắn InfoObject:** Chưa có bằng chứng metadata và tương đương nghiệp vụ; quyết định này tránh “phê duyệt bằng tên” mà vẫn cho người sau triển khai cùng một hợp đồng. Sau khi đủ bằng chứng, chọn InfoObject không được làm thay đổi các expected nghiệp vụ.
2. **Khóa có namespace và năm tài chính:** R01/R03/R04 không bị gộp, R05 không bị suy năm từ mặc định 2026. Sáu thành phần được giữ riêng để kiểm và giải thích sai lệch, không phụ thuộc chuỗi hiển thị.
3. **Tiền/lượng theo số nguyên có scale trong oracle:** Tính được R02=-2025 USD minor và R06=-1125 KWD minor mà không làm tròn nhị phân. Kiểu này chỉ phục vụ test; việc chọn DEC/reference thật phải qua xác minh khác.
4. **Literal từng dòng cộng bucket và phản chứng:** Một sai lệch ±100 minor có thể bù nhau, R07 bị bỏ không đổi tổng. Phối hợp ba lớp kiểm mới phát hiện được cả phân bổ nhầm lẫn và thiếu dòng, thay vì chứng nhận một tổng vô nghĩa.

### 10.3. Nhánh ngoại lệ và tiêu chí Given–When–Then

R05 thiếu optional documentDate đi theo nhánh chấp nhận có trạng thái, còn R08 thiếu customer bắt buộc đi theo nhánh từ chối có raw. Nếu từng dòng hợp lệ nhưng batch lặp businessKey, gói chưa được bàn giao như batch sạch: lớp kiểm chứng báo `E_DUPLICATE_BUSINESS_KEY`, không tự cộng hay lấy bản ghi cuối. Dữ liệu sửa phải thành đầu vào được phê duyệt theo hợp đồng, không chỉnh raw trong phép kiểm để ép PASS.

| Ca | Given | When | Then |
|---|---|---|---|
| AC1 | 16 dòng fixture và M008-v1 | Phân loại, đối chiếu literal và kiểm khóa | 7 accepted/9 rejected, payload và mã lỗi đúng mục 7, không có ID mất/thừa |
| AC2 | R01/R02 cùng customer cục bộ; R03/R04 khác namespace | Chuẩn hóa và dựng customerKey | R01/R02 cùng key; R03/R04 không bị nhập vào key đó |
| AC3 | R05 documentDate=NULL và R12 documentDate rỗng | Áp M08/M09 | R05 giữ NULL/UNKNOWN, ngày hạch toán hợp lệ; R12 nhận E_DOCUMENT_DATE_EMPTY |
| AC4 | R09 có 12.345 USD; R14 có độ lớn âm -7.00 | Kiểm miền trước áp dấu | Lần lượt E_AMOUNT_SCALE/E_AMOUNT_FORMAT; không làm tròn, đổi dấu hoặc sửa raw |
| AC5 | R07 bằng zero và hai payload khác bị lệch bù nhau | Chạy kiểm tập dòng/payload và bucket | Bỏ R07 hoặc sửa ±100 minor đều bị payload test bắt, dù tổng tiền có thể không đổi |
| AC6 | Bản sao R01 có fixture ID COPY nhưng cùng businessKey | Kiểm uniqueness sau map | Báo E_DUPLICATE_BUSINESS_KEY; không có quyết định dedup/update thật được suy ra |

## Bài thực hành

Làm trên dữ liệu nhúng và bản đặc tả, không cần truy cập SAP. Sáu bài đi từ tính kết quả tới thay hợp đồng và thiết kế bàn giao; mở đáp án sau khi đã ghi đầu ra.

### Bài 1. Tính tay trước khi chạy oracle

**Đầu vào:** Bảy dòng R01–R07 ở mục 6.1, quy tắc currency scale và D/C ở mục 4.1. **Đầu ra:** Bảng gồm amountMinor/qtyMilli của R02, R06; bốn bucket currency và hai bucket material/unit kèm số dòng. Giải thích vì sao không tạo grand total tiền và vì sao R07 vẫn phải được đếm. Không dùng mapper để tự sinh đáp án.

### Bài 2. Chọn đích không chỉ theo kiểu

Nhóm có một InfoObject `ZREVENUE` và một field `SOURCE_DOC_AMOUNT`. Cả hai chứa được số hai chữ số thập phân. Nguồn mới chỉ xác nhận đây là giá trị dòng theo tiền chứng từ, chưa xác nhận điều kiện ghi nhận doanh thu. Bạn chọn đích nào ở bước chuẩn bị? Cần thêm điều gì để quyết định khác?

**Đầu ra:** Một quyết định đích tạm thời, định nghĩa amount/currency đi kèm, và ít nhất bốn bằng chứng cần thêm trước khi đổi lựa chọn. Không tạo đối tượng thật.

### Bài 3. Thay hợp đồng dấu

Một nguồn mới khẳng định amount và quantity đã có dấu; vẫn giữ `dc` để tham khảo. Với dòng `amount=-20.25`, `quantity=-0.500`, `dc=C`, có được dùng nguyên mapper M008-v1 không? Nêu thay đổi hợp đồng và ít nhất ba ca kiểm.

**Đầu ra:** Mô tả phiên bản hợp đồng mới và bảng ít nhất ba đầu vào/kết quả mong đợi cho âm, dương, zero. Ghi rõ chính sách nếu dấu amount/quantity mâu thuẫn; không tự đổi code trong bài.

### Bài 4. Hài hòa customer

Có đề xuất bỏ `source` và `client` vì cả ba customer của R01/R03/R04 đều là `123`. Hãy viết một lý do từ chối và phác thảo dữ liệu tối thiểu nếu thực sự cần enterprise customer. Không tự tạo crosswalk từ fixture hiện có.

**Đầu ra:** Một mẫu cấu trúc crosswalk chưa có dữ liệu thật; quy tắc duy nhất theo namespace/ngày và hai nhánh thiếu/đa nghĩa. Nêu cách phát hiện nhân dòng, không giả định ba mã local là một thực thể.

### Bài 5. Chuyển currency cho báo cáo

Người đọc muốn toàn bộ amount ở EUR. Một người sửa tất cả `currency` thành EUR và để nguyên số. Nêu hai tầng lỗi và liệt kê các đầu vào còn thiếu để làm conversion đúng. Không cần tra tỷ giá hay tính thêm tổng.

**Đầu ra:** Một nhận xét từ chối thay nhãn và danh sách đầu vào/quy tắc conversion cần bổ sung; chỉ rõ trường giữ nguyên tiền chứng từ và trường kết quả chuyển đổi phải tách biệt.

### Bài 6. Giữ ngày thiếu và hoàn thiện bàn giao

Đích time characteristic mà nhóm đang cân nhắc không đáp ứng cách bảo toàn NULL logic của fixture. Người triển khai muốn thay NULL bằng `19000101` để có thể tiếp tục. Hãy đề xuất hướng đặc tả an toàn hơn, nhưng không tự tuyên bố khả năng lưu trữ của một đối tượng BW chưa được xem metadata.

**Đầu ra:** Bản sửa quyết định đích cho optional date có trạng thái, hai tiêu chí Given–When–Then cho UNKNOWN và ngày không hợp lệ, cùng điểm còn cần xác minh về lưu trữ/hiển thị trước triển khai.

<details>
<summary>Đáp án gợi ý sáu bài thực hành</summary>

**Bài 1.** R02 có amountMinor=-2025 và qtyMilli=-500; R06 có amountMinor=-1125 và qtyMilli=-125. Currency: USD 4 dòng/18025 minor, EUR 1/5000, JPY 1/500, KWD 1/-1125. Material/unit: a-01/KG 5 dòng/4375 milli, A-01/EA 2/4000. D/C áp dấu đúng một lần; KWD dùng scale 3 còn JPY scale 0 nên không chia mọi amount cho 100. Không cộng các currency khác nhau; R07 vẫn là một dòng hợp lệ dù đóng góp tiền/lượng bằng zero.

**Bài 2.** Giữ `SOURCE_DOC_AMOUNT` với currency và định nghĩa đúng là lựa chọn thận trọng trong giai đoạn chưa hài hòa; đây không phải kết luận field-based luôn tốt hơn. Cần bằng chứng về cùng nghiệp vụ doanh thu, điều kiện ghi nhận, grain, currency role, dấu và các thuộc tính đích trước khi tái sử dụng `ZREVENUE`. Cùng kiểu chỉ vượt qua một kiểm tra kỹ thuật nhỏ.

**Bài 3.** Không dùng nguyên M008-v1. Cần phiên bản mới nhận signed amount/quantity và không nhân D/C lần nữa, hoặc lớp chuẩn hóa nguồn được đặc tả tách biệt. Với scale như fixture, ba ca tối thiểu là (-20.25 USD, -0.500 KG, C) → (-2025,-500), (20.25 USD,0.500 KG,D) → (2025,500), (0.00 USD,0.000 KG,C) → (0,0), theo minor/milli. Nếu nguồn mới mâu thuẫn giữa dấu và D/C hoặc amount/quantity trái dấu, chính sách phải được chốt và có ca kiểm riêng, không lấy trị tuyệt đối để che mâu thuẫn.

**Bài 4.** Các mã thuộc ba namespace khác nhau nên chưa có bằng chứng đồng nhất thực thể. Cấu trúc crosswalk tối thiểu là `(source,client,localCustomer,enterpriseCustomer,validFrom,validTo,approvalReference)`, chưa điền các giá trị gán từ fixture. Phải có tối đa một kết quả cho namespace/mã/ngày được chọn: thiếu thì giữ trạng thái chưa hài hòa hoặc chặn theo hợp đồng; nhiều ứng viên thì chặn để giải quyết, không nhân dòng. So số dòng và tập businessKey trước/sau lookup, bên cạnh tiền theo bucket. R01/R02 cùng key cục bộ không giải quyết hài hòa liên nguồn.

**Bài 5.** Lỗi biểu diễn là gắn sai mã currency vào giá trị; lỗi nghiệp vụ là giả vờ đã đổi giá trị tiền mà chưa có quy tắc conversion. Còn thiếu tỷ giá/loại tỷ giá, ngày áp dụng, chiều và cách biểu diễn tỷ giá, currency nguồn/đích, scale/rounding và chính sách thiếu tỷ giá. Giữ cặp tiền chứng từ ban đầu và tách cặp tiền báo cáo đã đổi với provenance rõ ràng. Không có đầu vào đó thì kết quả EUR chưa xác định, không phải số nguồn được đổi nhãn.

**Bài 6.** Không tạo ngày giả. Giữ đích logic có `documentDateState=UNKNOWN`; xác minh trường staging hoặc cờ trạng thái phù hợp với target và cách báo cáo rồi mới chọn biểu diễn vật lý. Given documentDate=NULL, When map theo M008-v1, Then giữ NULL/UNKNOWN và postingDay gốc, không xuất hiện ngày 19000101. Given documentDate=20260431, When kiểm miền, Then E_DOCUMENT_DATE và không có target. Cần bằng chứng rằng đường lưu trữ/hiển thị thật phân biệt hai ca này; PASS của oracle không cung cấp chứng cứ đó.

</details>

## Câu hỏi tự kiểm tra

1. R01 và R03 có cùng businessKey không? Nếu không, thành phần nào phân biệt?
2. R01 và R02 có cùng customerKey không? Vì sao hai biểu diễn customer khác nhau vẫn có thể cùng mã nội bộ?
3. R04 có phải cùng customer toàn doanh nghiệp với R01 không? Fixture đủ bằng chứng để kết luận điều gì?
4. Một amount có currency reference đã chứng minh currency conversion thành công chưa? Reference InfoObject có tự thay thế crosswalk không?
5. R05 có được chấp nhận không? Vì sao thiếu documentDate không đồng nghĩa thiếu postingDate?
6. Nếu bỏ dòng R07 vì amount và quantity bằng không, tổng có thay đổi không? Phép kiểm nào vẫn bắt được lỗi đó?
7. Nếu sửa `-7.00` thành `7.00` trước khi parse, quy tắc nào bị vi phạm và raw còn có ích gì?
8. Một batch chứa thêm bản sao R01 có nên cộng hai dòng hay giữ dòng cuối không? Vì sao lớp mapping chưa có quyền chọn?

<details>
<summary>Đáp án gợi ý tám câu tự kiểm tra</summary>

**Câu 1.** Không. Source lần lượt là S4A và S4B nên tuple khác nhau dù các thành phần còn lại giống nhau; bỏ namespace sẽ tạo nhận diện trùng giả.

**Câu 2.** Có. M008-v1 cho phép chuẩn hóa miền customer chỉ gồm chữ số thành mười ký tự trong cùng S4A/100; `123` và `0000000123` thành cùng mã. Quy tắc này không được suy rộng cho mọi conversion SAP.

**Câu 3.** Chưa kết luận cùng enterprise customer. R04 thuộc S4A/200 còn R01 S4A/100; fixture chỉ chứng minh chúng khác customerKey cục bộ, không có crosswalk được phê duyệt để khẳng định tương đương thực thể.

**Câu 4.** Chưa. Currency reference chỉ xác định số tiền đi với mã nào, không cung cấp tỷ giá, ngày và rounding. Reference InfoObject chia sẻ thuộc tính mô hình theo cơ chế SAP, không tự xác nhận hai mã local là một khách hàng doanh nghiệp.

**Câu 5.** Có. `20240229` là postingDate bắt buộc hợp lệ; documentDate là optional và NULL được giữ cùng UNKNOWN. Thay bằng postingDate sẽ tạo thông tin nguồn không cung cấp và làm mất phân biệt hai vai trò ngày.

**Câu 6.** Tổng số tiền/lượng không đổi, nhưng USD và a-01/KG mất một dòng; tập ID và expected payload thiếu R07. Kiểm số dòng mỗi bucket hoặc so toàn bộ payload đều bắt được lỗi mà chỉ so tổng bỏ sót.

**Câu 7.** Đã vi phạm hợp đồng độ lớn không âm: M11 phải từ chối R14 với E_AMOUNT_FORMAT, không tự sửa đầu vào để nhận. Giữ raw ban đầu giúp giải thích sai miền và phân biệt lỗi nguồn với lỗi phát sinh ở bước chuyển đổi.

**Câu 8.** Không chọn một cách tùy ý. Hai target có cùng businessKey làm batch bị chặn bằng E_DUPLICATE_BUSINESS_KEY; thêm fixture ID COPY không tạo nghiệp vụ mới. Muốn dedup, delta hoặc update phải có hợp đồng và bằng chứng nguồn ngoài phạm vi snapshot hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Grain một dòng chứng từ đã viết rõ; businessKey có đủ source/client/company/fiscalYear/doc/item và không dùng fixture ID thay thế.
- [ ] Mỗi trường có vai trò nghiệp vụ, miền, định dạng external/internal cần xác minh, target và quy tắc M01–M16 tương ứng.
- [ ] Quyết định InfoObject/field có lý do và khoảng chưa xác minh; cùng kiểu/tên không được coi là chứng cứ cùng ngữ nghĩa.
- [ ] Mã customer/document được chuẩn hóa đúng miền đã chốt; material giữ case; không trim, cắt mã hoặc gộp namespace ngầm.
- [ ] Dấu được áp một lần; precision/scale và currency/unit reference được ghi riêng, không coi BigInt là kiểu BW vật lý.
- [ ] Phân loại đúng 16 ID thành 7 accepted/9 rejected; mọi payload hoặc mã lỗi khớp literal độc lập và đầu vào không bị sửa.
- [ ] R05 giữ NULL/UNKNOWN và postingDay 20240229; R07 vẫn tồn tại; blank, zero và ngày không hợp lệ không bị nhập thành một giá trị mặc định.
- [ ] Bảy businessKey accepted duy nhất; batch có COPY cùng khóa bị chặn và không tự quyết định dedup/update.
- [ ] Bucket tiền đúng cả count/sum: USD 4/18025, EUR 1/5000, JPY 1/500, KWD 1/-1125 minor; không có tổng chéo currency.
- [ ] Bucket lượng đúng a-01/KG 5/4375 và A-01/EA 2/4000 milli; các phản chứng offset, bỏ zero và sai kiểu đều bị bắt.
- [ ] Raw lỗi có chính sách quyền/lưu giữ phù hợp khi dùng dữ liệu thật; mapping không tự mở quyền xem dữ liệu hoặc log.
- [ ] Hồ sơ ghi rõ chỉ kiểm logic fixture; metadata, conversion SAP, overflow vật lý, authorization, delta, persistence và runtime chưa được chứng minh.

Điểm cốt lõi: một mapping đáng tin không chỉ làm dữ liệu “vừa kiểu”. Nó bảo toàn đúng thực thể, đúng namespace, đúng tiền và đơn vị, đúng dấu, đúng thời gian và đúng trạng thái thiếu dữ liệu; đồng thời đưa ra được ca kiểm cho từng quyết định ấy.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra khái niệm BW; quy tắc M008-v1, fixture, mã lỗi và oracle là thiết kế giảng dạy của bài, không trích từ một cấu hình SAP chuẩn. Khi áp dụng thật, chọn đúng product/release/SPS của landscape vì Help Portal có nhiều phiên bản và liên kết có thể mở phiên bản mặc định khác.

- [SAP Learning: Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): dùng để nhận diện nguồn/đích của rule, các loại rule, và lưu ý của Formula. Bài không chuyển các lựa chọn đó thành hướng dẫn cấu hình.
- [SAP BW/4HANA Modeling User Guide: Editing the Field List and Field Properties](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/2ecc32cf53614be7b3eb43b46d83f208.html?version=latest): dùng để kiểm tra metadata trường DataSource, định dạng dữ liệu và conversion. Liên kết dùng `latest`, cần chọn đúng release/SPS thay vì coi nó cố định ở SPS00; không suy mọi extractor có cùng định dạng.
- [SAP BW/4HANA 2023 SPS10, Data Modeling, mục 3.4.3.4 Currency Translation and Unit Conversion](https://help.sap.com/doc/24b2b055b00143c5bb552edff7cc57c4/2023.10/en-US/SAP_BW4HANA_en.pdf#page=155): dùng để kiểm tra reference currency/unit và điều kiện tương thích mô hình InfoObject/field-based. Không chứng minh bất kỳ conversion nào đã chạy.
- [SAP Help: Reference InfoObjects](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/04d9b11df00142b9b7a5e80ed2779df8.html): mục trong Modeling User Guide for SAP BPC 11.1 (Embedded), dùng có giới hạn cho khái niệm thuộc tính tham chiếu; không thay xác minh metadata của target.
- [SAP Help: Editing General Settings](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/88a51330c046426091f3730d0c42c0de.html?version=latest): cùng bộ hướng dẫn Embedded, dùng cho khái niệm case setting và compounding; không suy từ đó rằng các `Z*` trong bài đã tồn tại.
- [SAP Learning: Defining Characteristics](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/defining-characteristics_cb4fab6c-992a-4b7e-9783-3cd36c41a0c5): tra vai trò characteristic, text/attribute/hierarchy và ví dụ hài hòa khóa đa nguồn; không dùng ví dụ khóa của khóa học thay cho namespace cụ thể của M008-v1.
