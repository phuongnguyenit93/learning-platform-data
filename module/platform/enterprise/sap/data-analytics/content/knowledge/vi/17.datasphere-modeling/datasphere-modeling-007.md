# Thiết lập association và kiểm tra số dòng sau liên kết

> **Trọng tâm bài học:** Association chuẩn bị quan hệ ngữ nghĩa để consumer sử dụng, không tự chứng nhận rằng mỗi fact sẽ tìm đúng một dimension hoặc giữ nguyên số đo. **Nguyên tắc cốt lõi:** Chốt mapping, ảnh dữ liệu, audience và grain của phép đọc, rồi kiểm riêng target, từng khóa/payload fact và các nhóm tiền tệ trước khi kết luận.

## Mục tiêu học tập

- Phân biệt association ngữ nghĩa với Join node và với phép ghép kiểm chứng tường minh.
- Thiết kế mapping đủ namespace, vai trò Customer và điều kiện duy nhất/coverage của dimension.
- Tính số dòng fact, thành viên, đối tác và nhóm phân tích mà không trộn grain.
- Kiểm chứng multiplicity, đối tác, payload và tổng từng currency bằng expected độc lập.
- Phát hiện target trùng chưa được dùng, mất dòng 0 và sai vùng dù count hoặc grand total không đổi.
- Lập hồ sơ PASS/HOLD/UNKNOWN tách bảo toàn dữ liệu, chất lượng và bằng chứng runtime/consumer.

Một fact có mười dòng trước khi gắn quan hệ với khách hàng. Sau khi chọn vùng khách hàng trong công cụ phân tích, màn hình có thể chỉ còn tám dòng tổng hợp; cũng có thể truy vấn chi tiết bất ngờ trả mười ba dòng. Hai hiện tượng đều mang tên “số dòng thay đổi”, nhưng không cùng nguyên nhân. Trường hợp đầu có thể là đổi grain trình bày; trường hợp sau có thể là một khóa khách hàng có hai đối tác làm nhân giá trị chứng từ. Muốn kết luận đúng, phải biết đang đếm dòng ở lớp nào và đang so cùng tập dữ liệu hay không.

Bài thuộc chương **Mô hình Datasphere**, module **SAP_DATA_ANALYTICS**. Phạm vi là thiết lập quan hệ từ một fact chứng từ đến dimension, rồi kiểm chứng ảnh hưởng khi consumer sử dụng quan hệ. Nó nối việc xây dựng sản phẩm dữ liệu từ chứng từ SAP với kiểm tra phân quyền và đối chiếu nguồn. Không hướng dẫn lại toàn bộ quy trình trích xuất CDS, replication, BW/4HANA hay xây dựng story SAP Analytics Cloud.

**Ranh giới thực hành:** Mọi object, định danh, dòng chứng từ, số tiền, phiên bản và audience trong bài đều là tổng hợp. JavaScript chỉ đọc các hằng số trong bộ nhớ. SQL là bản thiết kế phép đọc để thảo luận, chưa được kiểm cú pháp hay chạy trên SAP HANA. Không kết nối SAP, không tạo hoặc sửa object tenant, không deploy, không đổi quyền, không xuất dữ liệu thật. Các bước giao diện là mô tả kế hoạch cho người được cấp quyền, không phải bằng chứng đã thực hiện.

## 1. Association khai báo quan hệ, không tự chứng nhận dữ liệu

### 1.1 Phân biệt quan hệ ngữ nghĩa với ghép trong view

Theo tài liệu SAP, join trong view kết hợp hai nguồn theo mapping ngay ở định nghĩa phép biến đổi; association chuẩn bị điều kiện để các ngữ cảnh tiêu thụ dùng quan hệ đó về sau. Association từ fact đến dimension ánh xạ thuộc tính nguồn đến các cột khóa đích. Với khóa ghép, phải hoàn thành mapping cho mọi cột khóa dimension. [SAP: Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md)

Từ phân biệt đó, bài dùng ba lớp bằng chứng khác nhau:

| Lớp | Câu hỏi cần trả lời | Điều chưa được chứng minh chỉ bằng lớp này |
|---|---|---|
| Định nghĩa quan hệ | Đúng fact, đúng dimension, đủ mapping và đúng vai trò chưa? | Dữ liệu đích có thật sự duy nhất, đủ coverage hay không |
| Dữ liệu chi tiết khi sử dụng quan hệ | Mỗi khóa fact được giữ mấy lần, nối đúng đối tác nào? | Kết quả tổng hợp và quyền của mọi consumer |
| Kết quả consumer | Theo đúng query, audience và mốc dữ liệu, số đo có còn đúng không? | Mọi query khác hoặc dữ liệu tương lai đều đúng |

Vẽ một đường association không phải thao tác sửa dữ liệu nguồn, cũng không phải cổng loại bỏ bản ghi khách hàng trùng. Một mapping có thể hợp lệ về kiểu dữ liệu nhưng sai về miền định danh. Ví dụ `CompanyCode` nguồn nối vào `SalesOrganization` đích đều là chuỗi bốn ký tự vẫn có thể sai nghiệp vụ. Vì vậy, trước khi thao tác editor, cần một hợp đồng ánh xạ có thể đọc và thử bằng dữ liệu.

Không suy luận rằng association “không tốn gì” hoặc một join “luôn đọc mọi dòng nguồn”. Đó là khẳng định về kế hoạch thực thi, khác với phân biệt mô hình hóa ở đây. Bài không đo optimizer, network hay tải hệ thống. Việc có thể viết hai biểu thức tương đương trên fixture cũng chưa chứng minh chúng có cùng kế hoạch thực thi trên tenant.

### 1.2 Đúng target chưa đủ nếu consumer dùng sai đường

SAP cho phép người thiết kế analytic model chọn các dimension và thuộc tính gắn với nguồn fact hoặc một dimension khác. Việc một dimension được đưa vào model là bước riêng với việc có quan hệ trong lớp dữ liệu. [SAP: Add a Dimension to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-dimension-to-an-analytic-model-4caf098.md)

Hệ quả thiết kế của bài: phiếu kiểm không chỉ ghi “đã có association khách hàng”. Nó ghi target chính xác, vai trò quan hệ, mapping, đường thuộc tính được consumer chọn và tập cột đang được dùng. Nếu có sold-to và ship-to, hai quan hệ có thể cùng trỏ một dimension nhưng dùng hai foreign key khác nhau. Một báo cáo doanh thu theo người mua không thể được chấp nhận chỉ vì số tiền vẫn đúng khi nó vô tình dùng vùng người nhận hàng.

Trong fixture dưới đây chỉ có **một vai trò Customer**. Không bổ sung quan hệ thứ hai rồi âm thầm đổi cách phân nhóm. Việc thêm vai trò hoặc chiều thời gian phải có hợp đồng và expected riêng.

### 1.3 Khóa fact, khóa dimension và cardinality là ba việc

Tài liệu SAP quy định tính không NULL và duy nhất cho cột hoặc tổ hợp cột được đặt làm key; dimension cần khóa, trong khi Fact có thể khai báo key nhưng không bị công cụ bắt buộc có key. [SAP: Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md)

Trong sản phẩm học tập này, vẫn phải giữ **khóa nghiệp vụ fact** để kiểm soát đủ, thiếu, lặp và truy vết. Không có yêu cầu bắt buộc từ editor không đồng nghĩa bài toán đối soát không cần danh tính dòng.

Hợp đồng mục tiêu là: mỗi dòng fact có **không quá một** đối tác dimension tại ảnh dữ liệu đã chốt. Một số foreign key chưa có thành viên và một dòng có foreign key NULL; đó là ngoại lệ phải báo, không phải lý do tự chuyển sang cam kết “chắc chắn đúng một”. Đích duy nhất và foreign key có coverage đầy đủ cũng là hai điều khác nhau: target có thể hoàn toàn duy nhất mà vẫn thiếu C99.

Phần cardinality của Join node trong graphical view có các lựa chọn ONE, EXACT ONE, MANY theo hai hướng và được đưa vào SQL preview. Không dùng lựa chọn này như một lệnh khử trùng hoặc kiểm toàn vẹn tự động. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md)

Bài **không khẳng định editor association có cùng bộ điều khiển cardinality như Join node**. Khi lập thiết kế, ghi quan hệ thực nghiệm 0 hoặc 1 ở phía target; khi cấu hình một loại object cụ thể, kiểm thuộc tính mà công cụ thực sự hỗ trợ. Chỉ cam kết ONE hoặc EXACT ONE ở nơi có thuộc tính đó và có bằng chứng đáp ứng đúng ý nghĩa, không chép cú pháp ABAP CDS sang Datasphere theo thói quen.

## 2. Hợp đồng kiểm chứng trước khi thêm association

### 2.1 Một lần kiểm phải có phạm vi cố định

Hồ sơ tổng hợp mang mã `LAB_ASSOC07_M17`:

| Thành phần | Giá trị của hợp đồng bài học |
|---|---|
| Sản phẩm | Chi tiết chứng từ có ngữ cảnh khách hàng, dùng kiểm soát trước báo cáo vùng |
| Lớp dữ liệu | Standard space; fact và dimension quan hệ trong ví dụ, không phải file-space |
| Fact logic | `F_JOURNAL_C17`, ảnh `FACT_C17` |
| Dimension logic | `D_CUSTOMER_R1`, ảnh `CUSTOMER_R1` |
| Vai trò | Customer của chứng từ; không đổi sang ship-to |
| Phạm vi | Toàn bộ mười dòng tổng hợp ở bảng mục 3; không chỉ VN10 hoặc chỉ S4A |
| Grain fact | Một dòng chứng từ trong system/client/ledger/company/năm/document/item |
| Grain dimension | Một khách hàng trong system/client/company/customer |
| Audience | `AUDIT_FULL_LAB`, chỉ là nhãn fixture, không phải tài khoản thật |
| Quy tắc giữ dòng | Lớp kiểm chi tiết phải giữ mọi fact, kể cả foreign key chưa khớp và amount bằng 0 |
| Số tiền | `signedMinor` đã có dấu; tách currency, không quy đổi |
| Mốc so sánh | Hai ảnh trên và cùng phiên bản mapping; không lấy bản mới nhất giữa chừng |
| Kết luận cho phép | PASS về bảo toàn chi tiết có thể tách khỏi HOLD chất lượng phân nhóm |

Tên company và số chứng từ là chuỗi. `000001` khác `1` ở hợp đồng này; không cast sang số để làm mapping “dễ khớp”. System và client là một phần namespace; mã khách hàng C01 của S4A không tự là C01 của S4B.

Hai ảnh được cung cấp như hằng số độc lập trong bài nên phép kiểm có thể tái lập. Với hệ thống thật, “hai lần SELECT sát nhau” chưa chứng minh cùng ảnh nguồn. Cần cơ chế snapshot/cut hoặc bằng chứng đối chiếu có ý nghĩa với từng nguồn. Khi chưa có, ghi UNKNOWN về tính so sánh, không sửa expected để chạy theo actual.

### 2.2 Mapping được duyệt trên giấy

| Thuộc tính fact | Thuộc tính dimension | Lý do phải có |
|---|---|---|
| `system` | `system` | Ngăn khách hàng trùng mã giữa hai hệ thống |
| `client` | `client` | Ngăn trộn miền dữ liệu client |
| `company` | `company` | Đây là grain dimension của fixture; C01 có vùng khác ở VN20 |
| `customer` | `customer` | Thành phần định danh thành viên trong namespace trên |

Khóa fact bảy trường **không phải** mapping bảy trường sang khách hàng. Ledger, năm, số chứng từ và item xác định dòng giao dịch; chúng không thuộc khóa dimension khách hàng của bài. Ngược lại, `customer` không tham gia khóa fact của bài vì một dòng chứng từ không trở thành dòng mới chỉ vì sửa mã khách hàng. Quy tắc này thuộc hợp đồng cụ thể, không phải tuyên bố về mọi nguồn SAP.

`dimensionId` như D01 chỉ là nhãn đọc fixture. Không dùng nhãn đó thay bốn cột khóa khi thiết kế mapping. Cũng không dùng tên vùng hoặc tên hiển thị làm khóa. Hai khách hàng khác nhau có thể cùng thuộc NORTH; một khách hàng có thể đổi tên mà không đổi danh tính.

### 2.3 Điều kiện nhận một bộ bằng chứng

Trước mỗi phép so:

1. Xác minh manifest hai phía bằng nhau về ảnh fact, ảnh dimension, mapping, audience và vai trò.
2. Kiểm schema và kiểu biểu diễn amount/currency/khóa.
3. Kiểm key fact không NULL/rỗng, duy nhất; amount là số nguyên an toàn trong oracle nhỏ này.
4. Kiểm toàn bộ target theo bốn cột, kể cả thành viên chưa được fact sử dụng.
5. Lập expected chi tiết độc lập, không lấy chính output navigation làm chuẩn.
6. Kiểm số dòng, tần suất mỗi fact key, đối tác và payload.
7. Tính tổng kiểm soát theo currency, rồi so các bucket vùng và SourceRows.
8. Kết luận riêng dữ liệu, chất lượng, audience và runtime.

Danh sách này là phương pháp kiểm của sản phẩm học tập, không phải bảo đảm công cụ tự chạy toàn bộ. Đặc biệt, một target trùng ở C88 chưa được sử dụng không làm tăng dòng của báo cáo hiện tại; vẫn vi phạm hợp đồng dimension và có thể gây lỗi khi phát sinh giao dịch C88 ngày mai.


Sơ đồ dưới mô tả chuỗi ra quyết định của hồ sơ kiểm, không phải kế hoạch join do optimizer SAP sinh. Nhánh target chưa đạt không được hợp thức hóa bằng một query không sử dụng target.

```mermaid
flowchart TD
    A["Chốt manifest và query shape P0 đến P5"] --> B["Giữ khóa fact và mapping bốn cột"]
    B --> C["Kiểm toàn ảnh dimension kể cả C88 chưa dùng"]
    C --> D{"Target đủ điều kiện và cùng ngữ cảnh?"}
    D -- Chưa --> H["HOLD hoặc UNKNOWN và giữ bằng chứng"]
    D -- Có --> E["Dựng expected chi tiết độc lập"]
    E --> F["Đọc P2 có member key region và quality"]
    F --> G{"Đủ khóa không nhân dòng và đúng payload?"}
    G -- Không --> H
    G -- Có --> I["So P3 từng bucket currency và SourceRows"]
    I --> J{"Hồi đúng 10 fact và hai tổng?"}
    J -- Không --> H
    J -- Có --> K["PASS riêng bảo toàn logic fixture"]
    K --> L["Giữ HOLD phân vùng và runtime còn thiếu"]
    H --> M["Bàn giao owner cùng điều kiện kiểm lại"]
    L --> M
```

## 3. Fixture tự chứa: mười fact và bảy thành viên

### 3.1 Fact đã đối soát

Mọi dòng có `ledger=0L`, `year=2026`, `item` như bảng. Không lược bỏ chúng trong khóa chỉ vì đang là hằng số. `∅` là NULL thật trong dữ liệu mô phỏng, không phải chuỗi ký tự đó.

| Nhãn | system | client | company | document | item | customer | currency | signedMinor |
|---|---|---|---|---|---|---|---|---:|
| F01 | S4A | 100 | VN10 | 000001 | 001 | C01 | VND | 1000000 |
| F02 | S4A | 100 | VN10 | 000001 | 002 | C01 | VND | -200000 |
| F03 | S4A | 100 | VN10 | 000002 | 001 | C02 | VND | 0 |
| F04 | S4A | 100 | VN10 | 000003 | 001 | C03 | VND | 300000 |
| F05 | S4A | 100 | VN10 | 000004 | 001 | C99 | VND | 50000 |
| F06 | S4A | 100 | VN10 | 000005 | 001 | ∅ | VND | 40000 |
| F07 | S4A | 100 | VN10 | 000006 | 001 | C01 | USD | 12345 |
| F08 | S4A | 100 | VN10 | 000007 | 001 | C02 | USD | -345 |
| F09 | S4A | 100 | VN20 | 000001 | 001 | C01 | VND | 500000 |
| F10 | S4B | 100 | VN10 | 000001 | 001 | C01 | USD | 1000 |

Các giá trị VND là đơn vị nhỏ nhất của VND trong lab. Giá trị USD là cent: 12345 tương ứng 123,45 USD, nhưng oracle giữ số nguyên để không đưa lỗi nhị phân thập phân vào phép kiểm nhỏ này. Không lấy quy ước minor units của fixture làm cách diễn giải mặc định của mọi amount column SAP; phải xác nhận scale và semantic type nguồn khi áp dụng.

Tự tính trước:

- VND: `1000000 - 200000 + 0 + 300000 + 50000 + 40000 + 500000 = 1690000`.
- USD: `12345 - 345 + 1000 = 13000` minor.
- Có mười dòng và mười khóa đầy đủ. F01/F02 là hai item hợp lệ, không phải gửi lại.
- F01, F09, F10 có cùng document/item nhưng khác company hoặc system; rút gọn khóa sẽ gộp sai.
- F03 có giá trị bằng 0 nhưng vẫn là một dòng bắt buộc phải giữ và truy vết.

### 3.2 Dimension chuẩn R1

| Nhãn | system | client | company | customer | region |
|---|---|---|---|---|---|
| D01 | S4A | 100 | VN10 | C01 | NORTH |
| D02 | S4A | 100 | VN10 | C02 | SOUTH |
| D03 | S4A | 100 | VN10 | C03 | ∅ |
| D04 | S4A | 100 | VN20 | C01 | CENTRAL |
| D05 | S4B | 100 | VN10 | C01 | INTERNATIONAL |
| D06 | S4A | 100 | VN10 | C88 | UNUSED |
| D07 | S4A | 200 | VN10 | C01 | OTHER_CLIENT |

Bảy tổ hợp khóa đều duy nhất và không NULL. D03 là thành viên có thật nhưng chưa có region. D06, D07 không có fact sử dụng trong ảnh C17; giữ chúng để kiểm target toàn ảnh chứ không chỉ tập khóa đã match.

Không có thành viên S4A/100/VN10/C99. F06 không có customer. Không tự thêm dòng “Unknown Customer” vào dimension rồi nhận rằng coverage nguồn đã đầy đủ. Nếu tổ chức dùng thành viên kỹ thuật Unassigned, phải có chính sách, mapping, nhãn và tiêu chí riêng; vẫn phải biết dòng nào không có khóa nguồn hoặc không có bản chủ.

### 3.3 Expected khi sử dụng quan hệ

Lớp kiểm chi tiết mô hình hóa **left enrichment**: mỗi fact không có đối tác vẫn được giữ một dòng; các cột thành viên đích để NULL. Đây là hợp đồng kiểm của bài, không phải khẳng định mọi consumer association tự dùng cùng loại join trong mọi ngữ cảnh.

| Fact | Đối tác kỳ vọng | region | quality | Giải thích |
|---|---|---|---|---|
| F01 | D01 | NORTH | MATCHED | Khớp đủ bốn cột |
| F02 | D01 | NORTH | MATCHED | Cùng khách với F01, item riêng |
| F03 | D02 | SOUTH | MATCHED | Dòng tiền 0 vẫn phải có |
| F04 | D03 | ∅ | NULL_ATTR | Có thành viên, thiếu thuộc tính region |
| F05 | ∅ | ∅ | NO_MEMBER | Có C99 nhưng không có thành viên đúng namespace |
| F06 | ∅ | ∅ | NULL_FK | Không có foreign key customer |
| F07 | D01 | NORTH | MATCHED | USD giữ nguyên, không cộng với VND |
| F08 | D02 | SOUTH | MATCHED | Khoản âm giữ nguyên |
| F09 | D04 | CENTRAL | MATCHED | Company VN20 khác VN10 |
| F10 | D05 | INTERNATIONAL | MATCHED | System S4B khác S4A |

Kết quả có 10 dòng/10 fact key; 8 dòng có đối tác, 2 dòng không có. Trong 8 dòng có đối tác, 7 dòng đủ region và 1 dòng NULL_ATTR. Hai dòng không có đối tác gồm một NO_MEMBER và một NULL_FK, không được nhập chung với NULL_ATTR chỉ vì cả ba đều hiển thị region trống.

### 3.4 Báo cáo tổng hợp không cùng grain với chi tiết

Để tự đối chiếu, quy ước bucket lab: MATCHED dùng region thật; NULL_ATTR dùng nhãn `NULL_ATTR`; NO_MEMBER và NULL_FK cùng xuất hiện dưới bucket trình bày `UNASSIGNED`, nhưng chi tiết vẫn giữ hai reason khác nhau.

| Bucket | Currency | SourceRows | Tổng signedMinor |
|---|---|---:|---:|
| NORTH | VND | 2 | 800000 |
| NORTH | USD | 1 | 12345 |
| SOUTH | VND | 1 | 0 |
| SOUTH | USD | 1 | -345 |
| NULL_ATTR | VND | 1 | 300000 |
| UNASSIGNED | VND | 2 | 90000 |
| CENTRAL | VND | 1 | 500000 |
| INTERNATIONAL | USD | 1 | 1000 |

Có **8 nhóm**, không phải 8 fact. Tổng SourceRows vẫn bằng 10 và tổng từng currency hồi về baseline. Nếu màn hình ẩn nhóm bằng 0, SOUTH/VND có thể không hiện nhưng F03 vẫn phải tồn tại trong lớp chi tiết.

Analytic preview hỗ trợ navigation và hiển thị dữ liệu tổng hợp; nó cũng có tùy chọn zero suppression. Vì vậy, hình ảnh số hàng của bảng phân tích không thay phép đếm fact key trước/sau quan hệ. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

## 4. Thiết lập quan hệ bằng một phiếu mapping có thể kiểm

### 4.1 Các bước thiết kế trong phạm vi được cấp quyền

Đối với một môi trường học tập được phép, người thiết kế lập kế hoạch sau. Bài này chỉ thực hiện phần suy luận trên fixture:

1. Xác nhận fact và dimension đúng ảnh/phiên bản, người phụ trách và quyền đọc cần thiết.
2. Kiểm bảy cột khóa fact theo hợp đồng và bốn cột khóa dimension. Nếu target là view, không suy tính duy nhất từ biểu tượng key.
3. Trong Associations của fact hoặc output node thích hợp, chọn đúng dimension đã có trong space; không import nguồn mới như một cách thử.
4. So mapping đề xuất với bảng mục 2.2. Ghi rõ source và target từng cột, không chỉ xác nhận “đã auto-map”.
5. Đặt tên vai trò đủ phân biệt, chẳng hạn `CustomerOfDocument`; không để nhãn chung gây nhầm với đối tác khác.
6. Ghi cách consumer sẽ sử dụng region và giữ foreign key nguồn để drill-back.
7. Lập ma trận projection/aggregate ở mục 4.3 trước khi cho rằng quan hệ đúng.
8. Tách cổng review định nghĩa khỏi mọi thao tác Save/Deploy thật; chỉ người được giao và có phê duyệt phạm vi mới thực hiện các bước tác động tenant.

Bước 3–4 ở trên là bản diễn giải ngắn của thao tác association đã dẫn ở mục 1. Phần còn lại là yêu cầu bằng chứng của lab, không phải một wizard SAP tự động sinh. Nếu field khóa hoặc target không như dự kiến, dừng để xác minh metadata; không đổi semantic usage hay quyền chỉ để làm biến mất cảnh báo.

### 4.2 Không dùng DISTINCT, MIN hoặc “lấy bản đầu” để cứu quan hệ

Giả sử R1 bị thêm một bản D01 khác với region=`ALT_NORTH`. Đây là lỗi target. Một thuật toán giữ dòng đầu có thể làm report trông đúng hôm nay nhưng không có cơ sở chọn NORTH thay ALT_NORTH. Đổi thứ tự đọc có thể đổi kết luận. `MIN(region)` cũng chỉ chọn theo thứ tự từ điển, không xác minh nghiệp vụ.

`DISTINCT` trên toàn output còn giữ hai dòng nếu region khác nhau. `DISTINCT` sau khi bỏ region có thể che bản sao nhưng cũng có nguy cơ xóa hai giao dịch hợp lệ nếu đã bỏ khóa. Không giải quyết nguyên nhân bằng cách làm mất bằng chứng.

Nếu dimension thật có nhiều phiên bản hợp lệ, cần xác định grain đích và điều kiện thời gian/phiên bản đúng, không kết luận mọi bản trùng mã đều là lỗi dữ liệu. Fixture R1 được định nghĩa là ảnh khách hàng một bản mỗi khóa; ca trùng của bài cố ý vi phạm ảnh đó. Bài thời gian hiệu lực cần hợp đồng riêng về ngày tham chiếu, biên khoảng và lịch sử sửa, không được thay bằng việc chọn dòng có ngày lớn nhất không điều kiện.

### 4.3 Ma trận kiểm theo query shape

| Mã | Tập cột hoặc sản phẩm quan sát | Điều cần kiểm |
|---|---|---|
| P0 | Chỉ fact key, currency, signedMinor | Baseline 10 khóa, không chứng minh target đúng |
| P1 | P0 + foreign key nguồn | Chứng minh khóa liên kết chưa bị mất trong projection |
| P2 | P1 + member key đích + region + quality | Đúng đối tác, không fan-out, phân biệt NULL_FK/NO_MEMBER/NULL_ATTR |
| P3 | Bucket + currency + SUM + SourceRows | 8 nhóm, SourceRows10, đúng từng bucket/currency |
| P4 | Drill P3 về đủ fact key | Không lặp đo lường nhóm khi quay về chi tiết |
| P5 | Consumer audience hoặc filter khác | Hợp đồng mới; không so với AUDIT_FULL_LAB như cùng scope |

P0 không đổi sau khai báo association có thể hoàn toàn bình thường nhưng chưa làm phép thử dùng target. P2 mới đưa thuộc tính đích vào đánh giá. P3 phải so cả group key và measure, không chỉ grand total. P4 không được SUM lại số đo nhóm đã lặp trên mỗi fact sau drill-back. P5 không tự được quyền impersonate hoặc mở rộng audience; bài chỉ nêu điều kiện phép so.

Giữ query shape trong bằng chứng giúp tránh một lỗ hổng thường gặp: chứng nhận cardinality bằng truy vấn không tham chiếu dimension, rồi dùng kết quả đó để đảm bảo một report thực sự phân tích theo dimension. Cùng fact source không đồng nghĩa hai query đã thử cùng quan hệ.

## 5. Các ca độc lập: count bằng nhau vẫn có thể sai

Mỗi ca dưới xuất phát lại từ fixture chuẩn, không cộng dồn lỗi. Con số tiền là minor units theo từng currency.

| Ca | Thay đổi độc lập | Rows | Fact keys | Bản sao dư | VND | USD |
|---|---|---:|---:|---:|---:|---:|
| A | Chỉ đọc fact, chưa dùng target | 10 | 10 | 0 | 1690000 | 13000 |
| B | Left enrichment đủ mapping R1 | 10 | 10 | 0 | 1690000 | 13000 |
| C | Thêm bản D01 có region khác | 13 | 10 | 3 | 2490000 | 25345 |
| D | Inner thay chính sách giữ fact | 8 | 8 | 0 | 1600000 | 13000 |
| E | Sau B chỉ giữ region khác NULL | 7 | 7 | 0 | 1300000 | 13000 |
| F | Sau B làm mất riêng F03 bằng 0 | 9 | 9 | 0 | 1690000 | 13000 |
| G | Sau B đổi region F01/F03 cho nhau | 10 | 10 | 0 | 1690000 | 13000 |
| H | Mapping bỏ company | 14 | 10 | 4 | 2990000 | 25345 |
| I | Mapping bỏ system | 14 | 10 | 4 | 2490000 | 26345 |
| J | Target thêm bản trùng C88 chưa dùng | 10 | 10 | 0 | 1690000 | 13000 |

**Ca C:** D01 được F01, F02, F07 sử dụng. Bản trùng tạo ba bản sao dư. VND tăng `1000000 - 200000 = 800000`; USD tăng `12345`. Phải báo target key trùng và ba fact key bị ảnh hưởng, không nói “có ba khách hàng trùng”.

**Ca D:** F05/F06 mất vì không có đối tác; VND giảm 90000. Hai foreign key lỗi không phải chứng từ được phép tự loại khỏi sản phẩm. Nếu sản phẩm khác chỉ muốn khách hàng đã có chủ, cần đề bài/expected mới, không đổi luật sau khi nhìn kết quả.

**Ca E:** Ngoài F05/F06, F04 cũng mất. F04 có thành viên đúng nhưng region NULL nên cách lọc này trộn lỗi thiếu thuộc tính với thiếu thành viên. Tổng giảm thêm 300000. Không nhận định rằng dimension thiếu ba member chỉ từ ba dòng bị lọc.

**Ca F:** Count giảm một nhưng hai tổng không đổi. Kiểm khóa F03 mới phát hiện; SUM không thay bằng chứng hiện diện. Dòng bằng 0 cũng ảnh hưởng số chứng từ, coverage và khả năng truy vết.

**Ca G:** Không thiếu/thừa khóa, không lặp và amount không đổi; vẫn có hai payload sai. NORTH/VND từ 800000 thành -200000, SOUTH/VND từ 0 thành 1000000. Grand total VND vẫn là 1690000. Cần so vùng từng khóa và bucket, không chỉ tổng cuối.

**Ca H:** Bỏ company khiến bốn fact C01 của S4A/client100 khớp cả D01 và D04. Phần VND nhân thêm là F01+F02+F09=1300000; USD thêm F07=12345. Nhãn MANY hoặc ONE không sửa được predicate thiếu.

**Ca I:** Bỏ system làm F01/F02/F07/F10 có hai đối tác D01/D05. VND tăng 800000; USD tăng F07+F10=13345. Kiểm riêng namespace phát hiện căn nguyên, không tự gộp master S4A với S4B.

**Ca J:** Query P2 hiện tại không dùng C88 nên không fan-out. Nhưng target có một nhóm khóa trùng, vi phạm điều kiện triển khai quan hệ của sản phẩm. “Count sau navigation không đổi” không đủ nhận target duy nhất. Giữ HOLD ở cổng target ngay cả khi đầu ra mười fact hiện tại khớp.

## 6. Oracle JavaScript chỉ chạy trong bộ nhớ

Mã sau tự chứa fixture, expected nhập độc lập và các phép thử. Nhãn fact/target phục vụ chẩn đoán; khóa so sánh dùng đủ namespace. Không có thư viện ngoài, network, file write hoặc API SAP. Dùng JSON tuple để tạo key thay vì nối bằng một dấu phân cách có thể xuất hiện trong dữ liệu.

```javascript
"use strict";
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const eq = (a,b,label) => assert(JSON.stringify(a)===JSON.stringify(b),label);
const clone = x => JSON.parse(JSON.stringify(x));
const keyFields = ["system","client","ledger","company","year","document","item"];
const dimFields = ["system","client","company","customer"];
const validText = x => typeof x === "string" && x.length > 0;
const fk = r => JSON.stringify(keyFields.map(k=>r[k]));
const dk = r => JSON.stringify(dimFields.map(k=>r[k]));
const mkFact = (id,system,client,company,document,item,customer,currency,signedMinor) =>
  ({id,system,client,ledger:"0L",company,year:"2026",document,item,customer,currency,signedMinor});
const facts = [
  mkFact("F01","S4A","100","VN10","000001","001","C01","VND",1000000),
  mkFact("F02","S4A","100","VN10","000001","002","C01","VND",-200000),
  mkFact("F03","S4A","100","VN10","000002","001","C02","VND",0),
  mkFact("F04","S4A","100","VN10","000003","001","C03","VND",300000),
  mkFact("F05","S4A","100","VN10","000004","001","C99","VND",50000),
  mkFact("F06","S4A","100","VN10","000005","001",null,"VND",40000),
  mkFact("F07","S4A","100","VN10","000006","001","C01","USD",12345),
  mkFact("F08","S4A","100","VN10","000007","001","C02","USD",-345),
  mkFact("F09","S4A","100","VN20","000001","001","C01","VND",500000),
  mkFact("F10","S4B","100","VN10","000001","001","C01","USD",1000)
];
const dims = [
  {id:"D01",system:"S4A",client:"100",company:"VN10",customer:"C01",region:"NORTH"},
  {id:"D02",system:"S4A",client:"100",company:"VN10",customer:"C02",region:"SOUTH"},
  {id:"D03",system:"S4A",client:"100",company:"VN10",customer:"C03",region:null},
  {id:"D04",system:"S4A",client:"100",company:"VN20",customer:"C01",region:"CENTRAL"},
  {id:"D05",system:"S4B",client:"100",company:"VN10",customer:"C01",region:"INTERNATIONAL"},
  {id:"D06",system:"S4A",client:"100",company:"VN10",customer:"C88",region:"UNUSED"},
  {id:"D07",system:"S4A",client:"200",company:"VN10",customer:"C01",region:"OTHER_CLIENT"}
];
const manifest = {fact:"FACT_C17",dimension:"CUSTOMER_R1",mapping:"MAP4",
  role:"Customer",audience:"AUDIT_FULL_LAB"};
function contextSame(a,b) {
  return ["fact","dimension","mapping","role","audience"].every(k=>a[k]===b[k]);
}
function keyCheck(rows, fields) {
  const bad = rows.filter(r=>fields.some(k=>!validText(r[k]))).map(r=>r.id);
  const groups = new Map();
  for (const r of rows) {
    const k=JSON.stringify(fields.map(f=>r[f]));
    groups.set(k,(groups.get(k)||0)+1);
  }
  return {bad,duplicateGroups:[...groups.values()].filter(n=>n>1).length};
}
function factCheck(rows) {
  const k=keyCheck(rows,keyFields);
  assert(k.bad.length===0 && k.duplicateGroups===0,"FACT_KEY_INVALID");
  assert(rows.every(r=>["VND","USD"].includes(r.currency) &&
    Number.isSafeInteger(r.signedMinor)),"FACT_MEASURE_INVALID");
}
function totals(rows) {
  const out={VND:0,USD:0};
  for (const r of rows) {
    assert(Object.hasOwn(out,r.currency) && Number.isSafeInteger(r.signedMinor),"TOTAL_INPUT");
    out[r.currency]+=r.signedMinor;
    assert(Number.isSafeInteger(out[r.currency]),"TOTAL_OVERFLOW");
  }
  return out;
}
function pack(f,d) {
  return {...f,memberKey:d?dk(d):null,region:d?d.region:null,
    quality:!validText(f.customer)?"NULL_FK":!d?"NO_MEMBER":
      d.region===null?"NULL_ATTR":"MATCHED"};
}
function enrich(fs,ds,fields=dimFields,inner=false) {
  const out=[];
  for (const f of fs) {
    const matches=ds.filter(d=>fields.every(k=>f[k]!==null && d[k]!==null && f[k]===d[k]));
    if (matches.length) for (const d of matches) out.push(pack(f,d));
    else if (!inner) out.push(pack(f,null));
  }
  return out;
}
// Expected khai báo riêng, không gọi enrich và không lấy target actual làm chuẩn.
const expected = [
  {...mkFact("F01","S4A","100","VN10","000001","001","C01","VND",1000000),memberKey:'["S4A","100","VN10","C01"]',region:"NORTH",quality:"MATCHED"},
  {...mkFact("F02","S4A","100","VN10","000001","002","C01","VND",-200000),memberKey:'["S4A","100","VN10","C01"]',region:"NORTH",quality:"MATCHED"},
  {...mkFact("F03","S4A","100","VN10","000002","001","C02","VND",0),memberKey:'["S4A","100","VN10","C02"]',region:"SOUTH",quality:"MATCHED"},
  {...mkFact("F04","S4A","100","VN10","000003","001","C03","VND",300000),memberKey:'["S4A","100","VN10","C03"]',region:null,quality:"NULL_ATTR"},
  {...mkFact("F05","S4A","100","VN10","000004","001","C99","VND",50000),memberKey:null,region:null,quality:"NO_MEMBER"},
  {...mkFact("F06","S4A","100","VN10","000005","001",null,"VND",40000),memberKey:null,region:null,quality:"NULL_FK"},
  {...mkFact("F07","S4A","100","VN10","000006","001","C01","USD",12345),memberKey:'["S4A","100","VN10","C01"]',region:"NORTH",quality:"MATCHED"},
  {...mkFact("F08","S4A","100","VN10","000007","001","C02","USD",-345),memberKey:'["S4A","100","VN10","C02"]',region:"SOUTH",quality:"MATCHED"},
  {...mkFact("F09","S4A","100","VN20","000001","001","C01","VND",500000),memberKey:'["S4A","100","VN20","C01"]',region:"CENTRAL",quality:"MATCHED"},
  {...mkFact("F10","S4B","100","VN10","000001","001","C01","USD",1000),memberKey:'["S4B","100","VN10","C01"]',region:"INTERNATIONAL",quality:"MATCHED"}
];
const payloadFields=["customer","currency","signedMinor","memberKey","region","quality"];
const payload=r=>JSON.stringify(payloadFields.map(k=>r[k]));
function compare(actual,exp=expected) {
  factCheck(exp);
  const index = rows => {
    const m=new Map();
    for (const r of rows) {const k=fk(r); if(!m.has(k))m.set(k,[]);m.get(k).push(r);}
    return m;
  };
  const a=index(actual), e=index(exp);
  const missing=[...e.keys()].filter(k=>!a.has(k));
  const extra=[...a.keys()].filter(k=>!e.has(k));
  let copies=0,changed=0;
  for (const [k,rs] of a) {
    copies+=rs.length-1;
    if(e.has(k) && rs.length===1 && payload(rs[0])!==payload(e.get(k)[0]))changed++;
  }
  return {rows:actual.length,keys:a.size,missing:missing.length,extra:extra.length,
    copies,changed,totals:totals(actual)};
}
function group(rows) {
  const g=new Map();
  for(const r of rows) {
    const bucket=r.quality==="MATCHED"?r.region:r.quality==="NULL_ATTR"?"NULL_ATTR":"UNASSIGNED";
    const k=JSON.stringify([bucket,r.currency]);
    if(!g.has(k))g.set(k,{bucket,currency:r.currency,SourceRows:0,signedMinor:0});
    const x=g.get(k);x.SourceRows++;x.signedMinor+=r.signedMinor;
  }
  return [...g.values()].sort((a,b)=>JSON.stringify([a.bucket,a.currency]).localeCompare(JSON.stringify([b.bucket,b.currency])));
}
const expectStats=(r,rows,keys,copies,VND,USD,label)=> {
  const s=compare(r);eq([s.rows,s.keys,s.copies,s.totals.VND,s.totals.USD],
    [rows,keys,copies,VND,USD],label);return s;
};
factCheck(facts);factCheck(expected);
eq(keyCheck(dims,dimFields),{bad:[],duplicateGroups:0},"TARGET_KEYS");
eq(totals(facts),{VND:1690000,USD:13000},"BASE_TOTALS");
assert(contextSame(manifest,{...manifest}),"CONTEXT_EQUAL");
assert(!contextSame(manifest,{...manifest,audience:"LIMITED_LAB"}),"AUDIENCE_GUARD");
assert(!contextSame(manifest,{...manifest,dimension:"CUSTOMER_R2"}),"SNAPSHOT_GUARD");
const B=enrich(facts,dims);
eq(compare(B),{rows:10,keys:10,missing:0,extra:0,copies:0,changed:0,
  totals:{VND:1690000,USD:13000}},"B_EXACT");
assert(B.filter(r=>r.memberKey!==null).length===8,"B_MATCHED");
eq(B.reduce((a,r)=>(a[r.quality]=(a[r.quality]||0)+1,a),{}),
  {MATCHED:7,NULL_ATTR:1,NO_MEMBER:1,NULL_FK:1},"QUALITY");
const groups=group(B);
assert(groups.length===8 && groups.reduce((s,r)=>s+r.SourceRows,0)===10,"GROUP_GRAIN");
eq(totals(groups),{VND:1690000,USD:13000},"GROUP_TOTALS");
assert(groups.filter(r=>r.signedMinor!==0).length===7,"ZERO_SUPPRESSION_SHAPE");
const C=enrich(facts,[...dims,{...dims[0],id:"D01X",region:"ALT_NORTH"}]);
expectStats(C,13,10,3,2490000,25345,"C_DUP_TARGET");
const D=enrich(facts,dims,dimFields,true);
assert(expectStats(D,8,8,0,1600000,13000,"D_INNER").missing===2,"D_MISSING");
const E=B.filter(r=>r.region!==null);
assert(expectStats(E,7,7,0,1300000,13000,"E_FILTER").missing===3,"E_MISSING");
const F=B.filter(r=>r.id!=="F03");
assert(expectStats(F,9,9,0,1690000,13000,"F_ZERO").missing===1,"F_MISSING");
const G=clone(B);G.find(r=>r.id==="F01").region="SOUTH";G.find(r=>r.id==="F03").region="NORTH";
assert(expectStats(G,10,10,0,1690000,13000,"G_SAME_TOTAL").changed===2,"G_PAYLOAD");
const H=enrich(facts,dims,["system","client","customer"]);
expectStats(H,14,10,4,2990000,25345,"H_NO_COMPANY");
const I=enrich(facts,dims,["client","company","customer"]);
expectStats(I,14,10,4,2490000,26345,"I_NO_SYSTEM");
const targetJ=[...dims,{...dims[5],id:"D06X",region:"OTHER_UNUSED"}];
assert(keyCheck(targetJ,dimFields).duplicateGroups===1,"J_TARGET_BLOCKED");
eq(compare(enrich(facts,targetJ)),compare(B),"J_OUTPUT_CANNOT_PROVE_TARGET");
// Hai giao dịch hợp lệ giống giá trị hiển thị vẫn khác khóa.
const f11=mkFact("F11","S4A","100","VN10","000008","001","C01","VND",1000000);
const K=enrich([...facts,f11],dims);
assert(new Set(K.map(fk)).size===11 && K.length===11,"K_TWO_REAL_TRANSACTIONS");
eq(totals(K),{VND:2690000,USD:13000},"K_TOTALS");
const display=r=>JSON.stringify([r.customer,r.region,r.currency,r.signedMinor]);
assert(new Set(K.map(display)).size===10,"K_DISTINCT_DISPLAY_LOSS");
let rejected=false;
try {factCheck([...facts,{...facts[0],id:"DUP_FACT"}]);}catch{rejected=true;}
assert(rejected,"DUP_FACT_REJECT");
rejected=false;try{factCheck([{...facts[0],document:null}]);}catch{rejected=true;}
assert(rejected,"NULL_FACT_KEY_REJECT");
rejected=false;try{factCheck([{...facts[0],signedMinor:null}]);}catch{rejected=true;}
assert(rejected,"NULL_AMOUNT_REJECT");
eq(compare([...B].reverse()),compare(B),"ROW_ORDER_IRRELEVANT");
console.log("ALL_SYNTHETIC_ASSOCIATION_ASSERTIONS_PASSED");
console.log(JSON.stringify({baseline:compare(B),groups,caseC:compare(C),caseH:compare(H),caseI:compare(I)},null,2));
```

### 6.1 Đọc kết quả mà không vượt quá bằng chứng

Dòng `ALL_SYNTHETIC_ASSOCIATION_ASSERTIONS_PASSED` chỉ xác nhận các hằng số và luật của mô hình vừa được thử. Nó không xác nhận đã cấu hình association SAP, đã có quyền dùng dimension, optimizer sẽ thực hiện một loại join nhất định, hoặc dữ liệu thực tế luôn đáp ứng cardinality.

`compare` cố ý chỉ so payload ở fact key có một dòng actual. Nếu một fact bị nhân ba lần, đó là cổng multiplicity lỗi; không gọi một payload tùy ý là “bản đúng”. Số `changed` trong ca có lặp vì thế không bao quát mọi sai payload; phải xử lý cổng duplicate trước, rồi mới nhận kết luận payload cho tập một-một. Đây là định nghĩa metric của oracle, không phải cách mọi công cụ SAP báo sai khác.

Mã không tự làm sạch dimension hoặc loại F05/F06. `enrich` cho phép tạo ca sai để quan sát hậu quả; trong quy trình nghiệm thu, target duplicate ở C/J phải giữ HOLD trước khi dùng kết quả. Một ca âm được chạy trong bộ nhớ không phải cho phép đem target lỗi sang runtime để “xem có nhân tiền không”.

Expected dùng cùng helper tạo cấu trúc fact để giảm nhiễu cú pháp, nhưng từng dòng fact, amount, đối tác, region và quality được nhập lại như hằng số riêng; không gọi phép join đang kiểm để sinh đáp án. Tự đối chiếu bảng mục 3 và các phép tính mục 5 vẫn cần thiết để tránh hai đoạn mã cùng chép sai một giả định.

Các giới hạn khác: oracle không mô hình hóa time dependency, text association, hierarchy, DAC engine, exception aggregation, khả năng pushdown, transaction isolation, collation hay conversion ngầm của HANA. Dữ liệu dùng chuỗi chính xác và số nguyên an toàn nhỏ; không suy kết quả sang amount cực lớn hoặc dữ liệu decimal không xác nhận scale. Khi mở rộng đề bài, thêm expected và cổng tương ứng trước, không chỉ thêm field vào output rồi giữ nguyên tiêu chí cũ.

## 7. Bản thiết kế phép đọc và hồ sơ nghiệm thu

### 7.1 Đếm ở ba grain khác nhau

Bản SQL dưới chỉ minh họa phép đọc kiểm soát trên hai object lab đã tồn tại; không chứa DDL, DML hoặc lệnh tạo quyền. Tên cột phải được ánh xạ vào schema được phép trước khi dùng thật. Nó không phải cú pháp định nghĩa association. Chưa chạy/validate trên SAP HANA trong bài.

```sql
-- READ-ONLY BLUEPRINT / SYNTHETIC OBJECTS / NOT EXECUTED ON HANA
-- Gate 1: target uniqueness over the entire contracted dimension image.
SELECT "system", "client", "company", "customer", COUNT(*) AS "TargetRows"
FROM "D_CUSTOMER_R1"
GROUP BY "system", "client", "company", "customer"
HAVING COUNT(*) > 1;

-- Gate 2: one row per fact key after explicit verification join.
-- Check all key columns for NULL separately before interpreting the result.
SELECT f."system", f."client", f."ledger", f."company", f."year",
       f."document", f."item", COUNT(*) AS "RowsAfter",
       COUNT(d."customer") AS "MatchedRows"
FROM "F_JOURNAL_C17" AS f
LEFT OUTER JOIN "D_CUSTOMER_R1" AS d
  ON f."system" = d."system"
 AND f."client" = d."client"
 AND f."company" = d."company"
 AND f."customer" = d."customer"
GROUP BY f."system", f."client", f."ledger", f."company", f."year",
         f."document", f."item";

-- Gate 3: currency control, not a substitute for Gate 1/2 or payload comparison.
SELECT f."currency", COUNT(*) AS "FactRows", SUM(f."signedMinor") AS "SignedMinor"
FROM "F_JOURNAL_C17" AS f
GROUP BY f."currency";
```

Gate 2 cho F05/F06 `RowsAfter=1`, `MatchedRows=0` theo chính sách Left; cho tám fact còn lại cả hai bằng 1. Ở ca C, ba fact dùng C01/VN10/S4A có `RowsAfter=2`, `MatchedRows=2`. Không dùng `COUNT(d.region)` thay `COUNT(d.customer)` để nhận diện match: D03.region là NULL dù D03 là thành viên đúng. Việc dùng customer làm cột hiện diện ở đây chỉ hợp lệ sau khi target key non-NULL đã được kiểm.

Gate 3 chỉ đếm baseline fact, chưa đo đầu ra quan hệ. Cần chạy phép tổng tương ứng trên candidate chi tiết đã đọc lại để so với baseline và so payload độc lập. Cố tình ghi rõ ranh giới này để không dùng một SUM vẫn đọc fact nguồn làm bằng chứng rằng liên kết không nhân tiền.

Muốn so payload trên SQL, thiết kế so hai phía theo đủ fact key, chặn duplicate trước rồi kiểm từng cột NULL-safe. `a.region <> e.region` đơn độc không bắt đầy đủ một phía NULL. Có thể viết điều kiện khác biệt tường minh: hai giá trị khác nhau, hoặc chỉ một phía NULL. Đối tác, customer nguồn, quality, currency và amount đều nằm trong payload. Không chỉ so region và tổng tiền, vì nối sai member cùng region vẫn là sai quan hệ.

### 7.2 Data Validation hữu ích nhưng có phạm vi

SAP có các nhóm kiểm key, referential integrity và unique target values. Một số validation có thể không khả dụng với DAC, input parameters hoặc nguồn chưa replicate; phải đọc kết quả và điều kiện của rule, không diễn giải không chạy được thành PASS. [SAP: Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md)

Với lab, một báo cáo “target unique” tương ứng được với một phần cổng D_CUSTOMER, không thay so đúng member hay vai trò. Referential integrity giúp chỉ ra foreign key thiếu member, nhưng output bảo toàn fact và chất lượng region vẫn phải kiểm riêng. Một quan hệ có đầy đủ key vẫn có thể trỏ target R2 khác ảnh, hoặc vai trò sai mà các key tình cờ đều tồn tại.

Khi một rule chưa chạy được, hồ sơ ghi: rule nào, phạm vi nào, vì sao chưa có kết quả, ai có thể cung cấp bằng chứng hợp lệ. Không bỏ DAC, replicate toàn nguồn, tạo SQL view mới hay cấp quyền rộng chỉ để làm rule xanh. Những hành động đó có tác động riêng và cần được giao đúng phạm vi.

### 7.3 Preview không phải bản xuất toàn bộ chứng cứ

Data Viewer có giới hạn số dòng hiển thị, ngữ cảnh node và điều kiện quyền riêng. Vì thế, ảnh chụp một preview ít dòng chỉ là mẫu nếu chưa chứng minh phủ toàn tập. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Fixture mười dòng đủ nhỏ để đọc hết trong bài. Với dữ liệu lớn, có thể thiết kế các phép kiểm read-only ngay tại nơi dữ liệu được quản lý: duplicate group, anti-join khóa hai phía, số lượng sai payload, tổng theo currency và tập khóa ngoại lệ. Lấy mẫu bổ sung giúp điều tra, nhưng không chứng minh không mất bất kỳ dòng nào. Partition dùng để kiểm phải rời nhau và phủ cả phần NULL/ngoài danh sách theo hợp đồng; không chỉ chọn một company sạch để đại diện toàn ảnh.

Số group giảm sau thêm dimension cũng phải giải thích theo query shape. Với P3, “8 dòng” là 8 bucket/currency, không phải mất hai fact. Với ca D, “8 dòng” là 8 fact key, thực sự thiếu F05/F06 theo hợp đồng bảo toàn. Chỉ báo con số mà không ghi grain khiến hai tình huống bị nhầm lẫn.

### 7.4 Tách design-time khỏi runtime và audience

SAP phân biệt Save vào định nghĩa design-time với Deploy tạo/cập nhật runtime. Do đó, sơ đồ đang mở và kết quả từ một consumer không tự là cùng phiên bản. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Trong hồ sơ thật cần nối association được review với phiên bản mà query tiêu thụ. Nếu chỉ biết draft đã sửa mapping nhưng chưa xác minh runtime, ghi UNKNOWN; không tự deploy để “đồng bộ cho dễ kiểm”. Bài này không có phiên bản tenant thực, nên trường runtime luôn NOT_EXECUTED.

Audience cũng nằm trong manifest. Nếu một người nhìn thấy dimension thiếu D01 còn người khác thấy đủ, chưa đủ kết luận nguồn mất dữ liệu. Có thể khác quyền, filter hoặc đường tiêu thụ. Chỉ so trong cùng ngữ cảnh được phép; không dùng tài khoản rộng hơn để bỏ qua cổng. Việc áp chính sách quyền dimension đến fact hay cách consumer xử lý giá trị không được xem cần kiểm theo cấu hình và tài liệu thực tế, không được mô hình hóa giản lược bằng việc xóa tùy tiện một dòng master rồi khẳng định đó là hành vi mặc định SAP.

## 8. Sản phẩm mẫu: bàn giao B mà không che ngoại lệ

Nhóm báo cáo muốn phân tích mọi dòng chứng từ C17 theo vùng khách hàng. Người thiết kế nhận fact đã đối soát, dimension R1, hợp đồng MAP4 và yêu cầu không mất chứng từ. Chuỗi công việc có thể kiểm lại:

- Chốt manifest M17, đối chiếu mười khóa fact với bảng nguồn.
- Kiểm target toàn ảnh: 7 khóa duy nhất, 0 khóa NULL, 0 nhóm trùng.
- Xác nhận mapping bốn cột và vai trò Customer.
- Dựng expected mục 3.3 trước khi lấy kết quả enrichment.
- Chạy ca B trong bộ nhớ: đủ 10 khóa, không dư bản sao, đúng đối tác/payload, hai tổng giữ nguyên.
- Tạo 8 nhóm P3, hồi SourceRows10 và tổng từng currency.
- Giữ ba ngoại lệ nghiệp vụ ở chi tiết: F04 NULL_ATTR, F05 NO_MEMBER, F06 NULL_FK.
- Bàn giao **PASS bảo toàn logic fixture**, **HOLD cho yêu cầu phân vùng đầy đủ**, **runtime chưa thực hiện**.

Các lựa chọn thiết kế có lý do cụ thể:

| Lựa chọn | Lý do | Phản ví dụ bắt được |
|---|---|---|
| Giữ đủ system/client/company trong mapping | C01 không có nghĩa toàn cục | H/I nhân dòng và gắn nhầm vùng |
| Kiểm target cả thành viên chưa dùng | Query hiện tại không chạm mọi khóa dimension | J không đổi output nhưng target vẫn sai |
| Giữ member key và quality riêng region | NULL thuộc tính không phải không match | F04 khác F05/F06; lọc region làm mất thêm fact |
| Chốt expected ở chi tiết trước tổng hợp | Dòng 0 và sai bucket có thể không đổi grand total | F/G bị giữ HOLD dù tiền tổng khớp |
| Tách cổng bảo toàn và chất lượng | Không làm biến mất chứng từ để có báo cáo “sạch” | B giữ đúng ngoại lệ nhưng chưa đủ phân vùng đầy đủ |

Nhánh ngoại lệ không được bỏ qua: nếu target có trùng như C/J, giữ HOLD target và giao chủ master xác minh phiên bản; không tự chọn MIN. Nếu thiếu mốc/audience, giữ UNKNOWN phép so; không tự thay manifest. Nếu F05/F06 được chủ nguồn sửa sau đó, tạo manifest R2/C18 theo phạm vi sửa thực, dựng expected mới và giữ biên bản M17. PASS lần mới không xóa lịch sử HOLD của lần trước.

```text
Evidence: LAB_ASSOC07_M17 / SYNTHETIC_IN_MEMORY
Fact: FACT_C17; Dimension: CUSTOMER_R1; Mapping: MAP4; Role: Customer
Audience: AUDIT_FULL_LAB (fixture label only)
Fact scope: all 10 contracted rows, not just S4A/VN10
Target: 7 unique non-null keys; duplicate groups=0
Detail: rows=10; fact keys=10; missing=0; extra=0; extra copies=0
Payload differences at unique keys=0
Matched target rows=8; no target=2
Quality: MATCHED=7; NULL_ATTR=1; NO_MEMBER=1; NULL_FK=1
Control minor units: VND=1690000; USD=13000
Analytical groups=8; SUM(SourceRows)=10
Decision A: PASS detail preservation for the fixture
Decision B: HOLD complete regional classification; F04/F05/F06 need owners
SAP runtime / SQL HANA validation: NOT EXECUTED
Next evidence: authorized definition/runtime link and readback for actual consumer;
               source-owned corrections before claiming full regional coverage.
```


### 8.1 Tiêu chí nghiệm thu gắn với sản phẩm bàn giao

Biên bản trên là đầu ra hoàn chỉnh của case: bảng mapping mục 2.2, expected chi tiết mục 3.3, tám nhóm mục 3.4, oracle và phiếu kết luận cùng mã M17. Người nhận có thể tái lập từng kết luận mà không coi ảnh P0 là phép thử navigation hoặc coi tám nhóm là tám giao dịch. Các tiêu chí dưới dùng riêng những dữ kiện đã cung cấp; không tạo run ID hoặc kết quả tenant giả.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| FACT_C17, CUSTOMER_R1, MAP4 và AUDIT_FULL_LAB cố định | Kiểm schema/khóa và toàn ảnh bảy member trước navigation | Mười khóa fact; bảy khóa target không NULL và duy nhất; chưa chứng nhận payload chỉ từ cổng này |
| Expected mục 3.3 được nhập độc lập, target chuẩn | Đọc P2 bằng hợp đồng bảo toàn rồi so hai phía | Mười dòng/mười khóa, missing/extra/copies/changed đều 0; VND1690000/USD13000 minor, không cộng hai currency |
| P2 của ca B giữ các ngoại lệ đúng nghĩa | Nhóm P3 theo bucket/currency và giữ SourceRows | Tám nhóm, SourceRows10; NULL_ATTR1/NO_MEMBER1/NULL_FK1 không bị xóa; PASS bảo toàn, HOLD phân vùng đầy đủ |
| Target có bản trùng C88 ở J nhưng P2 không thay đổi | Kiểm target toàn ảnh thay vì chỉ các khóa đã match | HOLD target; không lấy output mười dòng hoặc khai báo ONE làm bằng chứng target duy nhất |
| Candidate mất riêng F03 hoặc đổi region F01/F03 | So khóa và payload trước grand total | Giữ HOLD: F03 thiếu một khóa hoặc changed2; hai tổng vẫn khớp không làm candidate đạt |
| Chỉ có draft/P0 và screenshot tám nhóm; ảnh/audience consumer chưa rõ | Review bằng chứng runtime, query shape và quyền quan sát | Ghi UNKNOWN khả năng so sánh, NOT_EXECUTED runtime; chủ có quyền bổ sung bằng chứng, không tự deploy hay bỏ DAC |

Case kết thúc ở **hồ sơ có giới hạn**, không ở hành động mở quyền hoặc công bố báo cáo. Nếu chủ nguồn xác nhận sửa F04/F05/F06, cần ảnh và expected mới như nhánh ngoại lệ đã nêu; không sửa biên bản M17 thành PASS phân vùng bằng cách thay các giá trị NULL của lần quan sát cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Rủi ro | Phép kiểm và cách xử lý trong phạm vi |
|---|---|---|
| Chỉ đọc fact sau tạo association rồi nhận quan hệ đúng | Chưa dùng target nên không thử mapping thực | Thêm query P2 có member key/region; so với expected độc lập |
| Auto-map theo tên mà không đọc namespace | H/I ghép cả khách cùng mã của company/system khác | Đối chiếu từng cặp bốn trường với hợp đồng; giữ mã nguồn |
| Khai báo ONE hoặc EXACT ONE để làm hết lặp | Metadata không phải luật khử trùng | Kiểm target uniqueness/coverage; sửa đúng nguồn hoặc phiên bản đã được xác nhận |
| Dùng Inner để xóa ngoại lệ | Mất F05/F06 và 90000 VND | Giữ fact theo hợp đồng Left; báo ngoại lệ và chủ xử lý |
| Dùng region NULL để nhận biết không có khách hàng | F04 bị nhầm với F05/F06 | Kiểm cột member key không NULL đã được bảo đảm; giữ quality riêng |
| Đếm dòng màn hình analytical như count fact | Nhầm 8 nhóm với 8 giao dịch | Ghi grain, group key, SourceRows và chi tiết drill-back |
| Tổng theo currency đúng nên dừng | Bỏ lọt F03 hoặc sai vùng F01/F03 | So tập khóa, multiplicity và payload trước kiểm bucket |
| DISTINCT hoặc giữ bản đầu để chữa fan-out | Che lỗi master và có thể mất giao dịch hợp lệ | Giữ bản sao, khóa bị ảnh hưởng; chặn cổng target, không chọn tùy ý |
| Chỉ kiểm target đã match | Bỏ sót C88 trùng ở J | Kiểm toàn ảnh target được công bố trong hợp đồng |
| Lấy screenshot preview làm bằng chứng toàn tập | Có thể chỉ thấy top-N hoặc node khác | Thiết kế count/khóa hai phía đủ scope; mẫu chỉ hỗ trợ điều tra |
| So khác audience hoặc ảnh dimension | Quy lỗi quyền/mốc thành lỗi mapping | Chặn so bằng manifest; nhờ đúng owner cung cấp bằng chứng được phép |
| Draft đúng nên coi report đã dùng mapping mới | Không nối được phiên bản runtime | Giữ UNKNOWN/NOT_EXECUTED; review phiên bản trước mọi hành động thật |

## Bài thực hành

Các bài độc lập, chỉ dùng bảng và mã tổng hợp ở trên. Không thực hiện trên tenant, không cần credential, không tạo hay xóa object thật.

### Bài 1. Phân biệt bốn con số về dòng

**Đầu vào:** Fixture chuẩn, ca B và báo cáo mục 3.4.

**Đầu ra cần nộp:** Một bảng ghi số fact, số thành viên dimension toàn ảnh, số fact match và số nhóm bucket/currency. Tính hai tổng kiểm soát và tổng SourceRows. Giải thích vì sao 8 nhóm không chứng minh thiếu hai fact; nêu field cần giữ để drill-back.

### Bài 2. Target chỉ trùng ở một khách hàng

**Đầu vào:** Thêm bản D01 có cùng bốn cột khóa, region ALT_NORTH. Không thay fact hay thành viên khác.

**Đầu ra cần nộp:** Số nhóm target trùng, số fact key bị ảnh hưởng, rows/keys/bản sao dư và hai tổng của ca C. Chỉ rõ hai phép đếm “một khách hàng trùng” và “ba bản sao fact dư” khác nhau. Viết một quyết định không dùng MIN/DISTINCT.

### Bài 3. Hai cách làm báo cáo có vẻ sạch

**Đầu vào:** A dùng Inner trên fixture chuẩn. B dùng Left rồi lọc region không NULL. Hai biến thể độc lập.

**Đầu ra cần nộp:** Danh sách fact mất, số dòng và tổng VND/USD của từng biến thể. Phân biệt NULL_ATTR, NO_MEMBER, NULL_FK. Nếu yêu cầu vẫn là giữ mọi chứng từ, viết kết luận cho từng biến thể.

### Bài 4. Count và tiền không đổi nhưng vùng sai

**Đầu vào:** Từ ca B, thay riêng region của F01 thành SOUTH và F03 thành NORTH. Không đổi member key, amount hay field khác.

**Đầu ra cần nộp:** Số missing/extra/copies/changed của `compare`; tổng VND/USD toàn tập và hai nhóm NORTH/VND, SOUTH/VND. Nêu hai bằng chứng cùng chỉ ra sai: payload theo fact key và bucket kiểm soát. Không sửa expected cho khớp candidate.

### Bài 5. Hai giao dịch thật cùng giá trị trình bày

**Đầu vào:** Thêm F11 như trong oracle: S4A/100/0L/VN10/2026/000008/001, customer C01, VND1000000. Sau ghép, một giao diện bỏ hết khóa và chỉ xuất customer, region, currency, signedMinor rồi DISTINCT.

**Đầu ra cần nộp:** Số dòng/khóa đúng, tổng VND/USD đúng, số tuple trình bày phân biệt và giao dịch nào bị che. Giải thích vì sao hai dòng có giá trị hiển thị bằng nhau không tự là replay. Đề xuất lớp bằng chứng vẫn giữ khóa mà không ép mọi báo cáo hiển thị toàn bộ khóa.

### Bài 6. Hồ sơ “PASS” chưa có runtime

**Đầu vào:** Oracle B đạt. Target lại được bổ sung bản trùng C88 như J; consumer thật chưa xác minh dùng MAP4 hay mapping cũ; reviewer chỉ có ảnh P0 mười dòng và một screenshot analytical tám nhóm. Không có bằng chứng audience hai phía giống nhau.

**Đầu ra cần nộp:** Một biên bản ngắn tách dữ liệu fixture, target integrity, khả năng so sánh consumer và runtime. Ghi chủ cung cấp từng bằng chứng thiếu, không tự cấp quyền hoặc deploy. Nêu một tiêu chí nghiệm thu lại ở dạng Given–When–Then, cùng điều kiện không được mở cổng phân vùng đầy đủ khi F04/F05/F06 chưa được giải quyết.

<details>
<summary>Đáp án tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** Fact10; dimension toàn ảnh7; fact có đối tác8; nhóm8. Tổng VND1690000/USD13000 minor; SourceRows10. Tám nhóm chứa đóng góp của mười fact, trong đó NORTH/VND và UNASSIGNED/VND mỗi nhóm chứa hai fact. Giữ đủ bảy thành phần fact key ở lớp chi tiết hoặc bridge đã kiểm, không SUM lại measure nhóm đã lặp khi drill-back.

**Bài 2.** Một nhóm target trùng là S4A/100/VN10/C01; ba fact key F01/F02/F07 bị ảnh hưởng. Output13 dòng/10 khóa/3 bản sao dư; VND2490000/USD25345. VND tăng800000 do1000000−200000, USD tăng12345. HOLD target và consumer; giao chủ dimension xác minh phiên bản/mapping đúng, không tự lấy bản đầu hoặc MIN region.

**Bài 3.** Inner mất F05/F06, còn8 dòng, VND1600000/USD13000. Left rồi lọc region mất F04/F05/F06, còn7 dòng, VND1300000/USD13000. F04 có member nhưng thiếu region; F05 có foreign key không tìm được member; F06 thiếu foreign key. Cả hai không đáp ứng hợp đồng bảo toàn mọi chứng từ. Hai tổng USD không đổi không làm các biến thể đúng.

**Bài 4.** Missing0/extra0/copies0/changed2. Hai tổng toàn tập vẫn VND1690000/USD13000. NORTH/VND=-200000; SOUTH/VND=1000000. Member key của F01 vẫn là khách NORTH nhưng region bị đổi sai; F03 tương tự. Đây không phải một phiên bản dimension mới hợp lệ vì đề không đổi ảnh R1 hay quy tắc. Giữ HOLD, chỉ ra đúng hai payload và hai bucket lệch.

**Bài 5.** Đúng phải11 dòng/11 khóa; VND2690000/USD13000. Có10 tuple trình bày phân biệt; F01/F11 giống customer/region/currency/amount nhưng khác document nên một tuple DISTINCT che một giao dịch. Replay phải được xác định theo danh tính và hợp đồng nhận lại, không theo số tiền hiển thị. Có thể giữ bảng chi tiết được bảo vệ hoặc bridge theo cùng manifest để drill-back; báo cáo tổng không cần phơi mọi khóa nhưng phải truy được đóng góp trong quyền cho phép.

**Bài 6.** Fixture B PASS logic bảo toàn, không phải PASS consumer. Target J HOLD vì C88 trùng dù chưa ảnh hưởng mười fact. Khả năng so sánh consumer UNKNOWN do chưa có cùng mapping/ảnh/audience; runtime NOT_EXECUTED. Chủ master xác minh C88 và ảnh target; model owner cung cấp phiên bản association/runtime; chủ consumer xác nhận query shape, cut và audience được phép; chủ dữ liệu xử lý F04/F05/F06. Given target đúng hợp đồng và hai phía cùng manifest có bằng chứng, When P2/readback đầy đủ khớp expected theo khóa/payload/multiplicity và P3 hồi tổng/SourceRows, Then mới PASS bảo toàn đúng phạm vi; phân vùng đầy đủ vẫn HOLD nếu ba ngoại lệ bắt buộc chưa được xác nhận xử lý. Không tự bỏ DAC hoặc deploy để tạo bằng chứng thiếu.

</details>


## Câu hỏi tự kiểm tra

Trả lời ngắn theo đúng phạm vi bài trước khi mở gợi ý; các câu này kiểm lý do ra quyết định, không yêu cầu chạy lại bài thực hành.

1. Vì sao P0 không đổi sau khi khai báo association chưa chứng minh mapping đúng hoặc target duy nhất?
2. Khóa fact có bảy cột nhưng mapping đến dimension chỉ có bốn cột. Vì sao hai số lượng này không mâu thuẫn?
3. Dimension duy nhất theo khóa có tự chứng minh coverage đầy đủ hoặc đủ điều kiện cam kết EXACT ONE không?
4. Nếu target có nhiều phiên bản khách hàng hợp lệ, tại sao không dùng MIN(region) hoặc bản ghi ngày mới nhất để biến quan hệ thành một-một?
5. Một validation rule không khả dụng do DAC/input parameter/nguồn remote thì hồ sơ phải ghi gì, và vì sao không đổi cấu hình để có kết quả xanh ngay?
6. Vì sao số changed của oracle chỉ được diễn giải sau khi xét multiplicity ở khóa actual, thay vì dùng changed0 để kết luận ca fan-out đúng payload?
7. Những thay đổi nào làm kết luận M17 cần được kiểm lại dù SQL blueprint và tổng tiền toàn tập không đổi?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** P0 chỉ đọc fact và chưa dùng thuộc tính target, nên không quan sát đường mapping khi navigation. Cần kiểm toàn target và một phép đọc P2 có member key/region/quality; J cho thấy target sai vẫn có thể không đổi output hiện tại.

**Câu 2.** Bảy cột nhận dạng dòng chứng từ; bốn cột nhận dạng khách hàng trong namespace của fixture. Ledger/year/document/item không phải key dimension này, còn customer là foreign key/payload chứ không tạo danh tính fact mới khi khách hàng được sửa.

**Câu 3.** Không. Tính duy nhất chỉ chặn nhiều đối tác cùng khóa; C99 vẫn có thể thiếu và customer của F06 vẫn NULL. Cần chứng minh coverage riêng và chỉ dùng thuộc tính cardinality thực sự được object hỗ trợ; bài không gán setting Join node cho editor association.

**Câu 4.** Phải xác định grain phiên bản và ngày/điều kiện hiệu lực được sản phẩm yêu cầu. MIN hoặc “mới nhất” không gắn với ngày nghiệp vụ chỉ chọn tùy tiện một candidate, có thể đổi lịch sử phân vùng mà vẫn giữ tổng tiền.

**Câu 5.** Ghi rule/phạm vi, phần chưa kiểm, điều kiện gây không khả dụng và owner cung cấp bằng chứng hợp lệ. Không có kết quả không phải PASS; đổi DAC, replicate hay tạo object có tác động riêng, vượt phạm vi quan sát của hồ sơ hiện tại.

**Câu 6.** Khi một key có nhiều actual, hàm cố ý không chọn một payload làm đại diện; copies mới là cổng lỗi cần xử lý trước. changed0 trong tập có duplicate không chứng minh mọi bản sao đúng; chỉ so payload một-một sau khi dữ liệu đủ điều kiện hoặc báo rõ metric chưa bao quát.

**Câu 7.** Ảnh fact/dimension, mapping/namespace, vai trò, thời gian, audience, filter, tập cột hoặc grain consumer và phiên bản runtime đều có thể đổi phạm vi chứng nhận. Cần expected/bằng chứng thích hợp cho lần kiểm mới; không tái dùng PASS fixture để xác nhận consumer hay ảnh chưa quan sát.

</details>

## Checklist nghiệm thu

- [ ] Manifest giữ đúng FACT_C17/CUSTOMER_R1/MAP4, vai trò Customer, audience và query shape; thiếu ngữ cảnh ghi UNKNOWN.
- [ ] Bảy cột khóa fact và bốn cột key dimension giữ namespace, dạng chuỗi và số 0 đầu; không trộn danh tính với nhãn hiển thị.
- [ ] Mapping phủ đủ bốn target key theo hợp đồng, không suy từ tên cột hoặc chép setting Join node sang association.
- [ ] Kiểm toàn ảnh target, gồm C88/client200 chưa dùng; target trùng hoặc key lỗi giữ HOLD dù output hiện tại không đổi.
- [ ] P2 thật sự dùng member key/region/quality và so expected độc lập; P0 không được ghi là đã kiểm navigation.
- [ ] Mười khóa fact được so đủ hai phía và multiplicity; F03=0 cùng các amount âm không bị lọc hoặc DISTINCT mất.
- [ ] NULL_ATTR, NO_MEMBER và NULL_FK có cờ riêng; không dùng region NULL hay COUNT(region) như bằng chứng không match.
- [ ] VND1690000/USD13000 minor được kiểm riêng, cùng với payload và từng bucket; grand total không che ca F/G.
- [ ] P3 có tám nhóm, SourceRows10; zero suppression không bị nhầm với mất fact và drill-back không cộng lặp measure nhóm.
- [ ] Các ca C/H/I/J có kết luận target/mapping riêng; không dùng MIN, bản đầu hoặc metadata ONE để chữa lỗi.
- [ ] Biên bản tách PASS bảo toàn fixture, HOLD phân vùng đầy đủ, UNKNOWN consumer và SAP runtime chưa kiểm; ngoại lệ có owner.
- [ ] Bằng chứng đúng quyền/phạm vi; không có dữ liệu thật, bí mật, impersonation, deploy hoặc đổi DAC để hoàn tất bài.

## 9. Ghi nhớ khi chuyển từ fixture sang sản phẩm dữ liệu

Một association tốt phải giữ được ba điều cùng lúc: **danh tính dòng giao dịch**, **đối tác đúng nghĩa** và **ngữ cảnh tiêu thụ đã kiểm**. Sơ đồ đẹp không thay target uniqueness. Count không đổi không thay so payload. Grand total đúng không thay đối chiếu từng vùng. Một report ít hàng hơn chưa chắc mất fact, nhưng việc nhóm làm mất bề mặt khóa càng khiến đường drill-back và SourceRows cần được thiết kế rõ.

Không đánh đồng PASS bảo toàn với dữ liệu đã hoàn hảo. Bản sao đúng có thể giữ nguyên một ngoại lệ nguồn; điều đúng là giữ ngoại lệ có tên và trách nhiệm, không âm thầm loại nó khỏi số đo rồi nhận đã sạch. F04/F05/F06 cần quyết định nghiệp vụ riêng trước khi nhận rằng mọi chứng từ đã được phân vùng đầy đủ.

Khi có thay đổi nguồn, target, vai trò, thời gian, audience hoặc consumer query, phải xem lại phạm vi chứng nhận. Một hợp đồng C17/R1 không chứng nhận C18/R2. Mã oracle và con số trong bài chỉ giúp thấy các lỗi cụ thể; chúng không bảo đảm mọi hành vi SAP runtime và không cấp phép sửa môi trường thật.

## Tài liệu tham khảo

Các nguồn chính thức dưới được mở và đối chiếu ngày **17/12/2026**. Nút, quyền và tính năng có thể phụ thuộc release/loại object; khi áp dụng phải kiểm đúng môi trường. Fixture LAB_ASSOC07_M17, schema, metric so sánh, ngưỡng HOLD và oracle là thiết kế học tập, không phải dữ liệu thử chuẩn hay SLA của SAP.

1. [Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md): quan hệ ngữ nghĩa, target dimension và mapping.
2. [Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md): key không NULL/duy nhất, compound key và yêu cầu theo semantic usage.
3. [Add a Dimension to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-dimension-to-an-analytic-model-4caf098.md): chọn dimension và thuộc tính được model dùng.
4. [Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md): loại join, mapping và cardinality của Join node, không đồng nhất mọi setting với association.
5. [Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md): key, referential integrity, unique target values và điều kiện khả dụng.
6. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): quyền preview, node và giới hạn số dòng hiển thị.
7. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): preview tổng hợp, navigation và zero suppression.
8. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt định nghĩa design-time và runtime.
