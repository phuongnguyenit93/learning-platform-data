# Tạo dimension có khóa, thuộc tính và văn bản

> **Trọng tâm bài học:** Dimension phải giữ một danh tính thành viên ổn định, còn thuộc tính và văn bản chỉ bổ sung cách phân loại hoặc đọc danh tính đó. **Nguyên tắc cốt lõi:** Chốt khóa, namespace, ảnh dữ liệu và chính sách ngôn ngữ trước khi ghép; nghiệm thu riêng bảo toàn chứng từ, chất lượng enrichment và bằng chứng consumer.

## Mục tiêu học tập

- Thiết kế grain và khóa dimension/text đủ namespace, phân biệt representative key với bộ khóa định danh.
- Gán vai trò thuộc tính, Language và Text đúng mục đích, không dùng tên hoặc mã phân loại làm số đo.
- Lập mapping association đầy đủ và chính sách chọn bản dịch/fallback có thể kiểm chứng.
- Tính coverage theo đúng mẫu số master hoặc fact, bảo toàn khóa và tổng riêng từng currency.
- Phát hiện trùng master/text, mất dòng 0, sai thuộc tính và fallback trái hợp đồng bằng expected độc lập.
- Viết hồ sơ PASS/HOLD có phạm vi, owner và giới hạn chưa kiểm SAP runtime.

## 1. Từ mã trên chứng từ đến một thành viên phân tích

Báo cáo hiển thị hai dòng đều mang tên **An Phú**. Một dòng thuộc công ty VN10, dòng còn lại thuộc VN20. Nếu lấy tên làm khóa, hai khách hàng bị gộp. Nếu chỉ lấy mã C001, những thành viên ở hệ thống hoặc client khác cũng có thể bị gộp. Nếu ghép tất cả ngôn ngữ của bảng tên vào dòng chứng từ, số tiền có thể nhân đôi dù dữ liệu nguồn không hề có giao dịch mới.

Một dimension tốt không chỉ làm báo cáo đẹp hơn. Nó cung cấp một danh tính ổn định để nhóm số đo, các thuộc tính có nghĩa để phân tích và văn bản để con người đọc được danh tính ấy. Ba phần này liên quan nhưng không thay thế nhau:

- **Khóa:** Thành viên nào đang được nói tới?
- **Thuộc tính:** Thành viên đó được phân loại ra sao ở ảnh dữ liệu đang dùng?
- **Văn bản:** Người xem nên đọc tên gì trong ngôn ngữ đã chọn?

Bài thuộc chương **Mô hình Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là xây dựng và kiểm chứng sản phẩm dữ liệu từ chứng từ SAP, không phải dựng một danh mục tên rời khỏi số liệu. Ta sẽ thiết kế dimension khách hàng, text entity và mối liên hệ với fact; sau đó kiểm chứng rằng việc thêm ngữ cảnh không làm thay đổi khóa chứng từ, dấu tiền hay tổng theo currency.

**Ranh giới thực hành:** Tất cả hệ thống, client, công ty, khách hàng, tên và số tiền dưới đây là tổng hợp. Các tên `DIM_LAB_CUSTOMER`, `TXT_LAB_CUSTOMER` và `SYN_DIM02_C17` là thiết kế học tập, không phải object chuẩn SAP. JavaScript chỉ xử lý mảng trong bộ nhớ, không kết nối mạng, đọc SAP, tạo bảng, triển khai view hay ghi cơ sở dữ liệu. Các thao tác trong Data Builder là kế hoạch thiết kế để hiểu công cụ, không phải xác nhận đã thực hiện trên một tenant. Không cần và không đưa mật khẩu, token, chứng từ thật hoặc thông tin cá nhân vào bài.

### 1.1 Phạm vi sản phẩm phải có trước khi chọn khóa

Sản phẩm của tình huống là danh mục **khách hàng trong phạm vi công ty tại một ảnh dữ liệu cố định**. Không khẳng định company là thành phần khóa chuẩn của mọi business partner SAP. Hợp đồng của object nguồn trong lab quy định bốn cột định danh: `SYS`, `CLIENT`, `COMPANY`, `CUSTOMER`. Khi áp dụng thật, người mô hình phải xác minh metadata, phạm vi master data và cách tái sử dụng mã của chính nguồn được giao.

Ta không xử lý lịch sử hiệu lực trong fixture chính. Các dimension và text đều thuộc cùng manifest `SYN_DIM02_C17`, chốt lúc `2026-12-01T02:00:00Z`. Ngày này chỉ là mốc của dữ liệu tổng hợp. Một dimension đổi nhóm sau thời điểm đó phải có một ảnh hoặc quy tắc thời gian khác, không âm thầm sửa nghĩa của ảnh C17.

Đầu ra cần bàn giao gồm:

1. Hợp đồng khóa/grain của dimension và text entity.
2. Bảng thuộc tính, vai trò semantic và mapping association.
3. Kết quả kiểm dữ liệu gốc, dữ liệu bổ sung và các ngoại lệ.
4. Kết quả mô phỏng lựa chọn nhãn cho ngôn ngữ `vi` và `en`.
5. Biên bản tách kết luận đúng cấu trúc, đúng enrichment và phần SAP runtime chưa kiểm.

### 1.2 Những tên gọi dễ nhầm

| Khái niệm | Trong tình huống | Không được suy thành |
|---|---|---|
| Business Name của object/cột | Tên thân thiện như “Khách hàng theo công ty” | Giá trị tên khách hàng trong từng dòng |
| Technical Name | Tên dùng để tham chiếu object/cột | Khóa nghiệp vụ của một thành viên |
| CUSTOMER | Mã trong miền SYS/CLIENT/COMPANY | Mã duy nhất toàn doanh nghiệp |
| CUSTOMER_NAME | Nội dung đọc theo ngôn ngữ | Khóa, tiêu chí khử trùng hoặc quyền truy cập |
| SEGMENT, REGION | Thuộc tính phân nhóm tại ảnh C17 | Số đo có thể SUM |
| Text association | Quan hệ ngữ nghĩa để cấp nhãn | Lệnh dịch tự động hoặc phép sửa lỗi master |
| Representative key | Cột đại diện trong khóa ghép | Quyền bỏ các thành phần khóa còn lại |
| Fallback text | Văn bản dự phòng được cấu hình và kiểm | Tự tìm bất kỳ ngôn ngữ khác trong bảng tên |

## 2. Thiết kế khóa và thuộc tính trước văn bản

### 2.1 Grain của dimension

Câu phát biểu kiểm được của lab là:

> Mỗi dòng dimension biểu diễn đúng một bộ SYS/CLIENT/COMPANY/CUSTOMER trong manifest C17; không có khóa rỗng, không có hai dòng cùng bộ khóa, kể cả khi payload giống hệt nhau.

Từ đó suy ra:

- `CUSTOMER` phải giữ dạng chuỗi, không dùng phép chuyển sang số.
- Không trim, viết hoa hay bỏ tiền tố định danh nếu chưa có quy tắc nguồn chấp thuận.
- Hai dòng cùng CUSTOMER nhưng khác COMPANY vẫn là hai thành viên hợp lệ.
- Hai thành viên cùng CUSTOMER_NAME vẫn độc lập.
- Thêm LANGUAGE vào **dimension** để chữa trùng do join text là thay grain sai. Ngôn ngữ thuộc text entity, không làm một khách hàng trở thành hai khách hàng.

SAP yêu cầu khóa không null và tổ hợp khóa duy nhất; với khóa ghép, representative key hỗ trợ công cụ phân tích nhưng không làm các khóa khác mất vai trò. Trong lab, chọn CUSTOMER làm representative key và giữ cả bốn thành phần định danh. [SAP: Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md).

### 2.2 Hợp đồng cột của DIM_LAB_CUSTOMER

| Cột lab | Kiểu thiết kế | Key | Semantic Type | Vai trò và quy tắc lab |
|---|---|---|---|---|
| SYS | String(8) | Có | None | Namespace hệ thống; không thay bằng nhãn công ty |
| CLIENT | String(3) | Có | None | Giữ số 0 đầu; không bỏ vì mẫu hiện chỉ có ít client |
| COMPANY | String(4) | Có | None | Phạm vi của mã khách hàng trong lab |
| CUSTOMER | String(8) | Có | None | Representative key; mã bền theo hợp đồng nguồn |
| SEGMENT | String(16) | Không | None | RETAIL/WHOLESALE/PUBLIC/EXPORT theo danh mục lab |
| REGION | String(16) | Không | None | Có thể null; null chưa được coi là NORTH hoặc UNASSIGNED đã có thật |
| DEFAULT_NAME | String(80) | Không | Text | Văn bản dự phòng được duyệt; có thể null |
| SOURCE_CUT | String(24) | Không | None | Metadata lab: mọi dòng phải là C17 |

Các độ dài là lựa chọn cho fixture, không phải độ dài chuẩn của trường SAP tương ứng. Trước triển khai thật, cần kiểm giá trị dài nhất, kiểu nguồn, Unicode và quy tắc chuyển đổi. Chọn String(8) trong ví dụ không cho phép cắt mã dài hơn tám ký tự ngoài đời.

REGION null không làm khóa D02 thiếu. Đây là một thành viên đã tìm thấy nhưng thuộc tính vùng chưa được cung cấp. Trái lại, CUSTOMER null trong một fact không tạo được khóa dimension hợp lệ. Hai tình huống cần hai nhãn chất lượng khác nhau; ghép cả hai thành một nhóm “Không xác định” sẽ làm người dùng không biết cần sửa master hay cần bổ sung khóa trên fact.

Một số thuộc tính là mã trông giống số, chẳng hạn vùng `01` hoặc nhóm `10`. Nếu ý nghĩa là phân loại, không gán thành measure chỉ vì kiểu nguồn là số. Cũng không lấy hạn mức hay số dư hiện tại của khách hàng làm một thuộc tính rồi cộng theo dòng fact; bài này chỉ dùng thuộc tính phân loại, không giải quyết số đo bán cộng hoặc snapshot balance.

### 2.3 Dimension semantic không tự sửa dữ liệu

Trong Data Builder, entity có Semantic Usage **Dimension** diễn đạt rằng các thuộc tính dùng để phân loại số đo; dimension cần ít nhất một khóa. Có thể có các association và kiểm tra dữ liệu riêng. [SAP: Create a Dimension to Categorize Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md).

Lựa chọn semantic không chứng minh khóa của ảnh hiện tại đã sạch. Người học vẫn cần kiểm:

- Tất cả thành phần khóa đều tồn tại, không null/rỗng theo hợp đồng lab.
- Tổ hợp khóa không trùng, không xung đột payload.
- Cột đầu ra không làm mất namespace do projection.
- Các thuộc tính và SOURCE_CUT khớp expected độc lập.
- Fact bắt buộc phân nhóm có tìm được dimension đúng scope hay không.

Đừng để một view “trông như bảy dòng” thay cho bằng chứng đó. Một dòng bị mất và một dòng trùng có thể bù count; đổi REGION giữa hai khách hàng cũng không đổi count hoặc tổng toàn công ty.

## 3. Văn bản đa ngôn ngữ là một entity có grain khác

### 3.1 Hợp đồng của TXT_LAB_CUSTOMER

Text entity của lab có grain **một bộ khóa dimension + một ngôn ngữ tại ảnh C17**. Nó không chứa SEGMENT hay REGION; những thuộc tính này nằm trong dimension, không được sao chép thành nhiều bản theo ngôn ngữ.

| Cột lab | Key | Semantic Type | Nội dung |
|---|---|---|---|
| SYS | Có | None | Miền định danh như dimension |
| CLIENT | Có | None | Client nguồn |
| COMPANY | Có | None | Công ty trong hợp đồng |
| CUSTOMER | Có | None | Identifier được cấp text; representative identifier của lab |
| LANG | Có | Language | `vi` hoặc `en` theo hợp đồng fixture |
| CUSTOMER_NAME | Không | Text | Chuỗi không null/rỗng theo quy tắc chất lượng lab |
| SOURCE_CUT | Không | None | C17, không là thành phần khóa nghiệp vụ |

Text entity dùng Semantic Usage **Text**; identifier có vai trò khóa, language cũng là khóa nhưng có semantic type Language, còn cột tên có semantic type Text. Kiểu/độ dài ngôn ngữ phải phù hợp định dạng giá trị. [SAP: Create a Text Entity for Attribute Translation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-text-entity-for-attribute-translation-b25726d.md).

Trong fixture, `vi` là mã để mô phỏng nhãn tiếng Việt ngoại tuyến. Điều đó không tự chứng minh ngôn ngữ truy cập dữ liệu này đã được consumer hoặc phiên bản SAP Analytics Cloud cụ thể hỗ trợ. Hồ sơ áp dụng thật phải kiểm danh sách language của client, kiểu nguồn và đường tiêu thụ. Không hứa rằng đổi ngôn ngữ giao diện luôn đổi đúng ngôn ngữ dữ liệu.

### 3.2 Mapping text association không phải mapping ngôn ngữ bằng tay

Quan hệ dự kiến `DIM_LAB_CUSTOMER → TXT_LAB_CUSTOMER` ánh xạ bốn identifier:

| Nguồn dimension | Đích text entity | Phải kiểm |
|---|---|---|
| SYS | SYS | Cùng miền mã, cùng ảnh |
| CLIENT | CLIENT | Không chuyển kiểu làm mất số 0 |
| COMPANY | COMPANY | Không cấp tên VN10 cho VN20 |
| CUSTOMER | CUSTOMER | Đủ identifier; không chỉ map cột có cùng tên hiển thị |

Trong thiết kế text association của SAP, map các identifier key của text entity, không map Language như một identifier nghiệp vụ từ dimension. Với khóa ghép, bản dịch dành cho representative key. Có thể chọn cột Text tại nguồn làm Fallback Text khi không có bản dịch cho record/language. [SAP: Create an Association to a Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md#loio66c6998af9974dac8f54a46515777560__section_text).

Ở đây DEFAULT_NAME chỉ được dùng làm fallback cho association này. Không vừa cấu hình nó như local label riêng của CUSTOMER vừa tái dùng cùng cột cho nhiều mục đích semantic mà không kiểm giới hạn công cụ. Việc chọn association/local text trong trường Text / Association phải được xác nhận rõ, không chỉ tạo object rồi chờ công cụ tự đoán. [SAP: Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md).

### 3.3 Chính sách nhãn của lab

Quy tắc này là hợp đồng mô phỏng, không phải cam kết rằng mọi client hiển thị giống hệt:

1. Nếu không tìm được dimension: giữ fact, gắn `NO_DIMENSION`, không đi tìm text chỉ bằng CUSTOMER.
2. Nếu tìm được dimension và đúng một text hợp lệ của ngôn ngữ yêu cầu: dùng text, ghi `TRANSLATED` cùng ngôn ngữ.
3. Nếu không có text của ngôn ngữ yêu cầu và DEFAULT_NAME có giá trị: dùng DEFAULT_NAME, ghi `FALLBACK_LOCAL`.
4. Nếu không có cả hai: label=null, ghi `NO_TEXT`; vẫn giữ dimension key và fact.
5. Nếu có hơn một text cho cùng identifier/ngôn ngữ: HOLD trước khi dựng output, không chọn MAX, MIN, dòng cuối hoặc tên đẹp nhất.
6. Nếu dòng text có null/rỗng ở nội dung bắt buộc: đó là lỗi chất lượng text; fixture từ chối thay vì đoán engine có coi như “thiếu bản dịch” để fallback hay không.

Đặc biệt, lab **không** tự áp chuỗi `vi → en → mã`. D03 có text `en` nhưng không có `vi` và không có DEFAULT_NAME; yêu cầu `vi` cho D03 phải ra NO_TEXT, không lặng lẽ hiển thị Blue River. Nếu doanh nghiệp muốn fallback nhiều ngôn ngữ, cần hợp đồng riêng, thứ tự rõ, nhãn ngôn ngữ thực dùng và kiểm chứng trên client; không tự gán thành tính năng mặc định của text association.

Cột Text chỉ nói rằng giá trị là nội dung đọc được; nó không phải dịch máy. Semantic Type Language cũng không là hàm chuyển `E` thành `en` cho mọi nguồn. Với fixture hai ký tự, oracle chỉ chuẩn hóa hoa/thường để phát hiện bản trùng ngôn ngữ; không tuyên bố mô hình đó mô phỏng toàn bộ bộ phân giải locale của SAP. [SAP: Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md).

## 4. Fixture C17: đủ dữ kiện để tính trước

### 4.1 Bảy thành viên dimension

Các cột trong bảng là giá trị gốc của manifest C17. `NULL` biểu diễn thiếu giá trị thực, không phải chuỗi bốn ký tự. D07 có master và text nhưng chưa có fact; nó vẫn là thành viên hợp lệ của dimension.

| ID | SYS | CLIENT | COMPANY | CUSTOMER | SEGMENT | REGION | DEFAULT_NAME |
|---|---|---|---|---|---|---|---|
| D01 | S4A | 100 | VN10 | C001 | RETAIL | NORTH | Khách hàng 001 - VN10 |
| D02 | S4A | 100 | VN10 | C002 | WHOLESALE | NULL | Khách hàng 002 - VN10 |
| D03 | S4A | 100 | VN10 | C003 | RETAIL | SOUTH | NULL |
| D04 | S4A | 100 | VN20 | C001 | PUBLIC | CENTRAL | Khách hàng 001 - VN20 |
| D05 | S4A | 200 | VN10 | C001 | RETAIL | EAST | Khách hàng 001 - client200 |
| D06 | S4B | 100 | VN10 | C001 | EXPORT | WEST | Khách hàng 001 - S4B |
| D07 | S4A | 100 | VN10 | C004 | RETAIL | NORTH | Khách hàng 004 |

Chỉ chọn CUSTOMER làm key sẽ nhìn thấy C001 bốn lần. Đây không phải bốn bản sao cùng khách hàng theo hợp đồng lab; đó là bốn thành viên khác namespace. D02 REGION=null là một ngoại lệ thuộc tính được phép trong dimension bảo toàn, nhưng là điều kiện chưa đạt nếu sản phẩm yêu cầu vùng cho mọi chứng từ.

### 4.2 Chín dòng text

| ID | Dimension tương ứng | LANG | CUSTOMER_NAME |
|---|---|---|---|
| T01 | D01 | vi | An Phú |
| T02 | D01 | en | An Phu |
| T03 | D02 | en | Minh Long |
| T04 | D03 | en | Blue River |
| T05 | D04 | vi | An Phú |
| T06 | D04 | en | An Phu Public |
| T07 | D05 | vi | An Phú 200 |
| T08 | D06 | vi | An Phú B |
| T09 | D07 | vi | Dự phòng |

Khi chuyển bảng gọn này thành dữ liệu, thay D01–D07 bằng **đủ bốn cột identifier** của bảng dimension, không lưu ID minh họa như một khóa SAP có thật. Mọi dòng text có SOURCE_CUT=C17.

Text C17 sạch về uniqueness và nội dung. Nó chưa đầy đủ hai ngôn ngữ cho mọi dimension: vi có 5/7 thành viên, en có 4/7. Hai tỷ lệ này dùng mẫu số bảy thành viên master; không thay mẫu số bằng số dòng fact hoặc chín dòng text. Thiếu bản dịch là phát hiện chất lượng riêng, không có nghĩa khóa dimension thiếu.

### 4.3 Mười dòng fact dùng để kiểm enrichment

Mỗi Fxx là một dòng chứng từ riêng có khóa `SYS/CLIENT/COMPANY/YEAR/DOCUMENT/ITEM`; CUSTOMER là foreign key, không phải một phần khóa dòng. YEAR=2026 và ITEM=`001` cho mọi dòng. DOCUMENT giữ chuỗi có số 0 đầu. `signedMinor` đã có dấu theo hợp đồng, VND scale 0 và USD scale 2; không đổi dấu thêm.

| ID | SYS | CLIENT | COMPANY | DOCUMENT | CUSTOMER | currency | signedMinor |
|---|---|---|---|---|---|---|---|
| F01 | S4A | 100 | VN10 | 000001 | C001 | VND | 1200000 |
| F02 | S4A | 100 | VN10 | 000002 | C001 | VND | -200000 |
| F03 | S4A | 100 | VN10 | 000003 | C002 | VND | 500000 |
| F04 | S4A | 100 | VN10 | 000004 | C003 | VND | 0 |
| F05 | S4A | 100 | VN20 | 000005 | C001 | VND | 300000 |
| F06 | S4A | 200 | VN10 | 000006 | C001 | VND | 400000 |
| F07 | S4B | 100 | VN10 | 000007 | C001 | USD | 12345 |
| F08 | S4A | 100 | VN10 | 000008 | C099 | USD | -345 |
| F09 | S4A | 100 | VN10 | 000009 | NULL | VND | 50000 |
| F10 | S4A | 100 | VN10 | 000010 | C002 | USD | 2000 |

Không thay F08 bằng một khách hàng gần giống. F09 cũng không được match với một dòng dimension có CUSTOMER=null. Lab giữ hai fact và gắn ngoại lệ, để tổng chứng từ được giải trình. Nó không tự cho phép sử dụng phân tích theo nhóm khách hàng khi còn thiếu master.

### 4.4 Chuẩn đầu ra vi được viết độc lập

Trước khi đọc oracle, tự điền bảng kết quả từ ba bảng trên. Đây là chuẩn mô tả lab, không được tính bằng cách sao chép output của chính hàm đang kiểm.

| Fact | Dimension | SEGMENT | REGION | label vi | labelStatus |
|---|---|---|---|---|---|
| F01 | D01 | RETAIL | NORTH | An Phú | TRANSLATED |
| F02 | D01 | RETAIL | NORTH | An Phú | TRANSLATED |
| F03 | D02 | WHOLESALE | NULL | Khách hàng 002 - VN10 | FALLBACK_LOCAL |
| F04 | D03 | RETAIL | SOUTH | NULL | NO_TEXT |
| F05 | D04 | PUBLIC | CENTRAL | An Phú | TRANSLATED |
| F06 | D05 | RETAIL | EAST | An Phú 200 | TRANSLATED |
| F07 | D06 | EXPORT | WEST | An Phú B | TRANSLATED |
| F08 | Không có | NULL | NULL | NULL | NO_DIMENSION |
| F09 | Không có | NULL | NULL | NULL | NO_DIMENSION |
| F10 | D02 | WHOLESALE | NULL | Khách hàng 002 - VN10 | FALLBACK_LOCAL |

Kết quả vi phải có đúng 10 khóa fact, không thêm bản sao. Có 8 fact match dimension, 2 fact không match; trong 8 fact match, 5 dùng bản dịch, 2 dùng fallback local, 1 không có text. Có 2 fact thuộc dimension đã biết nhưng REGION null, khác với 2 fact không có dimension.

Tính tiền độc lập:

- VND: `1200000 - 200000 + 500000 + 0 + 300000 + 400000 + 50000 = 2250000`.
- USD: `12345 - 345 + 2000 = 14000` minor units, tương đương 140,00 USD theo scale lab.
- Không có “tổng 2264000” hợp lệ bằng cách cộng hai currency.

Nếu lọc chỉ các dòng có text vi ngay sau inner join, còn F01/F02/F05/F06/F07: 5 dòng, VND=1700000 và USD=12345 minor. So với toàn nguồn, VND giảm 550000 và USD giảm 1655: bỏ khoản âm F08 làm USD tăng 345, nhưng bỏ khoản dương F10 làm USD giảm 2000. Nếu chỉ bỏ riêng F08, tổng USD sẽ tăng thành 14345 dù mất chứng từ; vì vậy hướng tăng hay giảm của tổng cũng không đủ chẩn đoán coverage.

Nếu join mọi ngôn ngữ nhưng không chọn language, D01 và D04 có hai text. F01/F02/F05 bị nhân thêm một lần: 13 dòng, VND=3550000, USD=14000. USD vẫn khớp, nhưng không cứu được phép ghép sai.

## 5. Kế hoạch biểu diễn trong Data Builder

```mermaid
flowchart TD
    A["Chốt manifest C17 và sản phẩm cần giao"] --> B["Giữ đủ bốn identifier và grain dimension"]
    B --> C{"Master và text đạt khóa, cut, nội dung?"}
    C -- Chưa --> H["HOLD cấu trúc: giữ xung đột và owner"]
    C -- Có --> D["Map identifier và chọn ngôn ngữ yêu cầu"]
    D --> E{"Fact tìm đúng dimension?"}
    E -- Không --> N["Giữ fact với NO_DIMENSION"]
    E -- Có --> F{"Có đúng một text của ngôn ngữ?"}
    F -- Có --> T["Dùng TRANSLATED, giữ ngôn ngữ thực dùng"]
    F -- Không --> L["Dùng fallback local được duyệt hoặc NO_TEXT"]
    N --> R["So khóa, payload và tổng từng currency"]
    T --> R
    L --> R
    R --> Q["Đánh giá riêng coverage master, vùng và nhãn"]
    Q --> K["Lưu biên bản và cổng consumer chưa kiểm"]
```

Sơ đồ mô tả hợp đồng kiểm chứng của lab, không phải dấu vết đã chạy trên SAP. Cổng text trùng được xử lý trước khi chọn nhãn, nên nhánh không có text không bao gồm trường hợp có nhiều text để tùy ý chọn một.

### 5.1 Phiếu thiết kế thay cho thao tác không được quan sát

Các bước sau là **thiết kế dự kiến** cho một standard space phù hợp, không phải yêu cầu import, save/deploy hoặc expose object thật để hoàn tất bài:

1. Chốt nguồn master đã chuẩn bị ở đúng cut C17 và cột đủ định danh.
2. Dự kiến một table hoặc view đầu ra `DIM_LAB_CUSTOMER`; ghi Semantic Usage Dimension, Dimension Type Standard.
3. Ghi rõ bốn key, representative CUSTOMER và kiểu chuỗi của các mã.
4. Giữ SEGMENT/REGION là thuộc tính, không tính tổng; DEFAULT_NAME là Text dùng làm fallback đã duyệt.
5. Dự kiến `TXT_LAB_CUSTOMER` Semantic Usage Text; bốn identifier key, LANG key/Language và CUSTOMER_NAME/Text.
6. Kiểm uniqueness và nội dung của text trước khi ghi quan hệ; không dùng DISTINCT để dọn dữ liệu trùng.
7. Ghi mapping bốn identifier của text association, chọn association tương ứng cho representative attribute.
8. Ghi default/fallback policy, consumer languages và các phép kiểm cần quan sát sau này.
9. Ghi mapping fact → dimension đủ bốn identifier; kiểm đúng từng dòng chứng từ tại cùng cut trước khi phân nhóm.

Phiếu này không tạo runtime. Khi một người có quyền thực hiện trong sandbox được phép ở giai đoạn khác, họ phải đối chiếu tên control, khả năng hỗ trợ và phiên bản thực tế. Không biến việc mô phỏng thành tuyên bố “đã tạo thành công trên SAP”.

### 5.2 Association và join phục vụ hai mục đích khác nhau

Association chuẩn bị quan hệ ngữ nghĩa để consumer có thể dùng; join kết hợp dữ liệu theo predicate của một phép đọc. Trong bài, JavaScript dựng một output phẳng chỉ để kiểm hợp đồng dữ liệu và nhãn. Nó không diễn giải CSN, không chạy text-association engine và không thay thế kiểm consumer.

Vì vậy hồ sơ cần hai cột bằng chứng:

- **Logic fixture:** mapping đủ identifier, đúng cardinality, ngôn ngữ, fallback và tiền theo phép tính lab.
- **SAP/consumer:** object version, semantic mapping có hiệu lực, ngôn ngữ thực yêu cầu, quyền và output của đúng đường tiêu thụ; hiện chưa quan sát.

Nếu một phép đọc SQL phẳng chỉ dùng `LEFT JOIN ... LANG='vi'`, nó có thể chứng minh phép tính đó, nhưng không tự chứng minh text association trên analytic model cũng đang trỏ đúng cột. Ngược lại, thấy tên đúng trên một bảng preview không chứng minh tất cả khóa và currency đã được giữ.

### 5.3 Blueprint truy vấn đọc kiểm dữ liệu

Đoạn SQL sau chỉ là **mẫu read-only theo tên cột lab**, không phải lệnh tạo view, không được chạy lên tenant trong bài. Kiểm cú pháp trên nguồn thực là việc chưa thực hiện. Không thay bảng C17 bằng một bảng đang thay đổi mà vẫn gọi kết quả là cùng snapshot.

```sql
-- Blueprint kiểm khóa dimension; không xóa hoặc tự gộp dòng lỗi.
SELECT SYS, CLIENT, COMPANY, CUSTOMER, COUNT(*) AS N
FROM DIM_LAB_CUSTOMER
GROUP BY SYS, CLIENT, COMPANY, CUSTOMER
HAVING COUNT(*) <> 1;

-- Kiểm thiếu khóa riêng; GROUP BY không thay kiểm NULL.
SELECT SYS, CLIENT, COMPANY, CUSTOMER
FROM DIM_LAB_CUSTOMER
WHERE SYS IS NULL OR CLIENT IS NULL OR COMPANY IS NULL OR CUSTOMER IS NULL;

-- Blueprint text hai ký tự của lab, dùng LOWER để bắt vi/VI trùng nhau.
-- Chưa mô phỏng đầy đủ normalization locale của SAP.
SELECT SYS, CLIENT, COMPANY, CUSTOMER, LOWER(LANG) AS LANG_CHECK, COUNT(*) AS N
FROM TXT_LAB_CUSTOMER
GROUP BY SYS, CLIENT, COMPANY, CUSTOMER, LOWER(LANG)
HAVING COUNT(*) <> 1;
```

Ngoài SQL này, cần kiểm rỗng và khoảng trắng nếu hợp đồng cấm, SOURCE_CUT, text trỏ tới master không tồn tại và payload. Một truy vấn trả 0 nhóm trùng không chứng minh thiếu bản dịch bằng 0; đó là hai câu hỏi khác nhau.

Trong schema lab, loại identifier sai không được làm sạch âm thầm. Ví dụ CLIENT dạng số 100 trong một mảng không thỏa hợp đồng chuỗi, dù hiển thị giống `"100"`. Với nguồn thật, có thể có kiểu khác hợp lệ, nhưng khi đó phải thay hợp đồng kiểu và chứng minh chuyển đổi, không chỉ làm phép so bằng ép kiểu để bài chạy qua.

## 6. Oracle ngoại tuyến: khóa, thuộc tính và nhãn phải cùng đúng

Mã dưới tự chứa. Sao chép nguyên block vào JavaScript runtime ngoại tuyến nếu muốn tự đối chiếu. Nó chỉ dùng hằng và bộ nhớ, không có `fetch`, file write, SQL execution hoặc SAP SDK. ID Dxx/Txx/Fxx là nhãn minh họa; các hàm key dùng cột nguồn, không dùng nhãn này làm danh tính.

```javascript
"use strict";
const assert = (ok, msg) => { if (!ok) throw new Error(msg); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const clone = x => JSON.parse(JSON.stringify(x));
const CUT = "SYN_DIM02_C17";
const dimFields = ["SYS","CLIENT","COMPANY","CUSTOMER"];
const factFields = ["SYS","CLIENT","COMPANY","YEAR","DOCUMENT","ITEM"];
const present = v => typeof v === "string" && v.length > 0 && v.trim() === v;
const usable = v => typeof v === "string" && v.trim().length > 0;
const tuple = (r, fields) => JSON.stringify(fields.map(k => r[k]));
const dk = r => tuple(r, dimFields);
const fk = r => tuple(r, factFields);
const lang = x => {
  assert(typeof x === "string" && /^[A-Za-z]{2}$/.test(x), "LANG_FORMAT");
  const n = x.toLowerCase();
  assert(n === "vi" || n === "en", "LANG_NOT_IN_LAB_CONTRACT");
  return n;
};
const dims = [
 ["D01","S4A","100","VN10","C001","RETAIL","NORTH","Khách hàng 001 - VN10"],
 ["D02","S4A","100","VN10","C002","WHOLESALE",null,"Khách hàng 002 - VN10"],
 ["D03","S4A","100","VN10","C003","RETAIL","SOUTH",null],
 ["D04","S4A","100","VN20","C001","PUBLIC","CENTRAL","Khách hàng 001 - VN20"],
 ["D05","S4A","200","VN10","C001","RETAIL","EAST","Khách hàng 001 - client200"],
 ["D06","S4B","100","VN10","C001","EXPORT","WEST","Khách hàng 001 - S4B"],
 ["D07","S4A","100","VN10","C004","RETAIL","NORTH","Khách hàng 004"]
].map(([id,SYS,CLIENT,COMPANY,CUSTOMER,SEGMENT,REGION,DEFAULT_NAME]) =>
 ({id,SYS,CLIENT,COMPANY,CUSTOMER,SEGMENT,REGION,DEFAULT_NAME,SOURCE_CUT:CUT}));
const texts = [
 ["T01","D01","vi","An Phú"], ["T02","D01","en","An Phu"],
 ["T03","D02","en","Minh Long"], ["T04","D03","en","Blue River"],
 ["T05","D04","vi","An Phú"], ["T06","D04","en","An Phu Public"],
 ["T07","D05","vi","An Phú 200"], ["T08","D06","vi","An Phú B"],
 ["T09","D07","vi","Dự phòng"]
].map(([id,did,LANG,CUSTOMER_NAME]) => {
 const d = dims.find(d => d.id === did);
 return {id,...Object.fromEntries(dimFields.map(k=>[k,d[k]])),LANG,CUSTOMER_NAME,SOURCE_CUT:CUT};
});
const facts = [
 ["F01","S4A","100","VN10","000001","C001","VND",1200000],
 ["F02","S4A","100","VN10","000002","C001","VND",-200000],
 ["F03","S4A","100","VN10","000003","C002","VND",500000],
 ["F04","S4A","100","VN10","000004","C003","VND",0],
 ["F05","S4A","100","VN20","000005","C001","VND",300000],
 ["F06","S4A","200","VN10","000006","C001","VND",400000],
 ["F07","S4B","100","VN10","000007","C001","USD",12345],
 ["F08","S4A","100","VN10","000008","C099","USD",-345],
 ["F09","S4A","100","VN10","000009",null,"VND",50000],
 ["F10","S4A","100","VN10","000010","C002","USD",2000]
].map(([id,SYS,CLIENT,COMPANY,DOCUMENT,CUSTOMER,currency,signedMinor]) =>
 ({id,SYS,CLIENT,COMPANY,YEAR:"2026",DOCUMENT,ITEM:"001",CUSTOMER,currency,signedMinor,SOURCE_CUT:CUT}));
function unique(rows, key, message) {
 const seen = new Set();
 for (const r of rows) {const k=key(r); assert(!seen.has(k), message); seen.add(k);}
}
function validate(ds,ts,fs) {
 for(const d of ds) {
  assert(dimFields.every(k=>present(d[k])),"DIM_KEY_INVALID");
  assert(d.SOURCE_CUT===CUT,"DIM_CUT");
  assert(["RETAIL","WHOLESALE","PUBLIC","EXPORT"].includes(d.SEGMENT),"DIM_SEGMENT");
  assert(d.REGION===null || ["NORTH","SOUTH","CENTRAL","EAST","WEST"].includes(d.REGION),"DIM_REGION");
  assert(d.DEFAULT_NAME===null || usable(d.DEFAULT_NAME),"FALLBACK_INVALID");
 }
 unique(ds,dk,"DIM_DUPLICATE_KEY");
 const dkeys = new Set(ds.map(dk));
 for(const t of ts) {
  assert(dimFields.every(k=>present(t[k])),"TEXT_KEY_INVALID");
  lang(t.LANG);
  assert(usable(t.CUSTOMER_NAME),"TEXT_CONTENT_INVALID");
  assert(t.SOURCE_CUT===CUT,"TEXT_CUT");
  assert(dkeys.has(dk(t)),"ORPHAN_TEXT");
 }
 unique(ts,t=>JSON.stringify([dk(t),lang(t.LANG)]),"TEXT_DUPLICATE_LANGUAGE");
 for(const f of fs) {
  assert(factFields.every(k=>present(f[k])),"FACT_KEY_INVALID");
  assert(f.CUSTOMER===null || present(f.CUSTOMER),"FACT_FOREIGN_KEY_INVALID");
  assert(f.SOURCE_CUT===CUT,"FACT_CUT");
  assert(f.currency==="VND" || f.currency==="USD","FACT_CURRENCY");
  assert(Number.isSafeInteger(f.signedMinor),"FACT_AMOUNT");
 }
 unique(fs,fk,"FACT_DUPLICATE_KEY");
}
function build(ds,ts,fs,requested) {
 validate(ds,ts,fs); const l=lang(requested);
 const dm=new Map(ds.map(d=>[dk(d),d]));
 const tm=new Map(ts.filter(t=>lang(t.LANG)===l).map(t=>[dk(t),t]));
 return fs.map(f=>{
  const d=present(f.CUSTOMER)?dm.get(dk(f)):undefined;
  const t=d?tm.get(dk(d)):undefined;
  const label=t?t.CUSTOMER_NAME:d&&usable(d.DEFAULT_NAME)?d.DEFAULT_NAME:null;
  return {...f,dimensionId:d?d.id:null,SEGMENT:d?d.SEGMENT:null,REGION:d?d.REGION:null,
   label,labelStatus:!d?"NO_DIMENSION":t?"TRANSLATED":label!==null?"FALLBACK_LOCAL":"NO_TEXT",
   requestedLanguage:l,actualLanguage:t?l:null};
 });
}
function totals(rows) {
 const out={VND:0,USD:0};
 for(const r of rows) {assert(r.currency in out,"TOTAL_CURRENCY");out[r.currency]+=r.signedMinor;assert(Number.isSafeInteger(out[r.currency]),"TOTAL_OVERFLOW");}
 return out;
}
function counts(rows) {
 const out={TRANSLATED:0,FALLBACK_LOCAL:0,NO_TEXT:0,NO_DIMENSION:0};
 for(const r of rows) out[r.labelStatus]++;
 return out;
}
const expectedVi = [
 ["F01","D01","RETAIL","NORTH","An Phú","TRANSLATED"],
 ["F02","D01","RETAIL","NORTH","An Phú","TRANSLATED"],
 ["F03","D02","WHOLESALE",null,"Khách hàng 002 - VN10","FALLBACK_LOCAL"],
 ["F04","D03","RETAIL","SOUTH",null,"NO_TEXT"],
 ["F05","D04","PUBLIC","CENTRAL","An Phú","TRANSLATED"],
 ["F06","D05","RETAIL","EAST","An Phú 200","TRANSLATED"],
 ["F07","D06","EXPORT","WEST","An Phú B","TRANSLATED"],
 ["F08",null,null,null,null,"NO_DIMENSION"],
 ["F09",null,null,null,null,"NO_DIMENSION"],
 ["F10","D02","WHOLESALE",null,"Khách hàng 002 - VN10","FALLBACK_LOCAL"]
];
const expectedEnLabels = ["An Phu","An Phu","Minh Long","Blue River","An Phu Public",
 "Khách hàng 001 - client200","Khách hàng 001 - S4B",null,null,"Minh Long"];
function verify(rows) {
 unique(rows,fk,"OUTPUT_DUPLICATE_KEY"); assert(rows.length===facts.length,"OUTPUT_COUNT");
 const byKey=new Map(rows.map(r=>[fk(r),r]));
 const byId=new Map(expectedVi.map(r=>[r[0],r]));
 for(const f of facts) {
  const r=byKey.get(fk(f)); assert(r,"OUTPUT_MISSING_FACT");
  for(const k of [...factFields,"CUSTOMER","currency","signedMinor","SOURCE_CUT"])
   assert(r[k]===f[k],"OUTPUT_FACT_PAYLOAD_"+k);
  const e=byId.get(f.id);
  assert(same([f.id,r.dimensionId,r.SEGMENT,r.REGION,r.label,r.labelStatus],e),"OUTPUT_ENRICHMENT");
 }
 assert(same(totals(rows),{VND:2250000,USD:14000}),"OUTPUT_TOTALS");
}
function expectFail(fn,msg) {
 let error=null;try{fn();}catch(e){error=e.message;}
 assert(error!==null,"EXPECTED_FAILURE_NOT_THROWN_"+msg);
 if(msg)assert(error.includes(msg),"WRONG_FAILURE_"+error+"_EXPECTED_"+msg);
}
const vi=build(dims,texts,facts,"vi"); verify(vi);
assert(same(counts(vi),{TRANSLATED:5,FALLBACK_LOCAL:2,NO_TEXT:1,NO_DIMENSION:2}),"VI_COUNTS");
const en=build(dims,texts,facts,"en");
assert(same(en.map(r=>r.label),expectedEnLabels),"EN_LABELS");
assert(same(counts(en),{TRANSLATED:6,FALLBACK_LOCAL:2,NO_TEXT:0,NO_DIMENSION:2}),"EN_COUNTS");
assert(same(totals(en),totals(vi)),"LANGUAGE_CANNOT_CHANGE_MONEY");
assert(vi.filter(r=>r.dimensionId!==null && r.REGION===null).length===2,"KNOWN_MEMBER_NULL_REGION");
assert(vi.filter(r=>r.dimensionId===null).length===2,"NO_MEMBER_SEPARATE");
assert(dims.length===7 && texts.length===9,"MANIFEST_COUNTS");
const coverage=l=>texts.filter(t=>lang(t.LANG)===l).length;
assert(coverage("vi")===5 && coverage("en")===4,"MASTER_TRANSLATION_COVERAGE");
// N1: dù giống payload, duplicate master vẫn làm hỏng uniqueness.
expectFail(()=>build([...dims,clone(dims[0])],texts,facts,"vi"),"DIM_DUPLICATE_KEY");
// N2: vi và VI là cùng ngôn ngữ trong hợp đồng hai ký tự của lab.
expectFail(()=>build(dims,[...texts,{...texts[0],id:"T10",LANG:"VI"}],facts,"vi"),"TEXT_DUPLICATE_LANGUAGE");
expectFail(()=>build(dims,[...texts,{...texts[0],id:"T10",LANG:"E"}],facts,"vi"),"LANG_FORMAT");
expectFail(()=>build(dims,[{...texts[0],CUSTOMER_NAME:null},...texts.slice(1)],facts,"vi"),"TEXT_CONTENT_INVALID");
// N3: text không được dùng để tự tạo master C099.
expectFail(()=>build(dims,[...texts,{...texts[0],id:"T10",CUSTOMER:"C099"}],facts,"vi"),"ORPHAN_TEXT");
// N4: null key không match null key; master lỗi bị chặn trước build.
expectFail(()=>build([...dims,{...dims[0],id:"D08",CUSTOMER:null}],texts,facts,"vi"),"DIM_KEY_INVALID");
// N5: việc đổi tên không làm đổi danh tính hoặc tổng tiền.
const renamed=texts.map(t=>t.id==="T01"?{...t,CUSTOMER_NAME:"An Phú mới"}:t);
const rv=build(dims,renamed,facts,"vi");
assert(same(rv.map(fk),vi.map(fk)) && same(totals(rv),totals(vi)),"RENAME_IDENTITY");
assert(rv[0].label==="An Phú mới" && rv[4].label==="An Phú","RENAME_SCOPE");
expectFail(()=>verify(rv),"OUTPUT_ENRICHMENT");
// N6: bỏ dòng 0 không đổi tổng nhưng sai coverage khóa fact.
const noZero=vi.filter(r=>r.id!=="F04");
assert(same(totals(noZero),totals(vi)),"ZERO_LOSS_TOTALS_SAME");
expectFail(()=>verify(noZero),"OUTPUT_COUNT");
// N7: ghép mọi language nhân dòng dù USD vẫn khớp.
const allLanguages=facts.flatMap(f=>{
 const d=present(f.CUSTOMER)?dims.find(d=>dk(d)===dk(f)):undefined;
 const matches=d?texts.filter(t=>dk(t)===dk(d)):[];
 return matches.length?matches.map(t=>({...f,language:t.LANG})): [{...f,language:null}];
});
assert(allLanguages.length===13,"ALL_LANGUAGE_ROWS");
assert(same(totals(allLanguages),{VND:3550000,USD:14000}),"ALL_LANGUAGE_TOTALS");
expectFail(()=>unique(allLanguages,fk,"OUTPUT_DUPLICATE_KEY"),"OUTPUT_DUPLICATE_KEY");
// N8: chỉ giữ fact có vi không còn là sản phẩm bảo toàn chứng từ.
const viInner=vi.filter(r=>r.labelStatus==="TRANSLATED");
assert(viInner.length===5 && same(totals(viInner),{VND:1700000,USD:12345}),"VI_INNER");
// N9: gộp theo nhãn An Phú che hai thành viên khác công ty.
const sameLabel=vi.filter(r=>r.label==="An Phú");
assert(new Set(sameLabel.map(r=>r.dimensionId)).size===2,"LABEL_NOT_IDENTITY");
assert(same(totals(sameLabel),{VND:1300000,USD:0}),"SAME_LABEL_TOTAL");
// N10: nhãn sai và thuộc tính sai vẫn có thể giữ nguyên count/tổng.
const wrong=clone(vi);wrong[0].REGION="CENTRAL";
assert(wrong.length===10 && same(totals(wrong),totals(vi)),"WRONG_ATTRIBUTE_SAME_TOTALS");
expectFail(()=>verify(wrong),"OUTPUT_ENRICHMENT");
const missingEnFallback=vi.find(r=>r.id==="F04");
assert(missingEnFallback.label===null && texts.some(t=>t.CUSTOMER==="C003"&&t.LANG==="en"),"NO_IMPLICIT_EN_FALLBACK");
// N11: mốc khác và khóa ép kiểu không được lặng lẽ nhận.
expectFail(()=>build(dims.map(d=>d.id==="D01"?{...d,SOURCE_CUT:"OLD"}:d),texts,facts,"vi"),"DIM_CUT");
expectFail(()=>build(dims.map(d=>d.id==="D01"?{...d,CLIENT:100}:d),texts,facts,"vi"),"DIM_KEY_INVALID");
// N12: hai chứng từ có cùng payload phân tích vẫn là hai khóa fact.
const extra={...facts[2],id:"F11",DOCUMENT:"000011"};
const more=build(dims,texts,[...facts,extra],"vi");
assert(more.length===11 && new Set(more.map(fk)).size===11,"DISTINCT_MUST_KEEP_DOCUMENTS");
assert(same(totals(more),{VND:2750000,USD:14000}),"ADDITIONAL_VALID_FACT");
console.log("VI",vi.length,totals(vi),counts(vi));
console.log("EN",en.length,totals(en),counts(en));
console.log("ALL_LANGUAGES",allLanguages.length,totals(allLanguages));
console.log("VI_INNER",viInner.length,totals(viInner));
console.log("ALL_SYNTHETIC_DIMENSION_ASSERTIONS_PASSED");
```

### 6.1 Đọc đúng kết quả của oracle

Đầu ra cần quan sát:

```text
VI 10 { VND: 2250000, USD: 14000 } { TRANSLATED: 5, FALLBACK_LOCAL: 2, NO_TEXT: 1, NO_DIMENSION: 2 }
EN 10 { VND: 2250000, USD: 14000 } { TRANSLATED: 6, FALLBACK_LOCAL: 2, NO_TEXT: 0, NO_DIMENSION: 2 }
ALL_LANGUAGES 13 { VND: 3550000, USD: 14000 }
VI_INNER 5 { VND: 1700000, USD: 12345 }
ALL_SYNTHETIC_DIMENSION_ASSERTIONS_PASSED
```

Số TRANSLATED của en là sáu **dòng fact**: F01/F02/F03/F04/F05/F10. Không nhầm với bốn **thành viên master** có text en. Tỷ lệ text theo master và tỷ lệ fact đã được gắn text đo hai câu hỏi khác nhau. D07 có vi nhưng chưa được fact dùng; D01 có hai fact nên một bản dịch đóng góp hai dòng output.

Kiểm N5 cố ý cho output đổi tên không khớp expected cũ; đó là phát hiện hợp lệ. Nếu đổi tên được duyệt theo manifest mới, phải tạo expected mới có liên kết, không sửa chuẩn C17 chỉ để ca âm xanh. Tương tự, sửa REGION ở N10 không làm đổi tiền nhưng phải bị phát hiện ở payload dimension.

N12 chỉ ra không được DISTINCT theo CUSTOMER/SEGMENT/REGION/currency/amount rồi coi là chống trùng chứng từ. F11 có cùng thông tin phân tích với F03 nhưng DOCUMENT khác; phải giữ cả hai và VND tăng 500000.

### 6.2 Những điều mã chưa chứng minh

- Không kiểm SAP nhận schema/semantic metadata này trên release cụ thể.
- Không kiểm CSN, quyền, analytic model, data access language hoặc text association runtime.
- Không kiểm database collation, khoảng trắng đặc biệt, Unicode normalization hay toàn bộ ngữ nghĩa so sánh SQL.
- Không kiểm locale fallback ngoài hợp đồng hai mã vi/en và fallback local.
- Không xử lý time dependency, thay đổi snapshot đồng thời hoặc lịch sử master.
- Không đo hiệu năng và không cấp phép chạy kiểm toàn bộ trên nguồn thật.
- Không chứng minh việc thiếu REGION hoặc thiếu master đã được doanh nghiệp chấp nhận.

`PASS` từ oracle nghĩa là các hằng và quy tắc mô phỏng thỏa các assertion đã viết. Nó không biến một runtime chưa quan sát thành một runtime đã nghiệm thu.

## 7. Sản phẩm mẫu: hồ sơ kiểm chứng DIM02-C17

### 7.1 Ma trận kiểm tách từng loại đúng/sai

| Cổng | Kết quả C17 | Có thể kết luận | Không được kết luận |
|---|---|---|---|
| Dimension key | 7 dòng/7 khóa, không null | Hợp đồng key của fixture đạt | Mọi dữ liệu tương lai đều duy nhất |
| Text key | 9 dòng, không trùng identifier/language | Tập text fixture không fan-out theo language đã chọn | Mọi member đủ mọi bản dịch |
| Translation coverage | vi=5/7, en=4/7 | Còn lỗ hổng bản dịch theo master | Dữ liệu fact thiếu đúng 2/7 hoặc 3/7 |
| Fact preservation | 10 dòng/10 khóa, tiền giữ nguyên | Phép bổ sung bảo toàn chứng từ trong fixture | Phân nhóm khách hàng đã đầy đủ |
| Dimension coverage của fact | 8/10 match | F08/F09 cần xử lý riêng | Có thể xóa hai dòng khỏi báo cáo tài chính |
| REGION của member đã match | F03/F10 null | Cần chủ master xác nhận vùng nếu bắt buộc | Hai fact này không có khách hàng |
| Label vi | 5 dịch/2 fallback/1 thiếu/2 không member | Chính sách nhãn lab được áp đúng | Có thể tự dùng en khi thiếu vi |
| Consumer runtime | Chưa thực hiện | Cần bằng chứng đúng object/version/language/quyền | Đã triển khai hoặc SAC đã hiển thị đúng |

Các kiểm tra view của SAP có quy tắc về uniqueness, null key, target uniqueness và text/language; một số quy tắc không khả dụng theo nguồn, DAC hoặc tham số. Khi chưa chạy được một rule, ghi NOT TESTED, không biến thành zero error; không gỡ bảo vệ dữ liệu để ép validation chạy. [SAP: Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md).

Cổng lab chặt hơn hoặc khác severity mặc định của công cụ ở vài điểm: text orphan và nội dung rỗng được chặn trong oracle; thiếu bản dịch được báo riêng; chưa đủ master cho fact thì giữ HOLD của phân nhóm. Đây là quyết định hợp đồng sản phẩm, không phải tuyên bố mọi rule SAP đều có cùng mức độ Error.

### 7.2 Từ đầu vào đến biên bản bàn giao

Người phụ trách báo cáo cần danh mục dùng để phân tích chứng từ theo khách hàng và vùng, với label vi. Bộ đầu vào là bảy master, chín text và mười fact đã chốt cùng manifest. Người thực hiện chuẩn bị phiếu cấu trúc ở mục 2–3, bảng expected ở mục 4, kết quả mô phỏng ở mục 6 và biên bản dưới đây.

Các quyết định thiết kế có lý do cụ thể:

| Quyết định | Vì sao chọn | Rủi ro được kiểm |
|---|---|---|
| Khóa dimension bốn trường, CUSTOMER đại diện | C001 xuất hiện ở bốn namespace | Gắn nhầm master nhưng count và tiền không đổi |
| Text entity tách language khỏi member | Một member có thể có hai tên theo ngôn ngữ | Nhân dòng fact khi join mọi text |
| DEFAULT_NAME giữ ở dimension | Cần fallback local được duyệt cho D02 | Đoán rằng en luôn là dự phòng |
| Giữ fact không match và cờ riêng | Chứng từ không mất chỉ vì master chưa có | Loại khoản âm làm tổng tăng giả |
| Tách kiểm key, payload và totals | Tổng không phát hiện mất dòng 0 hoặc sai REGION | Count hoặc tiền đúng nhưng phân tích sai |

Biên bản tổng hợp có thể viết:

```text
Artifact: DIM02-C17 / SYNTHETIC / IN_MEMORY
Manifest: SYN_DIM02_C17
Cut: 2026-12-01T02:00:00Z
Dimension grain: SYS+CLIENT+COMPANY+CUSTOMER
Representative identifier: CUSTOMER
Text grain: dimension identifiers + LANG
Dimension: 7 rows / 7 keys; text: 9 rows / 9 identifier-language keys
Text coverage by master: vi=5/7; en=4/7
Fact preservation: 10 rows / 10 keys; missing=0; duplicateCopies=0
Money: VND=2250000; USD=14000 minor, not added across currencies
Fact dimension coverage: matched=8; no member=2 (F08,F09)
vi labels: translated=5; localFallback=2; noText=1; noDimension=2
Known-member REGION null: F03,F10
Decision logic-fixture: PASS within this contract
Decision complete-customer/region-analysis: HOLD
SAP and consumer runtime: NOT EXECUTED
Next evidence: owner resolves F08/F09, REGION, vi gaps or approves explicit scope;
               validate exact semantic version and consumer language under authorized access.
```

**Ngoại lệ:** Nếu một bản text vi thứ hai cho D01 xuất hiện, dừng cổng cấu trúc trước khi xuất output, giữ cả hai dòng và xác định nguồn xung đột. Không chọn tên mới hơn bằng thứ tự file. Nếu chủ master xác nhận D03 cố ý không có vi và không dùng fallback, có thể chấp nhận NO_TEXT cho một sản phẩm cụ thể, nhưng phải ghi policy mới và giữ khóa D03; không sửa thành D02 chỉ để hết nhãn trống.

Nếu một bộ phận chỉ cần tổng chứng từ theo currency, có thể dùng kết quả bảo toàn đúng phạm vi mà không tuyên bố phân nhóm đã đầy đủ, miễn sản phẩm và quyền cho phép. Nếu họ cần mọi dòng có REGION, chính fixture này chưa đáp ứng. Cùng một bảng số có thể PASS một yêu cầu và HOLD yêu cầu khác; biên bản phải ghi yêu cầu nào.

Chuỗi đầu-cuối của hồ sơ là: chốt C17 → kiểm bảy master/chín text → map đủ identifier → dựng mười dòng output vi → so expected độc lập → tách PASS logic với HOLD phân nhóm → ghi rõ SAP/consumer chưa quan sát. Bộ sản phẩm đã hoàn chỉnh ở mức thiết kế gồm hợp đồng cột/mapping, oracle tự chứa, bảng expected, kết quả và biên bản; không cần giả lập một run ID thật để làm hồ sơ có vẻ hoàn tất.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận bắt buộc |
|---|---|---|
| C17 có bảy master và chín text | Kiểm đủ identifier, cut, nội dung và uniqueness | 7 khóa dimension và 9 khóa identifier-language; không dùng CUSTOMER đơn lẻ để gộp C001 |
| Mười fact và chính sách vi/fallback local | Map đủ namespace rồi so từng khóa/payload với expected vi | 10 dòng/10 khóa, không mất hoặc nhân fact; VND2250000/USD14000 minor; PASS bảo toàn trong fixture |
| Text của D02 chỉ có en, DEFAULT_NAME có giá trị | Dựng output vi cho F03/F10 | FALLBACK_LOCAL; không coi đây là bản dịch vi hoặc lỗi thiếu dimension |
| D03 có en nhưng không có vi hoặc local fallback | Dựng nhãn F04 theo đúng policy | NO_TEXT, giữ khóa và dòng 0; không tự dùng Blue River để làm đầy nhãn |
| Người dùng yêu cầu mọi fact có khách hàng, vùng và tên vi | Đánh giá coverage bên cạnh số tiền | HOLD yêu cầu đầy đủ: F08/F09 thiếu member, F03/F10 thiếu vùng, F04 thiếu text; owner xác nhận cách xử lý |
| Có T10 trùng identifier D01 và LANG=VI, hoặc thiếu quyền quan sát runtime | Kiểm cấu trúc và phạm vi bằng chứng trước kết luận | Text mới HOLD vì trùng language theo lab; runtime chưa kiểm vẫn NOT EXECUTED/UNKNOWN, không chọn tùy ý hoặc gỡ bảo vệ |

Các dòng là tiêu chí cho từng tình huống độc lập hoặc cùng C17 đã nêu, không phải phép cộng thêm ngoại lệ vào fixture chính. Nếu consumer không hỗ trợ ngôn ngữ hoặc fallback như hợp đồng, giữ HOLD của đường tiêu thụ đó dù mô phỏng vi vẫn đạt; người có thẩm quyền phải xác minh hoặc duyệt một hợp đồng mới.

### 7.3 Khi cần lịch sử hiệu lực

Không thêm ngày chạy vào key để chữa hai master hiện tại cùng CUSTOMER. Trước hết hỏi hai dòng là bản sao lỗi hay hai phiên bản có hiệu lực khác nhau. Nếu cần time-dependent dimension/text, thiết kế lại grain và các khoảng ngày, kiểm ngày biên và overlap; đồng thời chốt reference date của consumer. SAP có semantic types Business Date - From/To và hỗ trợ reference date cho ngữ cảnh này; khoảng chồng có thể gây lặp, và mặc định các biên có tính bao gồm theo tài liệu. [SAP: Enable Time-Dependency for a Dimension or Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md).

Fixture C17 không có những cột đó. Vì thế không được suy ra rằng tên khách hàng hiển thị theo posting date, hay một association không thời gian tự khôi phục tên lịch sử. Đổi tên hiện tại là một chuyện; trình bày tên đúng hiệu lực vào ngày chứng từ là yêu cầu khác.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả cụ thể trong lab | Cách xử lý có căn cứ |
|---|---|---|
| Lấy tên khách hàng làm key | An Phú của D01/D04 bị gộp | Dùng đầy đủ identifier; label chỉ để đọc |
| Chỉ giữ CUSTOMER | C001 không còn duy nhất giữa namespace | Kiểm domain và map cả SYS/CLIENT/COMPANY |
| Đánh dấu Key rồi bỏ kiểm dữ liệu | Duplicate có thể còn trong nguồn view | So uniqueness và null trên cùng ảnh, không chỉ metadata |
| Thêm LANG vào dimension để hết trùng | Một member bị nhân thành nhiều member | Tách text entity đúng grain |
| Join mọi language trước khi tổng | 13 dòng, VND3550000 | Chọn đúng language ở phép kiểm; kiểm uniqueness text |
| Inner join chỉ text vi để báo cáo đẹp | Mất F03/F04/F08/F09/F10, không xét fallback local | Giữ chứng từ, báo chất lượng nhãn và master riêng |
| Tự dùng en khi thiếu vi | D03 bị hiển thị trái policy | Chốt fallback local hoặc policy đa ngôn ngữ rõ ràng |
| Gọi mọi null REGION là thiếu dimension | F03/F10 bị phân loại sai | Giữ matched key/cờ match để phân biệt |
| Coalesce key lỗi thành mã 0000 | Tạo member không có ở nguồn và có thể gộp ngoại lệ | Giữ raw/key và owner; chỉ tạo unknown member theo thiết kế được duyệt |
| DISTINCT sau join | Có thể che multiplicity và xóa giao dịch hợp lệ như F11 | Sửa quan hệ/key; kiểm từng khóa fact |
| Dùng tổng tiền làm chứng cứ duy nhất | Mất F04=0 hoặc sai REGION không bị bắt | So tập khóa và payload trước tổng |
| Xem PASS oracle là PASS tenant | Không có bằng chứng semantic/client/quyền | Ghi NOT EXECUTED, nêu các cổng runtime còn thiếu |

Không giải quyết thiếu dữ liệu bằng tăng quyền tùy tiện. Nếu text có nhưng người kiểm không có quyền nhìn, không kết luận text không tồn tại toàn hệ thống. Ghi “không quan sát được trong phạm vi quyền hiện tại”, liên hệ đúng chủ dữ liệu theo quy trình, và chỉ dùng bằng chứng có audience được phép. Tên khách hàng thật cũng có thể là dữ liệu cần bảo vệ; việc không có tiền trong text entity không làm nó tự nhiên công khai.

## Bài thực hành

Các bài độc lập. Dùng fixture C17 nguyên trạng làm điểm xuất phát cho từng bài, không cộng dồn lỗi từ bài trước. Chỉ tính trên giấy hoặc thực hiện trên mảng trong bộ nhớ.

### Bài 1. Hoàn thiện phiếu semantic

**Đầu vào:** Bảng bảy dimension và chín text. Một thiết kế đề xuất key dimension=CUSTOMER, key text=CUSTOMER+LANG và gán REGION làm measure.

**Đầu ra cần nộp:** Hai danh sách cột đã sửa, key/semantic type/representative identifier, bốn mapping text association và một lý do không được dùng CUSTOMER_NAME làm key. Nêu D01/D04/D05/D06 chứng minh vấn đề gì, và vì sao thêm LANG vào dimension không phải cách sửa.

### Bài 2. Chọn nhãn và mẫu số

**Đầu vào:** Ngôn ngữ yêu cầu vi, fallback chỉ DEFAULT_NAME local. Xét D02, D03 và D07; đồng thời xem mười fact.

**Đầu ra cần nộp:** Nhãn/status cho F03/F04/F10; tỷ lệ coverage vi theo master; số fact translated/fallback/noText/noDimension. Giải thích vì sao D07 có text nhưng không làm tăng số fact translated.

### Bài 3. Điều tra bản sao đủ tổng USD

**Đầu vào:** Một phép đọc ghép fact với mọi dòng text của dimension, không chọn LANG, giữ left cho fact không có master. Người thực hiện báo “USD đúng 14000, có thể bàn giao”.

**Đầu ra cần nộp:** Số dòng, tổng VND/USD, ba fact bị nhân thêm, cổng phát hiện lỗi và một câu phản hồi không dựa riêng vào tiền. Không dùng DISTINCT để sửa output.

### Bài 4. Hai lỗi tổng không thấy

**Đầu vào:** Hai ca độc lập từ output vi đúng. Ca Z chỉ bỏ F04. Ca R chỉ đổi REGION của F01 từ NORTH thành CENTRAL.

**Đầu ra cần nộp:** Count và tổng mỗi ca; kiểm nào thất bại, phạm vi kết luận HOLD và thông tin owner cần xác nhận. Nêu vì sao việc cả hai currency còn khớp không làm output đúng.

### Bài 5. Đổi ngôn ngữ không đổi danh tính

**Đầu vào:** C17, chuyển ngôn ngữ yêu cầu từ vi sang en, giữ fallback policy. Sau đó xét một ca độc lập chỉ đổi text T01 thành “An Phú mới” theo đề nghị chưa được phê duyệt.

**Đầu ra cần nộp:** Nhãn en cho F03/F04/F06/F07; counts nhãn theo fact; totals; các khóa được phép thay đổi khi đổi ngôn ngữ. Với ca đổi T01, ghi dữ kiện nào thay đổi, dữ kiện nào không và vì sao không sửa expected C17 cho khớp ngay.

### Bài 6. Lập biên bản không vượt bằng chứng

**Đầu vào:** Oracle C17 PASS. Người dùng báo cáo yêu cầu mọi chứng từ phải có khách hàng, REGION và tên vi. Chưa có quyền quan sát tenant hoặc consumer thực. Một file text mới có dòng T10 cùng bốn identifier D01 nhưng LANG=VI.

**Đầu ra cần nộp:** Quyết định cho tập C17, quyết định cho bộ text mới, ba loại bằng chứng còn thiếu và biện pháp giữ lịch sử. Không yêu cầu gỡ DAC, deploy, xóa dòng hoặc chọn một trong T01/T10 theo cảm tính.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** Dimension key=SYS/CLIENT/COMPANY/CUSTOMER, representative CUSTOMER. SEGMENT/REGION là attribute. DEFAULT_NAME là Text. Text key=bốn identifier+LANG; identifier type None, LANG type Language, CUSTOMER_NAME type Text; map đủ bốn identifier. D01/D04 khác company, D05 khác client, D06 khác system. C001 tự nó không đủ định danh. Tên có thể trùng và đổi theo ngôn ngữ; LANG ở text, không đổi grain dimension.

**Bài 2.** F03/F10 dùng Khách hàng 002 - VN10, FALLBACK_LOCAL; F04 label null, NO_TEXT dù có Blue River/en. Coverage vi master=5/7. Counts fact vi=5/2/1/2 theo thứ tự translated/fallback/noText/noDimension. D07 không có fact nên không đóng góp dòng output; không lấy master coverage làm tỷ lệ fact đã được gắn tên.

**Bài 3.** 13 dòng; VND3550000, USD14000. F01/F02/F05 được thêm một bản do D01/D04 có vi và en; phần VND tăng 1200000−200000+300000=1300000. Uniqueness/multiplicity theo khóa fact thất bại, count cũng sai. “Giữ HOLD: USD đúng nhưng phép ghép đã nhân ba dòng chứng từ; cần sửa quan hệ ngôn ngữ và đối chiếu lại khóa/payload cùng cả hai currency.”

**Bài 4.** Z có 9 dòng, VND2250000/USD14000 không đổi; thiếu khóa F04. R có 10 dòng, totals không đổi nhưng payload dimension của F01 sai; NORTH bị giảm 1200000 và CENTRAL bị tăng 1200000 nếu phân nhóm. Z HOLD bảo toàn fact; R HOLD enrichment/phân nhóm. Cần owner xác nhận baseline/reference đúng, không tự sửa nguồn theo output sai.

**Bài 5.** F03=Minh Long; F04=Blue River; F06=Khách hàng 001 - client200; F07=Khách hàng 001 - S4B. En counts=6 translated, 2 fallback, 0 noText, 2 noDimension. Totals giữ VND2250000/USD14000, khóa fact và dimension không đổi. Đổi T01 chỉ đổi label vi của F01/F02, không đổi tiền hay D01 key, không đổi D04. Khi chưa duyệt, expected C17 vẫn giữ An Phú; phải xác minh version/cut và ghi manifest mới nếu thay đổi được chấp nhận.

**Bài 6.** C17 đạt logic bảo toàn nhưng HOLD yêu cầu đầy đủ vì F08/F09 thiếu dimension; F03/F10 REGION null; F04 thiếu vi/local fallback; thêm các việc hoàn thiện text theo scope nếu yêu cầu. Bộ text mới HOLD cấu trúc vì vi/VI cùng language theo hợp đồng, không chọn một dòng để làm sạch. Bằng chứng cần có gồm xác nhận master/text và ngoại lệ theo manifest, semantic mapping/version có hiệu lực, consumer output đúng language/quyền cùng kết quả đối chiếu. Giữ báo cáo C17 và phát hiện T10 riêng, không ghi đè kết luận cũ thành PASS.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở phần gợi ý; các câu hỏi tập trung vào cách diễn giải hợp đồng và bằng chứng, không yêu cầu lặp lại toàn bộ sáu bài thực hành.

1. Representative key CUSTOMER có cho phép bỏ SYS/CLIENT/COMPANY khỏi text association không? Vì sao?
2. Một cột có Semantic Type Text có tự dịch tên hoặc tự chọn en khi thiếu vi không?
3. Vì sao 5/7 master có text vi khác với 5/10 fact mang nhãn TRANSLATED trong C17?
4. D02 REGION=null và F09 CUSTOMER=null cần hai phát hiện nào khác nhau? Tiền của chúng có tự được bỏ khỏi kiểm soát không?
5. Uniqueness text đạt có đủ chứng minh translation coverage và fact preservation đều đạt không?
6. Đổi ngôn ngữ làm tổng USD thay đổi nhưng không có giao dịch mới. Cần giữ kết luận nào và kiểm lớp nào trước?
7. Rule validation không khả dụng vì nguồn hoặc quyền, còn JavaScript PASS. Có thể ghi SAP text association đã được nghiệm thu không?

<details>
<summary>Gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Không. CUSTOMER đại diện cho thành viên khi trình bày nhưng bộ khóa của lab vẫn có bốn trường. Bỏ namespace có thể gắn text của công ty, client hoặc hệ thống khác mà không làm tổng tiền thay đổi.

**Câu 2.** Không. Text mô tả vai trò nội dung; ngôn ngữ và fallback phải có quan hệ, policy và bằng chứng consumer phù hợp. Trong lab, thiếu vi chỉ xét DEFAULT_NAME local, không áp chuỗi vi→en ngầm.

**Câu 3.** Hai mẫu số khác grain. 5/7 đếm member master, kể cả D07 chưa có fact; 5/10 đếm dòng chứng từ được dùng text vi, trong đó D01 đóng góp F01/F02. Không suy tỷ lệ của grain này từ grain kia.

**Câu 4.** D02 là member đã match nhưng thiếu thuộc tính vùng; F09 thiếu foreign key để tìm member. Phải giữ hai nhãn và owner tương ứng. Cả hai vẫn là chứng từ trong phạm vi kiểm tiền, không được bỏ để che chất lượng enrichment.

**Câu 5.** Không. Uniqueness chỉ giới hạn số đối tác cho cùng identifier-language. Nó không tạo bản dịch chưa có, không chứng minh mọi fact tìm được master và không bảo đảm phép join giữ đủ khóa; mỗi cổng cần phép kiểm riêng.

**Câu 6.** HOLD sự tương đương/bảo toàn tiền của output. Kiểm có join mọi language, lọc mất fact, dùng fallback sai scope hoặc so khác snapshot/audience không; đối chiếu khóa và multiplicity trước khi chỉ nhìn nhãn. Không sửa số tiền hoặc expected để làm hai phía khớp.

**Câu 7.** Không. Ghi NOT TESTED/UNKNOWN cho rule hoặc đường tiêu thụ chưa quan sát, giữ PASS chỉ cho fixture đã kiểm. Cần đúng version/mapping/language/quyền và readback thực tế được phép; không gỡ DAC hay tự tăng quyền để thay thế bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng nêu rõ một member theo SYS/CLIENT/COMPANY/CUSTOMER tại C17; không suy company key của lab thành chuẩn mọi SAP source.
- [ ] Bốn identifier giữ dạng chuỗi và namespace; không null/rỗng/trùng; CUSTOMER chỉ là representative, không phải bộ khóa rút gọn.
- [ ] Dimension có bảy member; SEGMENT/REGION là thuộc tính, DEFAULT_NAME là Text theo policy, không dùng label làm danh tính.
- [ ] Text có chín khóa identifier-language, LANG đúng định dạng; vi/VI trùng trong lab bị chặn, nội dung null/rỗng và orphan được báo riêng.
- [ ] Text association map đủ identifier, không lấy LANG từ dimension; chọn Text / Association và fallback không dùng một cột sai nhiều vai trò.
- [ ] Policy vi chỉ chọn text vi hoặc fallback local được duyệt; D03 vẫn NO_TEXT, không tự chuyển sang en.
- [ ] Output vi giữ mười khóa fact và payload gốc, bao gồm F04=0, F08 âm, F09 thiếu foreign key; không dùng DISTINCT để che multiplicity.
- [ ] Tổng VND2250000/USD14000 minor được so riêng; ca mọi language 13 dòng và ca inner vi 5 dòng bị nhận diện sai hợp đồng bảo toàn.
- [ ] Coverage theo master vi5/7/en4/7 được tách khỏi counts fact vi5/2/1/2 và en6/2/0/2.
- [ ] Phân biệt NO_DIMENSION của F08/F09, REGION null của F03/F10 và NO_TEXT của F04; từng ngoại lệ có owner và điều kiện chấp nhận.
- [ ] Manifest, expected và biên bản giữ lịch sử; đổi tên/ảnh/ngôn ngữ không tự cho phép sửa baseline hoặc xóa phát hiện cũ.
- [ ] PASS fixture tách khỏi HOLD phân nhóm và SAP/consumer chưa kiểm; chỉ dùng bằng chứng đúng quyền, không có dữ liệu thật hoặc tuyên bố đã deploy/chạy SAP.

## 8. Ghi nhớ khi bàn giao dimension

Một dimension không được nghiệm thu chỉ vì có đủ tên để trình diễn. Danh tính phải ổn định, thuộc tính phải đúng theo ảnh dữ liệu, và văn bản phải được chọn theo một chính sách có thể giải thích. Khi không có text, giữ được mã và dấu vết lỗi thường hữu ích hơn một tên do hệ thống hoặc người mô hình đoán ra.

Trước khi đề nghị dùng vào sản phẩm, cần trả lời được:

- Một dòng dimension đại diện cho điều gì, tại ảnh hoặc hiệu lực nào?
- Bộ khóa có đủ namespace và có dữ liệu chứng minh duy nhất không?
- Representative key đã được hiểu đúng là cột đại diện, không là khóa rút gọn không kiểm?
- Thuộc tính null là hợp lệ, chưa biết hay lỗi chặn của chính sản phẩm này?
- Text key có đủ identifier và language; language/collation/locale được kiểm ở đâu?
- Khi thiếu bản dịch, fallback nào được phép và đã giữ nhãn nguồn của tên chưa?
- Fact không có master hoặc text có còn được giải trình theo từng khóa và currency không?
- Bằng chứng nào mới là mô phỏng, bằng chứng nào thực sự từ version SAP/consumer đã được cấp quyền?

Bài hoàn tất ở mức thiết kế khi người học có thể lập phiếu cấu trúc, tái tính các số C17, phát hiện ca âm và viết kết luận có giới hạn. Còn việc tạo/deploy, kiểm SQL HANA và nghiệm thu text association trên SAP thật chưa được thực hiện trong tài liệu này.

## Tài liệu tham khảo

Các nguồn SAP chính thức được mở và đối chiếu ngày **17/12/2026**. Khi áp dụng thật, chọn đúng release, loại space, object và client. Tình huống C17, tên, kiểu lab, tỷ lệ, ngưỡng HOLD/PASS, schema và oracle do bài học thiết kế, không phải bộ test hoặc dữ liệu master chuẩn do SAP phát hành.

1. [Create a Dimension to Categorize Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md): semantic usage và các thành phần dimension.
2. [Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md): khóa ghép, representative key và ràng buộc mapping.
3. [Create a Text Entity for Attribute Translation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-text-entity-for-attribute-translation-b25726d.md): identifier, language và cột text.
4. [Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md): text association và fallback local.
5. [Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md): vai trò attribute và lựa chọn Text / Association.
6. [Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md): Language và Text không đồng nhất với dịch tự động.
7. [Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md): key/text validation và giới hạn khả dụng các rule.
8. [Enable Time-Dependency for a Dimension or Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md): hiệu lực ngày, overlap và reference date; không được fixture chính mô phỏng.
