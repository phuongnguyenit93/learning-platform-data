# Kiểm tra đơn vị tính, valuation class, nhóm hàng và các trường ảnh hưởng xác định tài khoản

## Mục tiêu học tập

Một lần nhận hàng có thể tăng đúng số tiền nhưng sai số lượng, tăng đúng lượng nhưng ghi sai tài khoản, hoặc sai cả hai vì đơn vị và giá được hiểu không thống nhất. Khi xử lý sai lệch, người làm SAP Functional cần tách ba câu hỏi: lượng được quy đổi ra sao, giá trị được tính thế nào và hệ thống chọn tài khoản theo những yếu tố nào.

Đơn vị tính, valuation class và nhóm hàng có các vai trò khác nhau. Chúng liên hệ với dữ liệu vật tư, mua hàng, định giá, sản xuất, bán hàng, FI và CO nhưng không thể dùng thay thế nhau. Bài học hướng dẫn cách kiểm tra từ dữ liệu chủ tới chứng từ và bút toán để xác định điểm sai đầu tiên.

Sau bài học, bạn có thể:

- Phân biệt đơn vị cơ sở, đơn vị đặt mua, đơn vị tính giá và số lượng làm cơ sở giá.
- Kiểm tra tỷ lệ quy đổi, tính giá trị và ảnh hưởng làm tròn.
- Phân biệt valuation class, material type, material group và các nhóm xác định tài khoản khác.
- Theo dõi các yếu tố xác định tài khoản MM và nhận diện điểm khác với doanh thu SD.
- Thiết kế ca kiểm chứng đúng lượng, đúng giá trị, đúng tài khoản và đúng đối tượng chi phí.

Tên trường, cấp định giá và cơ chế cấu hình phụ thuộc SAP ECC hoặc SAP S/4HANA, release, edition và giải pháp ngành. Các mã tài khoản và dữ liệu trong bài là giả lập, không phải khuyến nghị áp dụng nguyên trạng cho một hệ thống thực.

## 1. Tách ba lớp kiểm tra

| Lớp | Câu hỏi | Dữ liệu cần xem | Loại sai lệch điển hình |
|---|---|---|---|
| Lượng | 8 hộp tương ứng bao nhiêu cái trong kho? | Đơn vị cơ sở, đơn vị giao dịch, quy đổi | Đúng 8 hộp trên đơn nhưng tồn tăng 8 cái thay vì 200 cái |
| Giá trị | Giá ghi là cho một cái, một hộp hay 100 cái? | Giá, đơn vị tính giá, số lượng làm cơ sở giá, tiền tệ và kiểm soát giá | Đúng lượng nhưng giá trị tăng gấp 100 lần |
| Tài khoản và đối tượng | Giá trị đó thuộc tài khoản và trách nhiệm nào? | Valuation class, phạm vi định giá, loại nghiệp vụ, cấu hình, đối tượng nhận | Bút toán cân nhưng vào sai tài khoản tồn hoặc sai cost center |

Không bắt đầu sửa cấu hình tài khoản nếu nguyên nhân là giá được hiểu sai đơn vị. Ngược lại, đổi đơn vị hoặc giá để làm tổng tiền khớp không giải quyết một valuation class sai.

Một kiểm tra đầy đủ cần xác minh cả ba lớp trên cùng tập chứng từ. Thông báo ghi sổ thành công chỉ cho biết hệ thống đã chấp nhận giao dịch theo dữ liệu và cấu hình hiện có, chưa chứng minh đầu ra đáp ứng yêu cầu nghiệp vụ.

## 2. Đơn vị tính: cùng số lượng nhưng khác ý nghĩa

### 2.1. Đơn vị cơ sở

Base unit of measure là đơn vị quản lý lượng tồn của vật tư. Các lượng nhập theo đơn vị khác được quy đổi về đơn vị này theo dữ liệu và quy tắc phù hợp.

Ví dụ, vật tư quản lý theo cái, mua theo hộp, mỗi hộp 25 cái. Nhận 8 hộp phải tương ứng 200 cái nếu đây là tỷ lệ cố định đã được xác nhận.

SAP phân biệt đơn vị cơ sở, đơn vị nhập giao dịch và đơn vị tính giá trong Inventory Management, đồng thời nêu việc quy đổi lượng về đơn vị tồn kho. [SAP Help — Units of Measure in Inventory Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/f962bd534f22b44ce10000000a174cb4.html).

Chọn đơn vị cơ sở cần xét cách quản lý và độ chính xác của nghiệp vụ. Không coi “đơn vị nhỏ nhất” là đáp án tự động cho mọi sản phẩm hoặc giải pháp ngành; phải kiểm tra yêu cầu lượng, khả năng quy đổi và giới hạn hệ thống.

### 2.2. Các đơn vị giao dịch khác

| Khái niệm | Nghĩa cần kiểm tra | Ví dụ |
|---|---|---|
| Order unit | Đơn vị đi cùng số lượng đặt mua | 8 hộp |
| Unit of entry | Đơn vị người dùng ghi nhận trong một biến động hàng | Nhận 8 hộp hoặc 200 cái theo khả năng và dữ kiện |
| Order price unit | Đơn vị mà giá mua và kiểm tra hóa đơn dựa vào | Cái, kg hoặc hộp theo thỏa thuận |
| Sales unit | Đơn vị dùng cho lượng bán trong ngữ cảnh liên quan | Hộp hoặc cái |
| Unit of issue | Đơn vị đề xuất cho những lần xuất phù hợp | Cái |
| Production unit và lượng BOM | Cách biểu diễn lượng trong nghiệp vụ sản xuất | Thành phẩm theo bộ, thành phần theo cái |

Không phải các đơn vị này đều bắt buộc khác nhau. Điều quan trọng là biết trường nào đang giữ nghĩa nào và quan hệ giữa chúng.

SAP mô tả đơn mua có order unit cho lượng đặt và order price unit cho giá, với quy đổi cần thiết khi hai đơn vị không giống nhau. [SAP Help — Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html).

### 2.3. Tỷ lệ phải viết thành một phương trình có đơn vị

Nên ghi:

```text
1 HOP = 25 CAI
8 HOP × 25 CAI/HOP = 200 CAI
```

Không chỉ ghi “quy đổi 1/25” vì người đọc có thể đảo chiều tử và mẫu. Khi nhập vào giao diện có numerator/denominator, đối chiếu thông điệp hoặc cách hệ thống diễn giải bằng lượng có đơn vị.

Phân biệt hai loại quy đổi:

- Quy đổi vật lý cùng chiều đo như kg và g, theo đơn vị được định nghĩa.
- Quy đổi riêng cho vật tư như hộp và cái, phụ thuộc quy cách đóng gói của đúng vật tư.

Không mặc định mọi hộp đều có cùng số cái. Nếu vật tư có đặc thù lượng kép, trọng lượng thay đổi hoặc quy đổi theo điều kiện, cần mô hình sản phẩm phù hợp và dữ kiện riêng; không ép vào tỷ lệ cố định chỉ để hoàn thành file master.

### 2.4. Nguồn quy đổi cần được truy lại

Dữ liệu có thể liên quan material master, purchasing info record và các giá trị đã có trên chứng từ theo loại quy đổi. Cần xem đơn mua hoặc giao dịch đang giữ tỷ lệ nào, không chỉ xem master hiện tại.

Nếu master vừa đổi, chứng từ cũ có thể vẫn mang dữ liệu đã xác định trước đó. Phải kiểm tra khả năng cập nhật và tác động theo trạng thái; không giả định mọi đơn, lần nhận và hóa đơn sẽ tự dùng tỷ lệ mới.

## 3. Đơn vị tính giá và số lượng làm cơ sở giá

### 3.1. Ba thông tin phải được đọc cùng nhau

Một giá như “1.250.000” chưa đủ nghĩa. Cần biết:

1. Tiền tệ là gì.
2. Giá áp dụng cho đơn vị nào.
3. Giá áp dụng cho bao nhiêu đơn vị đó.

Ví dụ:

```text
Giá mua: 1.250.000 VND cho 100 CAI
Giá tương đương một CAI: 1.250.000 / 100 = 12.500 VND/CAI
Giá tương đương một HOP 25 CAI: 25 × 12.500 = 312.500 VND/HOP
```

`CAI` là đơn vị tính giá trong ví dụ, còn `100` là số lượng làm cơ sở giá. Không nhầm số 100 đó với quy đổi “1 hộp = 100 cái”.

### 3.2. Công thức tính giá trị đơn giản

Khi không có thuế, phụ phí, chiết khấu, quy tắc đặc thù hoặc làm tròn ảnh hưởng:

```text
Giá trị = Lượng theo đơn vị tính giá × Giá ghi nhận / Số lượng làm cơ sở giá
```

Ví dụ 200 cái với giá 1.250.000 VND/100 cái:

```text
200 × 1.250.000 / 100 = 2.500.000 VND
```

Nếu lượng trên đơn là 8 hộp, phải đổi 8 hộp về 200 cái hoặc dùng một biểu diễn giá tương đương đã xác nhận trước khi tính. Không nhân 8 với giá cho 100 cái mà bỏ qua hai đơn vị khác nhau.

### 3.3. Price unit của định giá vật tư cũng phải được đọc đúng

Trong dữ liệu định giá, standard price hoặc moving average price có thể được biểu diễn cho một số lượng cơ sở như 1, 100 hoặc 1.000 đơn vị. Mục đích và ý nghĩa phải được phân biệt với điều kiện giá mua trên chứng từ, dù cách tính chuẩn hóa có nét tương tự.

Giá chuẩn 1.250.000 VND với price unit 100 cái tương đương 12.500 VND/cái; không phải giá một cái là 1.250.000. SAP minh họa việc price unit ảnh hưởng cách đọc giá trên đơn vị và độ chính xác cho vật tư giá trị nhỏ. [SAP Learning — Considering the Material Prices](https://learning.sap.com/courses/configuring-core-product-cost-planning/considering-the-material-prices_f131a046-260e-4b89-9ee5-df0091c02ad9).

### 3.4. Giá mua không phải lúc nào cũng bằng giá trị ghi nhận tồn

Price control, giá định giá, tồn hiện hữu, chênh lệch giá và cơ chế kế toán sản phẩm ảnh hưởng cách giá trị đi vào tồn hoặc tài khoản chênh lệch. Vì vậy, công thức giá trị đơn mua không tự thay thế công thức định giá mọi lần nhận hàng.

Nếu dùng giá chuẩn S, cần đối chiếu giá chuẩn và chênh lệch theo thiết kế. Nếu dùng V hoặc mô hình định giá liên quan, phải xét dữ liệu và quy tắc thực tế. Bài không coi mọi trường hợp “giá mua khác giá tồn” là lỗi.

Khi kiểm tra, tách:

- Giá trị thương mại của đơn mua.
- Giá trị tồn được ghi nhận theo mô hình định giá.
- Giá trị GR/IR và các tài khoản chênh lệch liên quan.
- Giá trị công nợ trên hóa đơn.

## 4. Valuation class và các nhóm dễ bị nhầm

### 4.1. Valuation class

Valuation class nhóm các vật tư có yêu cầu xác định tài khoản tương tự. Nó nằm trong dữ liệu định giá của vật tư theo phạm vi liên quan và tham gia lựa chọn tài khoản cho những nghiệp vụ thích hợp.

Nó không phải một số tài khoản G/L và không thể một mình quyết định mọi dòng Nợ/Có. Cùng valuation class vẫn có thể dẫn tới tài khoản khác theo loại nghiệp vụ hoặc những yếu tố cấu hình còn lại.

### 4.2. Material type và account category reference

Material type phân loại vật tư và kiểm soát những đặc điểm của master hoặc việc quản lý lượng/giá trị theo cấu hình. Account category reference liên kết material type với tập valuation class được phép dùng.

Điều đó có nghĩa một material type có thể cho phép nhiều valuation class theo thiết kế, và những material type khác có thể dùng các class tương ứng. Không đọc material type rồi suy ra duy nhất một tài khoản mà không xem valuation class và cấu hình.

SAP mô tả valuation class cùng account category reference như các mắt xích giữa loại vật tư và lựa chọn tài khoản, với các class được phép cho material type. [SAP Learning — Creating Valuation Classes and Account Category References](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/creating-valuation-classes-and-account-category-references_a3106dcc-2802-4317-b5eb-ed61d837aabc).

### 4.3. Material group — nhóm hàng

Material group chủ yếu phân loại vật tư hoặc nhóm hàng/dịch vụ phục vụ mua, tìm kiếm và phân tích theo mô hình liên quan. Nó khác valuation class và không nên được coi là yếu tố duy nhất chọn tài khoản tồn kho.

Tuy nhiên, trong một số luồng mua không có material master, material group có thể liên hệ với valuation class theo cấu hình để đề xuất tài khoản. Vì vậy, hai câu cực đoan “nhóm hàng quyết định mọi tài khoản” và “nhóm hàng không bao giờ ảnh hưởng tài khoản” đều có thể gây sai.

Với dòng có account assignment và không có material master, SAP mô tả khả năng dùng class gắn với material group hoặc class trống cùng transaction key và account grouping để đề xuất tài khoản. Phải kiểm chứng đúng loại nghiệp vụ và cấu hình đó. [SAP Learning — Adjusting Account Determination for Special Cases](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/adjusting-account-determination-for-special-cases).

### 4.4. Các nhóm khác có nghĩa riêng

| Trường/khái niệm | Vai trò | Không đồng nghĩa với |
|---|---|---|
| Material type | Phân loại và điều khiển master/quản lý vật tư | Material group hoặc G/L account |
| Material group | Nhóm hàng phục vụ phân loại và quy tắc có liên quan | Valuation class |
| Valuation class | Nhóm yêu cầu xác định tài khoản trong định giá | Giá chuẩn hoặc material account assignment group của SD |
| Valuation type | Phần định giá trong mô hình split valuation nếu áp dụng | Valuation class |
| Account category reference | Giới hạn valuation class phù hợp material type | Account assignment category của dòng mua |
| Account assignment category | Bản chất gán đối tượng nhận như cost center, order, asset theo nghiệp vụ mua | Account group của BP/customer/supplier |
| Material account assignment group trong bán hàng | Yếu tố phân loại cho xác định tài khoản doanh thu SD | Material group hoặc valuation class |
| Customer account assignment group | Yếu tố xác định tài khoản doanh thu trong ngữ cảnh liên quan | Nhóm tài khoản dùng quản lý customer master |

Tên dịch tiếng Việt có thể gần nhau. Khi thiết kế hoặc báo lỗi, ghi tên SAP và ngữ cảnh để tránh sửa sai trường.

## 5. Các yếu tố xác định tài khoản MM

### 5.1. Sự kiện nghiệp vụ là điểm bắt đầu

Nhận từ mua, xuất cho cost center, xuất cho lệnh, xuất bán, hủy và chênh lệch kiểm kê không có cùng ý nghĩa. Movement type cùng các chỉ báo liên quan giúp hệ thống xác định nghiệp vụ và các transaction/event key được sử dụng theo cấu hình.

Không bắt đầu bằng câu “vật tư này phải luôn vào tài khoản X”. Cần nói rõ dòng tồn hay dòng đối ứng của sự kiện nào.

### 5.2. Chuỗi yếu tố cần kiểm tra

Ở mức khái niệm, các yếu tố có thể gồm:

1. Company code và operating chart of accounts liên quan.
2. Valuation area và valuation grouping code/valuation modification khi được dùng.
3. Transaction/event key được xác định từ nghiệp vụ.
4. General/account modification khi rule của key sử dụng yếu tố này.
5. Valuation class khi rule của key sử dụng class.
6. Các phân biệt hoặc dữ liệu đặc thù khác của quy trình.

SAP trình bày xác định tài khoản biến động hàng với các yếu tố chart, valuation area, vật tư/class, transaction key và general modification. Không phải mọi key dùng mọi yếu tố với cùng quy tắc. [SAP Learning — Setting Up Account Determination](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).

### 5.3. Một số transaction key để nhận diện

| Ví dụ key thường gặp | Ý nghĩa khái quát | Điều cần thận trọng |
|---|---|---|
| BSX | Ghi nhận tồn kho | Tài khoản cụ thể còn phụ thuộc quy tắc và dữ liệu định giá |
| WRX | GR/IR | Không giả định sử dụng cùng mọi yếu tố như BSX |
| GBB | Dòng đối ứng của ghi nhận tồn trong các nghiệp vụ liên quan | Cần xem modifier và loại nghiệp vụ |
| PRD | Chênh lệch giá trong tình huống có áp dụng | Sự xuất hiện và giá trị phụ thuộc mô hình giá và giao dịch |

Key là mã cơ chế xác định, không phải mã tài khoản. Chỉ biết GBB chưa đủ nói đó là tiêu dùng, hủy hay loại đối ứng nào. Một lỗi hiển thị tổ hợp key/modifier/class cung cấp dữ kiện để truy cấu hình, không phải gợi ý thay class thành bất kỳ giá trị nào đã có tài khoản.

### 5.4. Phân biệt xác định G/L với xác định đối tượng CO

Một tài khoản chi phí được xác định đúng chưa chứng minh cost center hoặc order đúng. Cần kiểm tra account assignment trên dòng, đối tượng hiệu lực và quy tắc default/substitution nếu có.

Nếu xuất cho lệnh sản xuất, chi phí cần tới đúng lệnh. Nếu xuất cho bộ phận sử dụng, cần đúng cost center. Không dùng cùng cost center mặc định để vượt lỗi thiếu đối tượng rồi coi account determination đã hoàn tất.

## 6. Xác định tài khoản doanh thu SD là một cơ chế khác

Valuation class có thể liên quan tài khoản tồn và dòng giá vốn qua nghiệp vụ vật tư. Tài khoản doanh thu khi billing chuyển kế toán thường được xác định theo cơ chế SD với các yếu tố như chart, sales organization, account assignment group của đối tác/thông tin thanh toán liên quan, material account assignment group và account key theo cấu hình.

Các trường có thể được sao chép từ dữ liệu chủ vào chứng từ. Cần kiểm tra giá trị thực tế của billing và quy tắc truy cập, không chỉ master hiện tại. SAP mô tả xác định doanh thu bằng condition technique và hỗ trợ phân tích khi không tìm được tài khoản. [SAP Help — Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).

Vì vậy, nếu hóa đơn bán vào sai tài khoản doanh thu, không đổi valuation class như phản xạ đầu tiên. Hãy phân biệt dòng doanh thu với dòng tồn/giá vốn, xác định sự kiện và cơ chế tạo từng dòng.

## 7. Quy trình kiểm tra dữ liệu chủ trước giao dịch

### Bước 1 — Xác nhận đúng vật tư và phạm vi

Ghi mã, quy cách, plant/valuation area, loại nghiệp vụ và hệ thống. Nếu có split valuation, xác định valuation type cần dùng. Không dùng tên vật tư làm khóa duy nhất.

### Bước 2 — Đọc toàn bộ quan hệ đơn vị

Đọc đơn vị cơ sở, đơn vị mua/bán/xuất liên quan và các tỷ lệ. Viết tỷ lệ bằng phương trình có đơn vị. Xác minh với quy cách thực tế hoặc nguồn dữ liệu có thẩm quyền, không chỉ so hai màn hình có cùng số.

### Bước 3 — Chuẩn hóa cách đọc giá

Ghi tiền tệ, đơn vị tính giá, số lượng làm cơ sở giá và các điều kiện bổ sung. Đọc price control, giá định giá và price unit của master khi cần. Tính trước kết quả mong đợi với dữ kiện đơn giản, nêu rõ giả định.

### Bước 4 — Kiểm tra các trường phân loại

So material type, valuation class, material group và account assignment group liên quan với quyết định nghiệp vụ. Kiểm tra class có nằm trong tập được phép và có đúng mục đích phân loại tài khoản không.

### Bước 5 — Truy cấu hình xác định tài khoản đúng nguồn

Xác định chart, valuation grouping, transaction key, modifier và rule sử dụng class. Với doanh thu, truy cơ chế SD tương ứng. Kiểm tra tài khoản đích có master và trạng thái phù hợp trong company code.

### Bước 6 — Kiểm tra đối tượng nhận và vai trò người dùng

Cost center/order/asset phải đúng phạm vi và hiệu lực nếu nghiệp vụ cần. Người dùng có quyền thực hiện bước được giao. Quyền không thay dữ liệu chủ và dữ liệu chủ không tự cấp quyền.

### Bước 7 — Chạy thử, đọc chứng từ và so ba lớp

Đối chiếu lượng theo đơn vị gốc và cơ sở, giá trị cùng tiền tệ và price basis, rồi từng tài khoản cùng đối tượng nhận. Nếu có chênh lệch, tìm lớp sai trước khi sửa.

## 8. Ví dụ đầy đủ: mua theo hộp, định giá theo cái

### 8.1. Dữ kiện học tập

Vật tư R là một loại bu lông có cùng quy cách trong toàn ca:

| Dữ kiện | Giá trị |
|---|---|
| Company code/plant giả lập | VN01/HN01 |
| Đơn vị cơ sở | CAI |
| Đơn vị đặt mua | HOP |
| Quy đổi cố định của R | 1 HOP = 25 CAI |
| Lượng đặt và nhận | 8 HOP = 200 CAI |
| Giá mua thuần | 1.250.000 VND cho 100 CAI |
| Giá định giá trong ca | Giá chuẩn S, 1.250.000 VND với price unit 100 CAI |
| Giá tương đương | 12.500 VND/CAI |
| Valuation class | VC-R, mã giả lập đã được phép và xác nhận cho R |
| Material group | MG-BOLT, nhóm phân loại bu lông |
| Xuất dùng sau nhận/hóa đơn | 40 CAI cho cost center CC-MAINT |

Giả định không có tồn đầu, thuế, phụ phí, chiết khấu, tỷ giá, chênh lệch giá, hao hụt, giao dịch khác hoặc thay đổi master giữa ca. Nhận đủ hàng trước, ghi đủ hóa đơn, sau đó xuất dùng 40 cái; chưa thanh toán. Các tài khoản và đối tượng CO có dữ liệu đúng phạm vi, hiệu lực.

Tài khoản học tập:

- INV-R: tồn vật tư R.
- GRIR: trung gian nhận hàng/hóa đơn.
- AP-T: tài khoản đối chiếu phải trả của supplier dùng trong ca.
- EXP-MAINT: chi phí tiêu dùng cho mục đích bảo trì của ca.

### 8.2. Kết quả mong đợi theo từng bước

**Đơn mua:**

```text
8 HOP × 25 CAI/HOP = 200 CAI
200 CAI × 1.250.000 VND / 100 CAI = 2.500.000 VND
```

Lưu và kiểm tra chứng từ có cả lượng mua và cơ sở giá đúng. Không chỉ xem tổng tiền 2.500.000.

**Nhận hàng:** tăng 200 cái và giá trị tồn 2.500.000 VND theo giả định giá chuẩn bằng giá mua tương đương. Bút toán khái niệm: Nợ INV-R 2.500.000, Có GRIR 2.500.000.

**Ghi hóa đơn:** đúng lượng 8 hộp/200 cái và giá trị 2.500.000 VND. Bút toán khái niệm: Nợ GRIR 2.500.000, Có supplier/AP-T 2.500.000. Dòng supplier và cập nhật AP-T là quan hệ sổ phụ–sổ cái của cùng ghi nhận, không phải hai khoản phải trả riêng.

**Xuất dùng 40 cái:**

```text
40 × 12.500 = 500.000 VND
```

Giảm 40 cái, giảm INV-R 500.000; ghi Nợ EXP-MAINT 500.000 vào CC-MAINT theo thiết kế và Có INV-R 500.000.

### 8.3. Đối chiếu cuối ca

| Chỉ tiêu | Kết quả |
|---|---:|
| Lượng tồn | 200 − 40 = 160 CAI |
| Giá trị tồn | 2.500.000 − 500.000 = 2.000.000 VND |
| Chi phí tiêu dùng | 500.000 VND tại CC-MAINT |
| GR/IR của ca | Cân về giá trị sau nhận và hóa đơn đủ, đúng giá |
| Phải trả | 2.500.000 VND, chưa thanh toán |

Kiểm tra giá trị trong phạm vi ca:

```text
Giá trị R nhận = tồn cuối + chi phí xuất dùng
2.500.000 = 2.000.000 + 500.000 VND
```

Tổng này không thay thế đối chiếu tài khoản hoặc đối tác. Nếu hệ thống ghi đúng 2.500.000 vào một tài khoản tồn khác, giá trị vẫn cân nhưng tiêu chí tài khoản chưa đạt.

### 8.4. Các sai lệch có thể phân biệt bằng ca này

| Dữ kiện sai | Hệ quả có thể quan sát theo ca | Lớp cần xem trước |
|---|---|---|
| Quy đổi thành 1 HOP = 20 CAI trong khi hợp đồng giá vẫn theo 100 CAI | 8 hộp thành 160 cái; giá trị thương mại tính theo dữ liệu ấy có thể thành 2.000.000 thay vì 2.500.000 | Quy đổi và dữ liệu chứng từ |
| Price basis bị nhập 1 CAI thay vì 100 CAI với cùng số giá | Giá trị đơn giản tính cho 200 cái thành 250.000.000 VND | Số lượng làm cơ sở giá |
| Giá chuẩn/price unit đọc sai | Giá trị tồn hoặc chênh lệch có thể khác kỳ vọng | Dữ liệu định giá và price control |
| VC-R bị thay class khác vẫn có tài khoản | Hệ thống có thể ghi sổ thành công nhưng vào tài khoản khác | Class, rule và tài khoản đích |
| MG-BOLT đổi trong mua tồn thông thường, các yếu tố định khoản không đổi | Không được mặc định tài khoản tồn phải đổi | Phạm vi tác động của material group |
| Xuất vào một cost center khác còn hiệu lực | Tài khoản và tổng có thể đúng nhưng báo cáo trách nhiệm sai | Đối tượng nhận chi phí |

Các hệ quả thực tế phụ thuộc chứng từ đã giữ giá trị nào và quy tắc hệ thống. Bảng cung cấp cách khoanh vùng, không thay cho việc tái hiện có kiểm soát trên môi trường thử.

## 9. Ca nhận từng phần: số dư và phạm vi phải được đọc đúng

Đây là ca độc lập dùng cùng quy cách và giá của R, không cộng với ca đã xuất 40 cái ở trên. Đơn mua 8 hộp, nhưng mới nhận 5 hộp và đã ghi hóa đơn đúng phần nhận đó. Không có xuất dùng hoặc giao dịch khác.

```text
5 HOP = 125 CAI
Giá trị nhận và hóa đơn: 125 × 1.250.000 / 100 = 1.562.500 VND
Phần chưa nhận: 3 HOP = 75 CAI, giá trị theo đơn 937.500 VND
```

Kết quả của ca:

- Tồn là 125 cái, giá trị 1.562.500 VND.
- Phải trả là 1.562.500 VND vì chưa thanh toán.
- GR/IR của phần đã nhận và đã ghi hóa đơn đúng giá cân về giá trị.
- Đơn vẫn còn phần lượng chưa nhận 75 cái theo dữ kiện; GR/IR cân không chứng minh đơn đã nhận đủ.

Đây là ví dụ vì sao một chỉ tiêu kế toán không thay thế trạng thái số lượng của đơn. Ngược lại, số tiền còn lại của đơn mua không tự là khoản công nợ hóa đơn đã ghi nhận.

## 10. Mua không có material master: vai trò nhóm hàng cần được thử riêng

Giả sử một dòng mua tiêu dùng được nhập bằng mô tả, không có material master, dùng material group MG-OFFICE và account assignment tới cost center. Nếu mô hình được cấu hình đề xuất G/L từ material group thông qua valuation class cùng các yếu tố liên quan, cần kiểm tra:

1. Material group của đúng dòng.
2. Class được cấu hình cho nhóm trong cơ chế này, không phải class của một vật tư không được dùng.
3. Account assignment category và modifier phù hợp.
4. Tài khoản được đề xuất và khả năng thay đổi theo thiết kế.
5. Cost center hoặc đối tượng nhận, hiệu lực và trách nhiệm.
6. Thời điểm ghi chi phí theo cách nhận/hóa đơn được thiết kế.

Không lấy kết quả ca này để kết luận thay MG-BOLT của một vật tư tồn kho sẽ tự thay valuation class trên vật tư hoặc mọi tài khoản nhận hàng. Hai nhánh có nguồn dữ liệu khác nhau cần kịch bản riêng.

## 11. Xử lý khi dữ liệu hoặc tài khoản sai

### 11.1. Ghi nhận đủ bằng chứng trước khi thay đổi

Một phiếu phân tích nên có:

- Vật tư, plant/valuation area và valuation type nếu áp dụng.
- Loại nghiệp vụ, chứng từ nguồn và dòng.
- Lượng ở từng đơn vị, tỷ lệ quy đổi và dữ liệu trên chứng từ.
- Giá, tiền tệ, đơn vị tính giá, price basis, price control và giá định giá.
- Valuation class, material type, material group và các trường liên quan.
- Chart, transaction key, modifier và rule xác định tài khoản khi có.
- Tài khoản, số tiền, cost center/order và ngày ghi sổ thực tế so với kỳ vọng.

Ghi “sai tài khoản của vật tư R” mà không có sự kiện và tổ hợp nguồn sẽ khiến các nhóm khó phân biệt dữ liệu chủ sai với cấu hình thiếu.

### 11.2. Tìm điểm đầu tiên bị lệch

Nếu đơn đã có tổng giá trị sai, xem đơn vị và giá trước khi phân tích bút toán nhận hàng. Nếu đơn đúng và lượng nhận đúng nhưng tài khoản sai, xem dữ liệu định giá và xác định tài khoản. Nếu tài khoản đúng nhưng đối tượng chi phí sai, xem account assignment và nguồn dẫn xuất.

Nếu vật tư có split valuation, kiểm tra dữ liệu ở đúng phần định giá. Nếu so hai plant, phải xác nhận chúng có cùng hoặc khác valuation grouping và rule tài khoản trước khi kết luận một bên sai.

### 11.3. Không sửa master để vượt lỗi mà chưa hiểu bản chất

Đổi valuation class sang giá trị đã có cấu hình có thể giúp giao dịch chạy nhưng làm sai phân loại kế toán. Đổi material group chỉ để giá trị lọt báo cáo mong muốn có thể tác động tìm nguồn hoặc những quy tắc khác. Đổi đơn vị cơ sở có thể ảnh hưởng lượng, chứng từ và quan hệ dữ liệu rộng hơn.

Với dữ liệu đã có tồn hoặc giao dịch, các thay đổi quan trọng có giới hạn và phụ thuộc theo phiên bản. Phải đọc thông báo, xác minh cách thay đổi được hỗ trợ và thiết kế xử lý dữ liệu liên quan. Không xóa hoặc đảo chứng từ chỉ để bỏ điều kiện chặn thay đổi master mà chưa có mục tiêu nghiệp vụ và kế hoạch phù hợp.

## 12. Bộ kiểm chứng cho dữ liệu và xác định tài khoản

| Phép kiểm | Điều cần chứng minh |
|---|---|
| Quy đổi mua–cơ sở | Lượng nguyên hộp và lượng lẻ được biểu diễn đúng; đơn vị và quy tắc làm tròn phù hợp |
| Giá theo 1/100/1.000 đơn vị | Giá trị tương đương được tính đúng, không nhầm price basis với tỷ lệ đóng gói |
| Nhận và hóa đơn từng phần | Lượng, giá trị và số còn lại đúng từng chứng từ; GR/IR đọc đúng phạm vi |
| Xuất dùng cho cost center/order | Lượng và giá trị giảm đúng; tài khoản và đối tượng nhận đúng |
| Các valuation class cần dùng | Mỗi class hợp lệ dẫn tới tài khoản đúng theo từng nghiệp vụ đại diện |
| Các plant/valuation grouping | Đúng tổ hợp tài khoản dự kiến, kể cả khi hai plant dùng cùng class |
| Material group trên nhánh không có master | Đề xuất tài khoản đúng cơ chế và đối tượng phí đúng |
| Hóa đơn bán | Doanh thu theo nhóm xác định tài khoản SD đúng; phân biệt với tài khoản tồn/giá vốn |
| Thiếu hoặc sai dữ liệu | Thông báo và trách nhiệm xử lý đúng; không âm thầm dùng giá trị ngoài chủ đích |
| Đảo hoặc xử lý lại trong phạm vi | Tác động lượng/giá trị được đối chiếu, không tạo ghi nhận trùng |

Bằng chứng cần nối được dữ liệu chủ, chứng từ và bút toán. Một bảng cấu hình có tài khoản không chứng minh nguồn từ master và giao dịch đã đưa đúng tổ hợp vào đó.

## 13. Bài tập tự đối chiếu

### Đề bài

Một vật tư có đơn vị cơ sở CAI, 1 HOP = 12 CAI. Doanh nghiệp đặt và nhận 15 hộp, giá mua là 900.000 VND cho 100 cái. Trong ca học tập, giá chuẩn cũng tương đương 9.000 VND/cái, không có tồn đầu, thuế, phụ phí, chênh lệch, tỷ giá hoặc giao dịch khác. Sau nhận đủ và ghi hóa đơn đủ, xuất 30 cái cho cost center CC-A; chưa thanh toán.

1. Tính lượng và giá trị nhận, giá trị xuất, tồn cuối và phải trả.
2. Nếu người dùng nói “material group đúng nên tài khoản tồn chắc chắn đúng”, cần kiểm tra thêm gì?
3. Nếu hóa đơn bán của một giao dịch khác vào sai tài khoản doanh thu, có nên đổi valuation class ngay không?

### Tự đối chiếu

Lượng nhận: 15 × 12 = **180 cái**. Giá trị nhận và hóa đơn: 180 × 900.000 / 100 = **1.620.000 VND**. Xuất 30 cái có giá trị **270.000 VND**. Tồn cuối **150 cái**, giá trị **1.350.000 VND**. Phải trả còn **1.620.000 VND** vì chưa thanh toán. Trong ca đúng giá đã cho, GR/IR của nhận và hóa đơn cân về giá trị.

Material group không đủ chứng minh tài khoản tồn. Cần kiểm tra đúng vật tư/phạm vi định giá, valuation class, chart, valuation grouping nếu dùng, transaction key, modifier và rule của nghiệp vụ, cùng tài khoản đích và bút toán thực tế.

Không đổi valuation class như bước đầu để sửa doanh thu. Cần phân biệt dòng doanh thu với tồn/giá vốn rồi phân tích các trường và cơ chế xác định tài khoản SD trên chứng từ liên quan. Sửa đúng nguồn giúp bảo toàn các nghiệp vụ khác đang dùng vật tư.

Kiểm tra đơn vị, valuation class và nhóm hàng có chất lượng khi người làm functional chứng minh được cùng sự kiện đúng lượng, đúng giá trị và đúng tài khoản. Phân biệt vai trò của từng trường giúp nhóm MM, SD, PP, FI, CO và logistics tìm nguyên nhân ở đúng lớp dữ liệu và cấu hình.