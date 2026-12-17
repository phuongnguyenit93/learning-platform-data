# Xây analytical model với số đo và chiều cần công bố

> **Trọng tâm bài học:** Xây analytic model là chốt tập số đo, chiều và ngữ cảnh mà consumer được phép dùng để trả lời một câu hỏi cụ thể, không phải đưa mọi cột nguồn lên báo cáo. **Nguyên tắc cốt lõi:** Chỉ nghiệm thu khi bề mặt phân tích, grain, đơn vị, tập dòng và công thức đều khớp expected độc lập; field selection không thay authorization hay bằng chứng runtime.

## Mục tiêu học tập

- Thiết kế bề mặt v1 với số đo, chiều, dependency association và những trường cố ý chưa chọn.
- Phân biệt phạm vi sản phẩm, layout truy vấn và tập dòng được phép của từng audience.
- Tính Revenue, Cost, Margin, ItemCount và tỷ lệ của tổng ở nhiều cấp mà không trộn currency hoặc scale.
- Kiểm chứng khóa, payload, mapping vùng và hiện diện dòng 0 với expected độc lập tại cùng cut.
- Xử lý nhóm thiếu master, mẫu số bằng 0, dữ liệu sai bù tổng và ngữ cảnh không cùng phiên bản bằng cổng phù hợp.
- Lập hồ sơ bàn giao tách PASS mô phỏng khỏi quyền consumer, metadata và runtime chưa được kiểm.

Một fact đã đối soát không có nghĩa mọi cột của fact đều phải xuất hiện trong công cụ báo cáo. Người dùng cần biết số nào có thể cộng, số nào phải tính lại theo ngữ cảnh, có thể phân tích theo chiều nào và kết quả áp dụng cho tập chứng từ nào. Analytical model là nơi biến các lựa chọn ấy thành một hợp đồng tiêu thụ rõ ràng, thay vì đưa cả kho dữ liệu lên một màn hình rồi để từng báo cáo tự đoán.

Bài thuộc chương **Mô hình Datasphere**, module **SAP_DATA_ANALYTICS**. Phạm vi là thiết kế lớp phân tích từ fact và dimension đã chuẩn bị, kiểm chứng các số đo, chiều và bộ lọc cần công bố. Mục tiêu xuyên suốt là theo được số báo cáo về chứng từ, giữ đúng dấu, tiền tệ, khóa và phạm vi quyền. Không xây lại kết nối, luồng nạp, dimension thời gian hay hướng dẫn dựng một dashboard hoàn chỉnh.

**Ranh giới thực hành:** Tất cả object, người dùng, mã chứng từ, snapshot, số tiền và kết quả dưới đây là tổng hợp. JavaScript chỉ tính trên mảng trong bộ nhớ; không đăng nhập, không đọc dữ liệu thật, không gọi SAP/API, không tạo model, không deploy và không thay đổi quyền. Những bước giao diện là bản thiết kế để người có quyền kiểm chứng sau này, không phải xác nhận đã thực hiện trên tenant. Không đưa mật khẩu, token, thông tin cá nhân hay dữ liệu khách hàng thật vào bài.

## 1. Bắt đầu từ câu hỏi tiêu thụ, không từ danh sách cột

### 1.1 Analytical model nằm ở đâu?

Trong tài liệu SAP, **Analytic Model** là lớp đa chiều dùng cho phân tích, với nguồn có thể là fact hoặc một analytic model khác. Bài dùng một fact trong standard space sử dụng SAP HANA, không áp dụng cho file space. Tên “analytical model” trong đề bài chỉ cùng lớp đối tượng này. Không nhầm nó với model import được tạo riêng bên trong SAP Analytics Cloud. [SAP: Creating an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/creating-an-analytic-model-e5fbe9e.md)

Một chuỗi trách nhiệm nên được đọc như sau:

- Nguồn đã đối soát: chứng từ nào, ở mốc nào, có đầy đủ và đúng nội dung không?
- Fact: một dòng là gì, khóa nào giữ danh tính, amount có dấu và currency mang nghĩa gì?
- Dimension/association: mỗi khóa fact tìm đúng thành viên nào, có thiếu hoặc nhiều đối tác không?
- Analytic model: chọn số đo và chiều nào để trả lời đúng câu hỏi; ngữ cảnh tính và phạm vi sản phẩm là gì?
- Consumer: tài khoản nào, model/runtime nào, biến và filter nào thực sự được dùng khi truy vấn?

Một cột bị bỏ khỏi bảng trình bày ở bước cuối không tự sửa lỗi từ các bước trước. Một tổng đúng sau khi bỏ chiều cũng không chứng minh chiều đó được mapping đúng.

### 1.2 Hợp đồng tối thiểu của tình huống

Nhóm tài chính cần một model hẹp, tên thiết kế `AM_LAB_SALES_M17`. Nó trả lời: “Trong tháng 11/2026, doanh thu thuần, giá vốn, lãi gộp và tỷ suất lãi gộp của các chứng từ POSTED là bao nhiêu theo công ty và đồng tiền chứng từ? Khi cần, có thể drill theo khách hàng bán hàng và vùng bán hàng hay không?”

Đây là phân tích doanh thu đã có dấu theo hợp đồng nguồn tổng hợp, không phải định nghĩa kế toán chuẩn cho một CDS cụ thể. Không mặc nhiên lấy mọi bút toán hoặc mọi status làm doanh thu.

| Thành phần hợp đồng | Giá trị của lab |
|---|---|
| Mã hợp đồng | `M17` |
| Fact/cut | `F_LAB_SALES`, ảnh bất biến `S17` |
| Nguồn logic | `S4A`, client `100`, ledger `0L` |
| Phạm vi sản phẩm | Company `VN10`, `VN20`; ngày từ `2026-11-01` đến trước `2026-12-01`; status `POSTED` |
| Grain nguồn | Một dòng chứng từ theo system/client/ledger/company/năm/document/item |
| Tiền | `revenueMinor`, `costMinor` đã có dấu; VND scale 0, USD scale 2 |
| Chỉ tiêu v1 | Revenue, Cost, Margin, MarginPct, ItemCount |
| Chiều v1 | Company, Month, Currency, SoldToCustomer, SalesRegion, CustomerState |
| Quy tắc thiếu chủ | Giữ fact, SalesRegion=NULL, CustomerState=`NO_CUSTOMER_MASTER`; không đoán vùng |
| Đơn vị khác | Quantity EA/KG không thuộc model v1 |
| Audience tổng hợp | `U_ALL` được xem hai company; `U_VN10` chỉ được xem VN10; `U_NONE` không được xem dòng nào |
| Phạm vi kết luận | PASS mô phỏng của hợp đồng; SAP runtime và quyền thật chưa được kiểm |

`Month` là tháng của posting date trong hợp đồng này. Nó không phải fiscal period mặc định của mọi hệ thống SAP. Khóa năm tài chính vẫn được giữ trong lớp chứng từ dùng đối soát; không suy từ tháng dương lịch rằng năm/kỳ kế toán đã đúng.

Các audience ở đây là các tập được phép do đề bài quy định, không phải tài khoản thật. Không thử cấp quyền hoặc đăng nhập như các persona ấy. Phép lọc trong oracle chỉ là mô hình của **kết quả quyền mong muốn**, không phải triển khai Data Access Control.

### 1.3 Quyết định chọn và quyết định bảo vệ là hai việc khác

Có ba câu hỏi độc lập:

1. **Cần trường nào?** Đây là thiết kế bề mặt phân tích: tên nghiệp vụ, measure và dimension cần cho câu hỏi.
2. **Cần dòng nào?** Đây là phạm vi sản phẩm và ngữ cảnh truy vấn: kỳ, status, ledger, company, biến hoặc filter.
3. **Ai được xem dòng nào qua đường nào?** Đây là hợp đồng quyền và cơ chế bảo vệ đã được cấu hình, kiểm chứng.

Ví dụ, bỏ Company khỏi phần Rows chỉ gộp các company đang được phép vào cùng nhóm currency. Nó không biến `U_ALL` thành `U_VN10`. Tương tự, một model cố định tháng 11 là sản phẩm theo tháng, không phải bằng chứng rằng người dùng không còn quyền đọc các tháng khác qua object khác.

Với yêu cầu trường nhạy cảm, việc bỏ field khỏi một model không chứng minh field ấy đã được bảo vệ trên mọi đường truy cập. Cần chủ dữ liệu xác nhận cả lineage, object được chia sẻ, consumer và khả năng truy cập nguồn. Bài này không chứa dữ liệu nhạy cảm và không cung cấp cách vượt quyền.

### 1.4 Luồng quyết định để tạo một bề mặt có thể nghiệm thu

Sơ đồ mô tả thiết kế và các phép kiểm của M17. Mỗi nhánh là quyết định trên hồ sơ hoặc fixture; không phải lệnh tạo, deploy hay truy vấn SAP thật.

```mermaid
flowchart TD
    A["Chốt câu hỏi, grain và phạm vi M17"] --> B["Xác minh fact, cut, đơn vị và khóa"]
    B --> C["Chọn measure và quy tắc tính tại ô"]
    C --> D["Chọn dimension, mapping và dependency cần giữ"]
    D --> E{"Cùng cut và audience được chốt?"}
    E -- Chưa --> H["HOLD hoặc UNKNOWN, giữ bằng chứng thiếu"]
    E -- Có --> F["So đủ khóa và payload với expected độc lập"]
    F --> G["Đối chiếu Company Currency và nhóm vùng"]
    G --> I["Tính lại MarginPct từ tổng của từng ô"]
    I --> J["Kiểm dòng 0, thiếu master và suppression"]
    J --> K{"Các cổng hợp đồng đều đạt?"}
    K -- Không --> H
    K -- Có --> L["PASS riêng cho fixture M17 S17"]
    L --> M["Giữ cổng phát hành tới khi đủ runtime và quyền"]
    H --> M
```

Việc quay lại một cổng không cho phép tự sửa expected hoặc mở quyền. Đổi câu hỏi, cut, danh mục trường hay policy phải được nhận diện bằng hợp đồng và bộ bằng chứng mới.

## 2. Thiết kế từ fact đến bề mặt công bố

### 2.1 Chốt fact trước khi thêm model

Dữ liệu nguồn phải vượt các cổng trước sau:

- Có manifest/cut tái lập được, thay vì hai lần preview cách nhau vài giây.
- Khóa đủ miền, duy nhất và không null/rỗng; document/item giữ dạng chuỗi có số 0 đầu.
- Revenue/Cost đã có dấu theo một hợp đồng nguồn; credit âm không bị đảo thêm lần nữa.
- Currency và đơn vị được xác định cho từng measure; amount null không được đổi thành 0 để tính cho đủ.
- Tập nguồn và các dòng ngoài phạm vi được giải trình, không xóa khỏi bằng chứng.
- Fact cùng dimension dùng cùng cut đã chốt hoặc có chính sách thời điểm rõ ràng.

Trong lab, Revenue và Cost là số nguyên minor units để kiểm toán số học dễ dàng. Khi thiết kế model thật, phải xác định kiểu DECIMAL/scale và giá trị lưu là major hay minor trước; không gán trực tiếp cột `12345` minor USD thành `12345 USD` rồi chỉ sửa cách format. Binding currency là metadata ngữ nghĩa, không tự đổi hệ đơn vị lưu trữ.

### 2.2 Phiếu số đo

Nguồn fact truyền thông tin kiểu dữ liệu, semantic type và aggregation chuẩn sang analytic model. Với measure có semantic Amount with Currency hoặc Quantity with Unit, cột currency/unit liên quan được đưa theo. Vì thế, rà việc chọn measure phải bao gồm cặp đơn vị, không chỉ checkbox của một số. [SAP: Add a Fact to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-fact-to-an-analytic-model-27075ee.md)

| Measure công bố | Công thức hợp đồng lab | Ngữ cảnh tính | Đơn vị và cổng kiểm |
|---|---|---|---|
| Revenue | Tổng `revenueMinor` | Tập fact đã lọc theo quyền và sản phẩm | Amount, gắn Currency; kiểm riêng từng currency |
| Cost | Tổng `costMinor` | Cùng tập fact của Revenue | Amount, cùng currency; khoản đảo giữ dấu âm |
| Margin | Revenue − Cost | Tại ô phân tích đang xét | Amount cùng currency, không tự chuyển dấu trình bày |
| MarginPct | `100 × Margin / Revenue` nếu Revenue khác 0 | Tính từ các tổng của ô, không cộng tỷ lệ từng dòng/nhóm con | Percentage; Revenue=0 trả NULL theo policy lab |
| ItemCount | Tổng hằng số 1 cho từng item đã giữ | Đếm dòng chứng từ, không đếm ô đang hiển thị | Integer; bao gồm dòng tiền 0 |

Tài liệu SAP phân biệt measure nguồn, calculated, restricted, count distinct, currency conversion và non-cumulative. Loại nào được dùng phải theo câu hỏi, không phải tất cả số đều SUM. Bài chỉ thiết kế các số đo ở bảng trên; không coi một vòng lặp JavaScript là bằng chứng engine đã tính tương tự. [SAP: Create a Measure in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-measure-in-an-analytic-model-e4cc3e8.md)

`MarginPct` không có currency riêng nhưng mẫu số và tử số phải xuất phát từ cùng currency và tập dòng. Nếu một ô chứa cả VND và USD chưa chuyển đổi, không có tỷ lệ “toàn công ty” hợp lệ bằng cách cộng hai lượng tiền ấy. Ở v1, giữ Currency trong mọi phép đối chiếu. Một yêu cầu tiền báo cáo chung cần hợp đồng chuyển đổi riêng về rate type, ngày tỷ giá, target currency, rounding và các trường hợp thiếu tỷ giá.

Trong thiết kế này, `Month`, hằng số dòng dùng cho `ItemCount` và `CustomerState` là **field dẫn xuất do nhóm mô hình hóa định nghĩa**. Chúng phải được chuẩn bị và kiểm trong lớp nguồn/ngữ nghĩa phù hợp trước khi đưa vào hợp đồng model; không phải các field SAP tự sinh khi tick chọn association. Tương tự, mã `enrich` mô phỏng output bảo toàn fact được yêu cầu, không chứng minh navigation của engine thực tế giữ đúng tất cả dòng chưa match. Nếu engine/output quan sát chưa thỏa hợp đồng, giữ HOLD và xem lại thiết kế hợp lệ, không lấy oracle làm bằng chứng đã sửa runtime.

`ItemCount` không phải số hóa đơn distinct. D001 có hai item nên đóng góp 2. Đếm document mà bỏ company/năm/ledger có thể gộp hai chứng từ hợp lệ. Nếu consumer cần DocumentCount thì phải bổ sung measure/hợp đồng kiểm riêng, không đổi tên ItemCount thành DocumentCount.

### 2.3 Phiếu chiều và ranh giới công bố

SAP gọi các attribute dùng trong analytic model là dimension. Có thể chọn dimension liên kết từ fact và cả dimension của dimension; text và hierarchy liên quan cũng có vai trò trong lớp tiêu thụ. Nếu cùng một dimension đóng nhiều vai trò, tên/alias cần diễn đạt rõ vai trò. [SAP: Dimensions in the Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/dimensions-in-the-analytic-model-b05ddf4.md)

| Trường/nhóm | Quyết định v1 | Lý do và điều phải giữ |
|---|---|---|
| Company | Chọn | Cấp trách nhiệm báo cáo; mã không thay bằng tên không duy nhất |
| Month | Chọn | Đúng posting month của hợp đồng; không gán nghĩa fiscal period |
| Currency | Đi cùng amount | Không tách giá trị khỏi đơn vị, không gộp tiền không cùng cơ sở |
| SoldToCustomer | Chọn | Giữ ID khách trong namespace; không dùng tên như khóa |
| SalesRegion | Chọn qua customer association | Phân tích vùng; kiểm mapping đầy đủ company và cờ thiếu master |
| CustomerState | Chọn trong sản phẩm kiểm soát v1 | Nêu `MATCHED` hoặc `NO_CUSTOMER_MASTER`, tránh để NULL vùng bị hiểu là 0 |
| Product/Category | Chưa chọn trong v1 | Chưa có câu hỏi cần phân tích; đưa vào sẽ tăng hợp đồng và các ca kiểm |
| Quantity/Unit | Chưa chọn trong v1 | Có EA/KG; tránh một “Total Quantity” trộn đơn vị ngoài nhu cầu |
| Snapshot, load attempt | Giữ ở hồ sơ kiểm soát, không làm chiều nghiệp vụ mặc định | Không nhân snapshot/attempt rồi tính như giao dịch mới |
| Document/item | Giữ tại lớp chứng từ đối soát; không đưa mặc định vào bảng tổng v1 | Cần đường truy vết được phép, không nhất thiết công bố toàn chi tiết cho mọi consumer |

Quyết định “chưa chọn” là giảm bề mặt và trách nhiệm sản phẩm, không chứng nhận column-level security. Một số cột kỹ thuật còn cần làm mapping hoặc phụ thuộc của association; không được ép bỏ chúng bằng cách cắt khóa nguồn. Trong editor, các dimension/attribute cần cho association có thể không được bỏ chọn; phiếu thiết kế phải ghi phần cần giữ thay vì hứa danh sách hiển thị giống hệt một allowlist lý tưởng. [SAP: Creating an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/creating-an-analytic-model-e5fbe9e.md)

Việc lựa chọn dimension/attribute được thực hiện từ source hoặc dimension liên quan trong properties panel. Bài kiểm ngữ nghĩa output mong muốn; không đưa một cấu hình CSN tự bịa và gọi là model đã triển khai. [SAP: Add a Dimension to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-dimension-to-an-analytic-model-4caf098.md)

### 2.4 Filter, variable và restricted measure không thay cho nhau

Một global filter của analytic model là filter tĩnh cho toàn model trước khi story tiêu thụ. V1 trực tiếp trên fact dùng một biểu thức phạm vi đã chốt; không suy từ một giao diện story rằng phạm vi model đã đổi. [SAP: Create a Global Filter in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-global-filter-in-an-analytic-model-e9924dc.md)

Trong lab, ledger/status/date/company sản phẩm là các điều kiện cùng hợp đồng. Có thể biểu diễn thành một biểu thức kết hợp sau khi xác minh tên cột và cú pháp editor thực tế; biểu thức JavaScript bên dưới chỉ là đặc tả, không phải chuỗi để dán trực tiếp vào editor SAP.

Nếu nhóm muốn thay tháng bằng biến, cần một phiên bản hợp đồng mới: giá trị bắt buộc/default, ngày biên, ảnh dữ liệu dùng được, consumer truyền giá trị gì và phép kiểm cho tháng rỗng. Không đổi v1 cố định tháng 11 thành “tự chọn mọi tháng” chỉ vì muốn bảng xem linh hoạt hơn.

Một restricted measure như “Revenue của VN10” sẽ giới hạn một số đo, không mặc nhiên giới hạn toàn model. Nếu Cost hoặc ItemCount vẫn được tính toàn hai company, các ô không còn cùng tập. Vì thế, hợp đồng phải nêu measure nào có restriction riêng và không dùng restriction của một measure làm kiểm soát quyền cho các measure khác.

## 3. Fixture: chứng từ, association và expected độc lập

### 3.1 Dữ liệu fact thô

Mọi dòng có `system=S4A`, `client=100`, `fiscalYear=2026`. Ledger mặc định `0L`, status mặc định `POSTED`; hai ngoại lệ được ghi ngay trong bảng. Document/item là chuỗi và không bị cast thành số. Cột nhãn F01… chỉ phục vụ bài, không phải một thành phần khóa SAP chuẩn.

`revenueMinor` và `costMinor` có cùng currency ở từng dòng. VND dùng scale 0; USD dùng scale 2. Quantity chỉ là dữ kiện cho quyết định không đưa vào v1, chưa dùng để suy đơn giá khi các đơn vị khác nhau.

| Nhãn | Company | Ledger | Ngày | Status | Document/item | Customer | Product | Revenue minor | Cost minor | Currency | Quantity/unit |
|---|---|---|---|---|---|---|---|---:|---:|---|---|
| F01 | VN10 | 0L | 2026-11-01 | POSTED | D001/001 | C01 | P01 | 1200000 | 800000 | VND | 2 EA |
| F02 | VN10 | 0L | 2026-11-02 | POSTED | D001/002 | C01 | P01 | 300000 | 180000 | VND | 1 EA |
| F03 | VN10 | 0L | 2026-11-03 | POSTED | D002/001 | C01 | P01 | -200000 | -120000 | VND | -1 EA |
| F04 | VN10 | 0L | 2026-11-04 | POSTED | D003/001 | C01 | P01 | 0 | 0 | VND | 0 EA |
| F05 | VN10 | 0L | 2026-11-05 | POSTED | D004/001 | C02 | P02 | 12345 | 10000 | USD | 3 EA |
| F06 | VN10 | 0L | 2026-11-06 | POSTED | D005/001 | C02 | P02 | -345 | -200 | USD | -1 EA |
| F07 | VN20 | 0L | 2026-11-07 | POSTED | D006/001 | C01 | P01 | 500000 | 300000 | VND | 2 KG |
| F08 | VN20 | 0L | 2026-11-08 | POSTED | D007/001 | C03 | P03 | 250000 | 150000 | VND | 1 KG |
| F09 | VN20 | 0L | 2026-11-30 | POSTED | D008/001 | C03 | P02 | 5000 | 3500 | USD | 1 EA |
| F10 | VN20 | 0L | 2026-11-30 | POSTED | D009/001 | C99 | P02 | 0 | 0 | USD | 0 EA |
| F11 | VN10 | 0L | 2026-10-31 | POSTED | D010/001 | C01 | P01 | 900000 | 500000 | VND | 1 EA |
| F12 | VN10 | 0L | 2026-11-15 | DRAFT | D011/001 | C01 | P01 | 800000 | 400000 | VND | 1 EA |
| F13 | VN30 | 0L | 2026-11-16 | POSTED | D012/001 | C01 | P01 | 700000 | 350000 | VND | 1 EA |
| F14 | VN10 | 2L | 2026-11-17 | POSTED | D013/001 | C01 | P01 | 600000 | 300000 | VND | 1 EA |
| F15 | VN10 | 0L | 2026-12-01 | POSTED | D014/001 | C01 | P01 | 100000 | 60000 | VND | 1 EA |

Phạm vi sản phẩm của `M17` chọn F01–F10. F11 sai tháng, F12 chưa POSTED, F13 ngoài company sản phẩm, F14 khác ledger và F15 ở đúng biên loại trừ. Chúng là năm dòng ngoài phạm vi của model này, không có nghĩa dữ liệu nguồn sai hoặc được phép xóa chúng.

### 3.2 Customer dimension

Customer key của lab là `system+client+company+customer`. Không suy khóa ấy thành khóa chuẩn của mọi đối tượng khách hàng SAP. Nó là hợp đồng đã cho để chứng minh vì sao customer code riêng lẻ không đủ trong tình huống.

| System | Client | Company | Customer | SalesRegion |
|---|---|---|---|---|
| S4A | 100 | VN10 | C01 | NORTH |
| S4A | 100 | VN10 | C02 | EXPORT |
| S4A | 100 | VN20 | C01 | SOUTH |
| S4A | 100 | VN20 | C03 | CENTRAL |

F01–F04 phải tìm NORTH, F05–F06 tìm EXPORT, F07 tìm SOUTH, F08–F09 tìm CENTRAL. F10 không có customer master, vẫn ở output với CustomerState=`NO_CUSTOMER_MASTER` và SalesRegion=NULL. Nhãn trình bày có thể là “Chưa có chủ khách hàng”, nhưng mã NULL và cờ trạng thái vẫn được giữ trong bằng chứng; không đổi thành một vùng thật như SOUTH.

Nếu metadata được đặt “mỗi fact có tối đa một member”, cần kiểm uniqueness trên key master đầy đủ. Không dùng cardinality hoặc MIN(region) để làm một nguồn trùng master trông hợp lệ. Đây là cổng mô hình, không phải một tác vụ tự sửa dữ liệu chủ.

### 3.3 Expected chi tiết nhập độc lập

Trước khi viết hàm làm giàu, tạo expected dưới đây từ bảng nguồn và bảng master. Không lấy output của chính hàm rồi gắn nhãn expected. Các nhãn/khóa đủ phải được nối với manifest `S17` để tái lập.

| Nhãn | CustomerState | SalesRegion | Revenue minor | Cost minor | Currency | ItemCount |
|---|---|---|---:|---:|---|---:|
| F01 | MATCHED | NORTH | 1200000 | 800000 | VND | 1 |
| F02 | MATCHED | NORTH | 300000 | 180000 | VND | 1 |
| F03 | MATCHED | NORTH | -200000 | -120000 | VND | 1 |
| F04 | MATCHED | NORTH | 0 | 0 | VND | 1 |
| F05 | MATCHED | EXPORT | 12345 | 10000 | USD | 1 |
| F06 | MATCHED | EXPORT | -345 | -200 | USD | 1 |
| F07 | MATCHED | SOUTH | 500000 | 300000 | VND | 1 |
| F08 | MATCHED | CENTRAL | 250000 | 150000 | VND | 1 |
| F09 | MATCHED | CENTRAL | 5000 | 3500 | USD | 1 |
| F10 | NO_CUSTOMER_MASTER | NULL | 0 | 0 | USD | 1 |

Trạng thái NO_CUSTOMER_MASTER được hợp đồng v1 cho phép **với cờ hiện rõ và owner xác nhận policy**. Nó không chứng minh F10 đã có vùng bán hàng đúng. Nếu một consumer mới bắt buộc mọi dòng phải có vùng xác định, cùng output này phải HOLD ở cổng enrichment của consumer đó; không đổi policy v1 âm thầm hoặc loại F10 để hết NULL.

## 4. Dựng số báo cáo từ expected, rồi mới thiết kế màn hình

### 4.1 Mức Company/Currency

Mỗi ô tính Margin từ hai tổng tương ứng, rồi tính MarginPct từ Revenue của chính ô. Trong bảng, MarginPct chỉ được làm tròn để đọc; oracle giữ đủ giá trị số cho kiểm tolerance. Không làm tròn từng dòng tiền trước khi cộng lại.

| Company | Currency | Revenue minor | Cost minor | Margin minor | ItemCount | MarginPct xấp xỉ |
|---|---|---:|---:|---:|---:|---:|
| VN10 | VND | 1300000 | 860000 | 440000 | 4 | 33.846154% |
| VN10 | USD | 12000 | 9800 | 2200 | 2 | 18.333333% |
| VN20 | VND | 750000 | 450000 | 300000 | 2 | 40.000000% |
| VN20 | USD | 5000 | 3500 | 1500 | 2 | 30.000000% |

Ví dụ VN10/VND: Revenue=`1200000+300000−200000+0=1300000`; Cost=`800000+180000−120000+0=860000`; Margin=`440000`. F04 góp 0 tiền nhưng góp 1 item, vì model đếm dòng nghiệp vụ còn tồn tại, không chỉ dòng có tiền khác 0.

USD minor phải được diễn đạt đúng khi trình bày: Revenue VN10 `12000` minor tương ứng `120.00 USD`, không phải `12,000.00 USD`. Tất cả bảng số học trong bài ghi rõ minor để tránh trộn với số hiển thị major trong một consumer tương lai.

### 4.2 Bỏ Company khỏi Rows

Nếu audience vẫn là U_ALL, bỏ Company chỉ tổng hợp theo Currency:

| Currency | Revenue minor | Cost minor | Margin minor | ItemCount | MarginPct xấp xỉ |
|---|---:|---:|---:|---:|---:|
| VND | 2050000 | 1310000 | 740000 | 6 | 36.097561% |
| USD | 17000 | 13300 | 3700 | 4 | 21.764706% |

Không cộng MarginPct công ty. VND `33.846154+40=73.846154%` khác `740000/2050000×100≈36.097561%`. Cũng không lấy trung bình hai tỷ lệ khi mẫu số Revenue khác nhau. Một consumer hiển thị subtotal phải được thử ở cấp này, không chỉ kiểm từng dòng con.

ItemCount toàn fixture là 10. Số ô Company/Currency là 4. Số currency là 2. Ba con số đều đúng nhưng có grain khác nhau. Khi lọc một customer, ItemCount thay theo tập fact; đếm số cell đang hiển thị không phải cách thay thế.

### 4.3 Thêm SalesRegion

Đối chiếu thêm chiều phải bảo toàn nguồn, không chỉ cho bảng đẹp hơn:

| Company | SalesRegion | CustomerState | Currency | Revenue minor | Cost minor | Margin minor | ItemCount |
|---|---|---|---|---:|---:|---:|---:|
| VN10 | NORTH | MATCHED | VND | 1300000 | 860000 | 440000 | 4 |
| VN10 | EXPORT | MATCHED | USD | 12000 | 9800 | 2200 | 2 |
| VN20 | SOUTH | MATCHED | VND | 500000 | 300000 | 200000 | 1 |
| VN20 | CENTRAL | MATCHED | VND | 250000 | 150000 | 100000 | 1 |
| VN20 | CENTRAL | MATCHED | USD | 5000 | 3500 | 1500 | 1 |
| VN20 | NULL | NO_CUSTOMER_MASTER | USD | 0 | 0 | 0 | 1 |

Ở nhóm cuối, MarginPct là NULL vì Revenue=0, không được suy là 0% lợi nhuận. `NULL ratio`, `0 money` và `1 item` có thể đồng thời đúng. Zero suppression trong consumer có thể làm nhóm đó không xuất hiện trên bảng; vậy cần một phép kiểm riêng không suppression để xác nhận nguồn và ngoại lệ vẫn được giữ.

### 4.4 Tập được phép khác với tập toàn sản phẩm

| Audience lab | Các fact được phép trong M17 | Revenue VND | Revenue USD minor | ItemCount |
|---|---|---:|---:|---:|
| U_ALL | F01–F10 | 2050000 | 17000 | 10 |
| U_VN10 | F01–F06 | 1300000 | 12000 | 6 |
| U_NONE | Không có | Không có nhóm | Không có nhóm | 0 |

“Không có nhóm” không phải dòng `currency=NULL, Revenue=0`. Một tập rỗng có thể làm consumer hiển thị ô trống hoặc một giá trị theo cấu hình của nó; phải kiểm và ghi đúng hành vi thực tế, không tự suy từ oracle.

Một cách sai là chạy U_ALL, bỏ cột Company rồi so tổng đó với expected U_VN10. Trường hợp này vừa sai audience vừa sai bằng chứng, dù không còn nhìn thấy mã VN20 trong bảng. Oracle dưới đây kiểm tập nguồn được phép **trước** grouping, nhưng không thể chứng nhận tài khoản thật đã có cùng cơ chế bảo vệ.

## 5. Oracle chỉ trong bộ nhớ

Mã có ba lớp độc lập về vai trò: dữ kiện raw/master, expected nhập tường minh và các hàm tạo candidate/so sánh. `ctx` gắn M17/S17/audience; nó không phải session SAP. `validateSurface` là cổng hợp đồng của lab, không phải trình kiểm metadata SAP. Không đưa mã này vào tenant hoặc gọi nó là implementation DAC.

```javascript
'use strict';
const assert = (c, m) => { if (!c) throw new Error(m); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const clone = x => structuredClone(x);
const throws = (fn, tag) => {
  let e; try { fn(); } catch (x) { e=x; }
  assert(e && String(e.message).includes(tag), 'EXPECTED_THROW:'+tag);
};
const rows = [
 ['F01','VN10','0L','2026-11-01','POSTED','D001','001','C01','P01',1200000,800000,'VND',2,'EA'],
 ['F02','VN10','0L','2026-11-02','POSTED','D001','002','C01','P01',300000,180000,'VND',1,'EA'],
 ['F03','VN10','0L','2026-11-03','POSTED','D002','001','C01','P01',-200000,-120000,'VND',-1,'EA'],
 ['F04','VN10','0L','2026-11-04','POSTED','D003','001','C01','P01',0,0,'VND',0,'EA'],
 ['F05','VN10','0L','2026-11-05','POSTED','D004','001','C02','P02',12345,10000,'USD',3,'EA'],
 ['F06','VN10','0L','2026-11-06','POSTED','D005','001','C02','P02',-345,-200,'USD',-1,'EA'],
 ['F07','VN20','0L','2026-11-07','POSTED','D006','001','C01','P01',500000,300000,'VND',2,'KG'],
 ['F08','VN20','0L','2026-11-08','POSTED','D007','001','C03','P03',250000,150000,'VND',1,'KG'],
 ['F09','VN20','0L','2026-11-30','POSTED','D008','001','C03','P02',5000,3500,'USD',1,'EA'],
 ['F10','VN20','0L','2026-11-30','POSTED','D009','001','C99','P02',0,0,'USD',0,'EA'],
 ['F11','VN10','0L','2026-10-31','POSTED','D010','001','C01','P01',900000,500000,'VND',1,'EA'],
 ['F12','VN10','0L','2026-11-15','DRAFT','D011','001','C01','P01',800000,400000,'VND',1,'EA'],
 ['F13','VN30','0L','2026-11-16','POSTED','D012','001','C01','P01',700000,350000,'VND',1,'EA'],
 ['F14','VN10','2L','2026-11-17','POSTED','D013','001','C01','P01',600000,300000,'VND',1,'EA'],
 ['F15','VN10','0L','2026-12-01','POSTED','D014','001','C01','P01',100000,60000,'VND',1,'EA']
];
const raw=rows.map(([id,company,ledger,date,status,document,item,customer,product,revenueMinor,costMinor,currency,quantity,unit])=>({
 id,system:'S4A',client:'100',fiscalYear:'2026',company,ledger,date,status,
 document,item,customer,product,revenueMinor,costMinor,currency,quantity,unit
}));
const master=[
 ['VN10','C01','NORTH'],['VN10','C02','EXPORT'],
 ['VN20','C01','SOUTH'],['VN20','C03','CENTRAL']
].map(([company,customer,region])=>({system:'S4A',client:'100',company,customer,region}));
const keyFields=['system','client','ledger','company','fiscalYear','document','item'];
const key=r=>JSON.stringify(keyFields.map(f=>r[f]));
const dimKey=r=>JSON.stringify([r.system,r.client,r.company,r.customer]);
const text=x=>typeof x==='string' && x.length>0;
function checkKeys(rs, fn, fields, tag) {
 const seen=new Set();
 for(const r of rs) {
  assert(fields.every(f=>text(r[f])),tag+'_KEY');
  const k=fn(r); assert(!seen.has(k),tag+'_DUPLICATE'); seen.add(k);
 }
}
const ctx={contract:'M17',cut:'S17',audience:'U_ALL'};
const grants={U_ALL:['VN10','VN20'],U_VN10:['VN10'],U_NONE:[]};
function context(c) {
 assert(c.contract==='M17' && c.cut==='S17','CONTEXT');
 assert(Object.hasOwn(grants,c.audience),'AUDIENCE');
}
function select(rs,c) {
 context(c);
 const chosen=rs.filter(r=>r.system==='S4A' && r.client==='100' && r.ledger==='0L'
  && ['VN10','VN20'].includes(r.company) && r.status==='POSTED'
  && r.date>='2026-11-01' && r.date<'2026-12-01'
  && grants[c.audience].includes(r.company));
 checkKeys(chosen,key,keyFields,'FACT');
 for(const r of chosen) {
  assert(['VND','USD'].includes(r.currency),'CURRENCY');
  assert(Number.isSafeInteger(r.revenueMinor) && Number.isSafeInteger(r.costMinor),'AMOUNT');
 }
 return chosen;
}
function enrich(rs,ds) {
 checkKeys(ds,dimKey,['system','client','company','customer'],'DIM');
 const m=new Map(ds.map(d=>[dimKey(d),d]));
 return rs.map(r=>{
  const d=m.get(dimKey(r));
  return {...r,month:r.date.slice(0,7),region:d ? d.region : null,
   customerState:d ? 'MATCHED' : 'NO_CUSTOMER_MASTER',itemCount:1};
 });
}
const expectedRows=[
 ['F01','VN10','D001','001','C01',1200000,800000,'VND','NORTH','MATCHED'],
 ['F02','VN10','D001','002','C01',300000,180000,'VND','NORTH','MATCHED'],
 ['F03','VN10','D002','001','C01',-200000,-120000,'VND','NORTH','MATCHED'],
 ['F04','VN10','D003','001','C01',0,0,'VND','NORTH','MATCHED'],
 ['F05','VN10','D004','001','C02',12345,10000,'USD','EXPORT','MATCHED'],
 ['F06','VN10','D005','001','C02',-345,-200,'USD','EXPORT','MATCHED'],
 ['F07','VN20','D006','001','C01',500000,300000,'VND','SOUTH','MATCHED'],
 ['F08','VN20','D007','001','C03',250000,150000,'VND','CENTRAL','MATCHED'],
 ['F09','VN20','D008','001','C03',5000,3500,'USD','CENTRAL','MATCHED'],
 ['F10','VN20','D009','001','C99',0,0,'USD',null,'NO_CUSTOMER_MASTER']
];
const expected=expectedRows.map(([id,company,document,item,customer,revenueMinor,costMinor,currency,region,customerState])=>({
 id,system:'S4A',client:'100',ledger:'0L',fiscalYear:'2026',company,document,item,
 customer,revenueMinor,costMinor,currency,region,customerState,month:'2026-11',itemCount:1
}));
const payload=r=>JSON.stringify([r.customer,r.revenueMinor,r.costMinor,r.currency,
 r.region,r.customerState,r.month,r.itemCount]);
function compare(actual,want) {
 checkKeys(actual,key,keyFields,'ACTUAL'); checkKeys(want,key,keyFields,'EXPECTED');
 const a=new Map(actual.map(r=>[key(r),r])),w=new Map(want.map(r=>[key(r),r]));
 let missing=0,extra=0,changed=0;
 for(const [k,r] of w) { if(!a.has(k)) missing++; else if(payload(a.get(k))!==payload(r)) changed++; }
 for(const k of a.keys()) if(!w.has(k)) extra++;
 return {missing,extra,changed};
}
function group(rs,axes) {
 const out=new Map();
 for(const r of rs) {
  const values=axes.map(x=>r[x]), k=JSON.stringify(values);
  if(!out.has(k)) out.set(k,{axes:values,revenue:0,cost:0,count:0});
  const g=out.get(k);
  g.revenue+=r.revenueMinor;g.cost+=r.costMinor;g.count+=r.itemCount;
  assert(Number.isSafeInteger(g.revenue)&&Number.isSafeInteger(g.cost),'SUM_RANGE');
 }
 return [...out.values()].map(g=>({...g,margin:g.revenue-g.cost,
  pct:g.revenue===0 ? null : 100*(g.revenue-g.cost)/g.revenue
 })).sort((a,b)=>JSON.stringify(a.axes).localeCompare(JSON.stringify(b.axes)));
}
const get=(gs,axes)=>gs.find(g=>same(g.axes,axes));
function checkGroup(g,r,c,n) {
 assert(g && g.revenue===r && g.cost===c && g.count===n && g.margin===r-c,'GROUP');
 if(r===0) assert(g.pct===null,'ZERO_RATIO');
 else assert(Math.abs(g.pct-100*(r-c)/r)<1e-10,'PCT');
}
const surface={
 measures:['Revenue','Cost','Margin','MarginPct','ItemCount'],
 dimensions:['Company','Month','Currency','SoldToCustomer','SalesRegion','CustomerState'],
 amountCurrency:{Revenue:'Currency',Cost:'Currency',Margin:'Currency'},
 ratioRule:'RATIO_OF_GROUP_SUMS',scope:'M17',cut:'S17'
};
function validateSurface(s) {
 assert(s.scope==='M17' && s.cut==='S17','SURFACE_CONTEXT');
 assert(same([...s.measures].sort(),[...surface.measures].sort()),'MEASURE_SET');
 assert(same([...s.dimensions].sort(),[...surface.dimensions].sort()),'DIMENSION_SET');
 for(const x of ['Revenue','Cost','Margin']) assert(s.amountCurrency[x]==='Currency','CURRENCY_BINDING');
 assert(s.ratioRule==='RATIO_OF_GROUP_SUMS','RATIO_RULE');
}
const actual=enrich(select(raw,ctx),master);
assert(raw.length===15 && actual.length===10,'SCOPE_COUNT');
assert(same(compare(actual,expected),{missing:0,extra:0,changed:0}),'BASELINE_DETAIL');
validateSurface(surface);
const cc=group(actual,['company','currency']);
checkGroup(get(cc,['VN10','VND']),1300000,860000,4);
checkGroup(get(cc,['VN10','USD']),12000,9800,2);
checkGroup(get(cc,['VN20','VND']),750000,450000,2);
checkGroup(get(cc,['VN20','USD']),5000,3500,2);
const totals=group(actual,['currency']);
checkGroup(get(totals,['VND']),2050000,1310000,6);
checkGroup(get(totals,['USD']),17000,13300,4);
const region=group(actual,['company','region','customerState','currency']);
assert(region.length===6,'REGION_GROUPS');
checkGroup(get(region,['VN20',null,'NO_CUSTOMER_MASTER','USD']),0,0,1);
assert(actual.filter(r=>r.revenueMinor===0).length===2,'ZERO_ROWS');
const vnCtx={...ctx,audience:'U_VN10'};
const vn=enrich(select(raw,vnCtx),master), vnExpected=expected.filter(r=>r.company==='VN10');
assert(same(compare(vn,vnExpected),{missing:0,extra:0,changed:0}),'VN10_KEYS');
checkGroup(get(group(vn,['currency']),['VND']),1300000,860000,4);
checkGroup(get(group(vn,['currency']),['USD']),12000,9800,2);
assert(enrich(select(raw,{...ctx,audience:'U_NONE'}),master).length===0,'EMPTY_AUDIENCE');
const n1=actual.filter(r=>r.id!=='F04');
assert(compare(n1,expected).missing===1,'N1_MISSING_ZERO');
assert(get(group(n1,['currency']),['VND']).revenue===2050000,'N1_MONEY_SAME');
const n2=clone(actual).map(r=>r.company==='VN10'&&r.customer==='C01'?{...r,region:'SOUTH'}:r);
assert(compare(n2,expected).changed===4,'N2_WRONG_REGION');
assert(same(group(n2,['currency']),totals),'N2_TOTALS_SAME');
throws(()=>enrich(select(raw,ctx),[...master,{...master[0]}]),'DIM_DUPLICATE');
const n4=clone(actual).map(r=>r.id==='F03'?{...r,revenueMinor:200000,costMinor:120000}:r);
assert(compare(n4,expected).changed===1,'N4_DOUBLE_SIGN');
checkGroup(get(group(n4,['currency']),['VND']),2450000,1550000,6);
const sumVndPct=get(cc,['VN10','VND']).pct+get(cc,['VN20','VND']).pct;
assert(Math.abs(sumVndPct-get(totals,['VND']).pct)>30,'N5_NONADDITIVE_RATIO');
assert(compare(actual,vnExpected).extra===4,'N6_UNAUTHORIZED_KEYS_IN_DESIRED_POLICY');
assert(get(group(actual,['currency']),['VND']).revenue!==get(group(vn,['currency']),['VND']).revenue,
 'N6_HIDE_COMPANY_IS_NOT_AUTH');
const s7=clone(surface);delete s7.amountCurrency.Revenue;
throws(()=>validateSurface(s7),'CURRENCY_BINDING');
const s8=clone(surface);s8.measures.push('Quantity');
throws(()=>validateSurface(s8),'MEASURE_SET');
throws(()=>compare(actual,[...expected,{...expected[0]}]),'EXPECTED_DUPLICATE');
const n10=clone(actual).map(r=>r.id==='F01'?{...r,costMinor:r.costMinor+100}:
 r.id==='F02'?{...r,costMinor:r.costMinor-100}:r);
assert(compare(n10,expected).changed===2,'N10_COSTS_COMPENSATE');
assert(same(group(n10,['company','currency']),cc),'N10_GROUP_TOTALS_SAME');
const n11=actual.filter(r=>r.customerState==='MATCHED');
assert(compare(n11,expected).missing===1,'N11_INNER_LOSES_F10');
assert(get(group(n11,['currency']),['USD']).revenue===17000,'N11_MONEY_SAME');
const badAmount=clone(raw);badAmount[0].revenueMinor=null;
throws(()=>select(badAmount,ctx),'AMOUNT');
throws(()=>select(raw,{...ctx,cut:'S16'}),'CONTEXT');
throws(()=>select(raw,{...ctx,audience:'UNSPECIFIED'}),'AUDIENCE');
assert(same(compare([...actual].reverse(),expected),{missing:0,extra:0,changed:0}),'ORDER_INDEPENDENT');
console.log('M17: raw15 selected10 companyCurrency4 regionGroups6');
console.log('U_ALL: VND2050000/cost1310000; USD17000/cost13300 minor; count10');
console.log('U_VN10: VND1300000/cost860000; USD12000/cost9800 minor; count6');
console.log('ALL_SYNTHETIC_MODEL_ASSERTIONS_PASSED');
```

### 5.1 Cách đọc kết quả và giới hạn của oracle

Dòng kết thúc `ALL_SYNTHETIC_MODEL_ASSERTIONS_PASSED` nghĩa là các assertion mô phỏng đã đúng với hằng số của bài. Nó không có nghĩa model SAP tồn tại, cú pháp calculated measure đã được engine chấp nhận, amount metadata đã chuyển minor sang major, hay tài khoản thật đã bị giới hạn đúng.

`payload` chỉ gồm các trường được hợp đồng v1 đem ra đối chiếu: customer, tiền, currency, region, trạng thái chủ, tháng và item count. Ngày chi tiết trong tháng, Product và Quantity không nằm trong phép equality đó; không dùng kết quả này để chứng nhận toàn bộ raw payload đã được bảo toàn.

`compare` từ chối tập có key trùng trước khi so payload. Với các tập key duy nhất, nó báo missing/extra/changed. Vì vậy, không diễn giải “changed=0” khi uniqueness đã thất bại như một phép so hoàn tất. Nếu sản phẩm cho phép bag có nhiều dòng cùng business key, cần hợp đồng multiplicity khác; bài này giữ một dòng cho mỗi item nguồn.

Phần `select` giả định fixture có chuỗi ngày ISO hợp lệ và source/cut đã được kiểm. So sánh chuỗi là đúng cho ngày cố định YYYY-MM-DD của lab, không là parser ngày tổng quát cho input bẩn hay timezone. Phần master có region không null ở bốn dòng baseline; thiếu region ở một member đã match chưa được tình huống chính mô phỏng. Khi thêm ca ấy phải định nghĩa CustomerState/quality code riêng, không gộp mọi null thành thiếu master.

`validateSurface` so bộ trường của **hợp đồng v1 lý tưởng**. Nó không đọc metadata thật, không phân loại mọi technical dependency cần giữ và không thay kiểm tra quyền. Nếu editor buộc giữ một cột association, người thiết kế phải cập nhật bảng mapping/hồ sơ bề mặt thực tế theo khả năng hỗ trợ, không sửa oracle để che thiếu bằng chứng bảo vệ.

Khối mã dùng Number cho số nguyên nhỏ, có kiểm safe integer cho input tiền và tổng. Không dùng nó như thư viện tiền tổng quát: amount/scale ngoài miền biểu diễn hoặc công thức conversion phức tạp cần kiểu số và policy khác đã được kiểm. MarginPct dùng floating point chỉ cho tỷ lệ, không làm thay đổi số tiền nguyên đang đối soát.

## 6. Từ thiết kế sang runbook kiểm chứng model

### 6.1 Phiếu thao tác, không phải yêu cầu deploy thật

Người có quyền có thể chuyển thiết kế thành các checkpoint sau trong môi trường thử nghiệm riêng được duyệt. Bài hiện tại dừng ở hồ sơ thiết kế và oracle; không có tác vụ nào yêu cầu truy cập SAP.

1. Chọn đúng standard space, nguồn fact và cut đã nghiệm thu; ghi technical name và phiên bản liên quan.
2. Tạo bản thiết kế analytic model từ fact phù hợp, không dùng dimension như nguồn fact chỉ vì cùng có một cột số.
3. Rà các source measures và semantic units kế thừa; xác định phép ánh xạ major/minor đúng trước khi so với bảng lab.
4. Chọn Company, Month và customer association phục vụ câu hỏi; rà mapping đủ namespace và các field buộc giữ do phụ thuộc.
5. Đặt tên nghiệp vụ rõ cho Revenue, Cost, Margin, MarginPct và Sold-to Customer; không dùng “Amount” cho cả hai measure khác nghĩa.
6. Tạo các phép tính theo đúng cấp tổng hợp của hợp đồng; kiểm cú pháp và semantics trong tài liệu phiên bản/engine được dùng.
7. Ràng buộc global filter/variable của sản phẩm; ghi expression có hiệu lực và toàn bộ giá trị ngữ cảnh quan sát.
8. Rà bảo vệ dữ liệu tại model, nguồn và dimension; không suy một dimension được liên kết là quyền của nó tự bảo vệ fact trong mọi cấu hình.
9. So analytical preview ở từng grain được cam kết, gồm trường hợp bỏ Company và thêm SalesRegion; giữ nguyên audience/cut khi đổi layout.
10. Chỉ đưa vào kế hoạch phát hành sau khi có đầy đủ evidence runtime, quyền consumer, chất lượng và tác động dependency.

Save giữ định nghĩa design-time; Deploy tạo/cập nhật runtime. Hai việc không đồng nghĩa, và một preview cần được gắn với đúng bản đang xét. Không dùng ảnh đã Save để khẳng định consumer đang đọc thay đổi mới. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

### 6.2 Ma trận hình dạng truy vấn

Không chỉ kiểm một layout mặc định vì association, group key và tỷ lệ có thể lộ lỗi ở những hình dạng khác nhau.

| Phép quan sát theo hợp đồng | Kết quả mô phỏng cần thấy | Lỗi có thể phát hiện |
|---|---|---|
| Company/Currency với U_ALL | 4 nhóm, count tổng 10 | Sai phạm vi, sign/scale, cộng tiền khác currency |
| Currency với U_ALL | 2 nhóm; MarginPct tính lại từ tổng | Cộng tỷ lệ nhóm con, bỏ currency |
| Company/Region/State/Currency | 6 nhóm, F10 vẫn có một item ngoại lệ | Sai mapping C01, inner-like exclusion, che NULL |
| Company/Currency với U_VN10 | 2 nhóm, count 6 | Ghép nhầm audience/model/version hoặc kỳ vọng quyền sai |
| Currency với U_VN10 sau bỏ Company | Tiền VN10 không đổi | Nhầm layout với quyền |
| U_NONE | Không có fact/nhóm theo oracle | Tự coi thiếu persona là full access |
| Chi tiết được phép dùng đối soát | 10 khóa hoặc 6 khóa đúng audience | Mất dòng 0, payload sai bù tổng |
| MarginPct ở nhóm Revenue=0 | NULL theo hợp đồng | Gán 0% hoặc chia cho 0 ngoài policy |

Analytical preview cho phép thay đổi các chiều, Rows/Columns, filter, giá trị biến, totals và zero suppression. Ghi lại các lựa chọn đó cùng kết quả, vì đổi suppression hay filter có thể làm số dòng hiển thị thay đổi mà dữ liệu nguồn chưa đổi. Không cần export dữ liệu thật để hoàn tất bài. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

### 6.3 Field selection và authorization: evidence nào còn thiếu?

Với Data Access Control trên analytic model, cần rà các tiêu chí mapping và nguồn áp dụng: trực tiếp, qua source hoặc qua dimension với tùy chọn liên quan. Bằng chứng phải đi tới đúng đường consumer, không chỉ một bảng kết quả của người tạo model. [SAP: Apply a Data Access Control to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/apply-a-data-access-control-to-an-analytic-model-8d8e2f9.md)

Phạm vi trong bài chỉ là kiểm phòng thủ theo allowlist được cho sẵn. Muốn kết luận quyền thật, tối thiểu cần:

- Chủ dữ liệu xác nhận danh tính/role được phép và tập tiêu chí; không tự tạo một persona toàn quyền để tiện thử.
- Bản cấu hình bảo vệ và mapping đang có hiệu lực, cùng lineage nguồn/dimension liên quan.
- Người được phép thu evidence cho các audience kiểm thử, ở đúng consumer và object/version.
- Expected đã được thu hẹp theo tập được phép, không chia sẻ bảng expected rộng hơn cho người không được xem.
- Kết quả có cả ca được phép và ca không được phép, với nguyên nhân thiếu quyền/phạm vi được phân biệt với lỗi kết nối hoặc dữ liệu rỗng.

Không sao chép raw data ra tệp để “dễ kiểm quyền”, không bỏ DAC, không đổi roles và không chuyển sang một đường truy cập ít bảo vệ hơn để làm bảng khớp. Khi evidence chưa có, ghi UNKNOWN/HOLD và người có trách nhiệm bổ sung.

### 6.4 Thay đổi model là thay đổi hợp đồng tiêu thụ

Đổi tên nghiệp vụ để rõ nghĩa có mức ảnh hưởng khác việc đổi technical name, bỏ field, đổi currency binding hoặc thay công thức MarginPct. Với mỗi thay đổi cần liệt kê consumer phụ thuộc và giữ expected cũ/mới theo contract version riêng.

Ví dụ thêm Quantity cần ít nhất Unit và hợp đồng tính cộng theo EA/KG; không có điều đó thì không chỉ thêm checkbox rồi công bố “Quantity Total”. Thêm ProductCategory cần uniqueness/coverage và phép kiểm phân nhóm. Thêm một measure chuyển đổi currency cần rate và rounding policy; không tái dùng total VND cộng USD của v1 làm chuẩn mới.

Nếu thay nguồn model thành một analytic model khác để tái sử dụng, cần kiểm những gì được kế thừa: measures, variables, filters, associations và quyền liên quan có thể đã mang sẵn hạn chế. Không coi model con là một fact trần mới. Bài không xây mô hình nhiều tầng; đây là cổng xem lại phạm vi, không phải một lý do tự mở thêm công việc.

## 7. Sản phẩm mẫu: hồ sơ lựa chọn và bàn giao M17

### 7.1 Chuỗi đầu-cuối

Đầu vào là 15 fact và 4 customer member ở S17. Chọn phạm vi M17 giữ 10 fact, làm giàu theo key đầy đủ, so 10 expected độc lập rồi tạo 4 nhóm Company/Currency và 6 nhóm có SalesRegion. Sau đó đổi layout sang Currency, tính lại MarginPct; cuối cùng thử tập quyền mong muốn U_VN10 trước grouping, so 6 khóa và hai tổng của VN10.

Sản phẩm bàn giao là: phiếu bề mặt v1, bản đồ source/association, các bảng expected, oracle cùng ca âm, danh sách thiếu evidence runtime và phiếu quyết định dưới đây. Không có tệp CSN, model đã deploy hoặc story được tạo trong bài.

### 7.2 Các lựa chọn có lý do

| Quyết định | Vì sao chọn | Nếu chọn khác cần gì? |
|---|---|---|
| Một model hẹp cho câu hỏi M17 | Người dùng không phải đoán mọi field và tránh bổ sung các phép cộng chưa có hợp đồng | Một nhu cầu Quantity/Category có contract và ca kiểm riêng |
| Giữ Currency cùng Revenue/Cost/Margin | Tiền không cùng đơn vị không được gộp; format không thay scale lưu | Chuyển đổi currency được duyệt với ngày/rate/rounding |
| MarginPct là tỷ lệ của tổng tại ô | Tỷ lệ không cộng được theo công ty hoặc customer | Một chỉ tiêu trung bình khác phải có tên/mẫu số riêng |
| Giữ F04/F10 và trạng thái thiếu chủ | Dòng 0 có danh tính; loại chúng chỉ làm count/coverage đẹp hơn | Thay policy cần owner, expected/version mới và đánh giá đủ phạm vi |
| Rà audience trước grouping, tách khỏi layout | Bỏ Company không giới hạn được dòng của một người dùng | Cơ chế quyền thật phải có mapping/readback ở consumer hợp lệ |

### 7.3 Phiếu quyết định mô phỏng

```text
Artifact: LAB_AM_M17 / DESIGN_AND_IN_MEMORY_ONLY
Contract/cut: M17 / S17
Source scope: S4A; client 100; ledger 0L; companies VN10,VN20
Date interval: [2026-11-01, 2026-12-01); POSTED only
Source: raw 15; selected product 10; outside scope 5
Fact key: system,client,ledger,company,fiscalYear,document,item
Detail comparison: missing 0; extra 0; changed payload 0; duplicate keys 0
Base unit: integer minor units; VND scale 0; USD scale 2
U_ALL totals:
  VND revenue 2050000; cost 1310000; margin 740000; items 6
  USD revenue 17000; cost 13300; margin 3700; items 4
Layouts: Company/Currency 4 groups; Region/State/Currency 6 groups
Customer coverage: 9 matched facts; F10 missing master, retained with flag
U_VN10 desired policy: 6 facts; VND revenue 1300000; USD revenue 12000
Surface v1: Revenue,Cost,Margin,MarginPct,ItemCount;
  Company,Month,Currency,SoldToCustomer,SalesRegion,CustomerState
Not selected for v1: Quantity/Unit, ProductCategory, load-attempt browsing
Decision: PASS specified synthetic calculations and desired-policy simulation
Customer assignment: F10 still unresolved, accepted only under stated v1 policy
SAP runtime / actual model metadata / actual consumer rights: NOT_EXECUTED
Publication gate: HOLD until authorized runtime and consumer evidence exists
```

Nếu source cut không còn đọc lại được, hoặc consumer sử dụng S18 trong khi expected là S17, dừng kết luận equality và dựng lại cặp bằng chứng cùng mốc. Không đổi nhãn expected S17 thành S18 chỉ để giữ trạng thái PASS.

Nếu doanh nghiệp không chấp nhận vùng chưa xác định, giữ HOLD enrichment cho F10. Không lấy dòng 0 làm lý do bỏ nó. Nếu chiều association có nhiều member cùng key, giữ HOLD cấu trúc trước khi gọi MIN/MAX hoặc pick một dòng. Nếu model metadata cần một technical attribute ngoài danh sách v1, ghi lý do phụ thuộc và để owner đánh giá bề mặt thực tế; không tự cắt mapping.

### 7.4 Sáu tiêu chí nghiệm thu của bộ sản phẩm M17

Phiếu ở mục 7.3, bảng bề mặt, mapping và oracle tạo thành một sản phẩm đầu-cuối: từ chọn nguồn đến giải thích nhóm, rồi giữ cổng bàn giao thực tế. Các tiêu chí sau chỉ có Then cho đúng phạm vi bằng chứng; PASS một ô không tự nâng cả sản phẩm thành đã phát hành.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận bắt buộc |
|---|---|---|
| Raw S17 có 15 fact, M17 chốt 0L/POSTED/tháng 11 và hai company | Áp scope, giữ đủ bảy trường khóa và so expected độc lập | F01–F10, 10 khóa; năm dòng ngoài phạm vi được giải trình; missing/extra/changed/duplicate bằng 0 |
| Bề mặt v1 cùng U_ALL | Tính Company/Currency rồi bỏ Company mà không đổi audience | 4 nhóm thành 2 nhóm; VND2050000/Cost1310000 và USD17000/Cost13300 minor; tỷ lệ được tính lại từ tổng, không cộng tỷ lệ con |
| Customer master có bốn khóa duy nhất, C01 ở hai company | Drill theo SalesRegion với mapping đầy đủ | 6 nhóm; F01–F04 NORTH, F07 SOUTH; tổng khớp nhưng vùng sai vẫn HOLD hợp đồng có drill vùng |
| F04 bằng 0 và F10 thiếu master theo policy v1 | So khóa trước/sau enrichment, đọc cả ca không suppression | Hai dòng vẫn tồn tại; F10 giữ cờ, nhóm có ItemCount1 và MarginPct NULL; consumer bắt buộc vùng đầy đủ phải HOLD enrichment |
| U_VN10 được đề bài cho phép chỉ VN10 | Thu hẹp expected trước grouping, so riêng tập mong muốn | 6 fact; VND1300000/USD12000 revenue minor; U_ALL bỏ Company không tương đương và thừa 4 key so desired policy |
| Oracle đạt nhưng chưa có metadata runtime, mapping quyền và readback consumer thật | Phân loại phần đã/chưa chứng minh của phiếu | PASS tính toán và desired-policy simulation riêng; phát hành HOLD, không điền giả Deployed hoặc khẳng định đã kiểm DAC |

Các nhánh ngoại lệ ở trên giữ nguyên dữ kiện S17: lỗi source cut, master trùng hoặc dependency chưa rõ phải quay lại đúng owner, không lấy việc cắt field hay chuyển audience để làm kết quả xanh. Khi điều kiện được xác nhận lại, lưu phiếu mới có liên kết với phiếu cũ thay vì xóa dấu vết HOLD.

## Lỗi thường gặp và cách sửa

| Cách làm | Hậu quả trong tình huống | Cách xử lý đúng phạm vi |
|---|---|---|
| Chọn mọi số làm measure | Quantity, mã định danh hoặc tỷ lệ bị tổng hợp sai | Viết phiếu measure với đơn vị, grain gốc và aggregation |
| Bỏ Currency vì chỉ muốn một total | Cộng VND với minor USD thành số không có ý nghĩa | Giữ currency trong kiểm; nhu cầu tiền chung có conversion contract |
| Đổi dấu mọi khoản Có dù nguồn đã signed | F03 bị đảo hai lần, tăng Revenue VND thêm 400000 | Xác nhận source sign semantics và so từng payload |
| Cộng MarginPct công ty | VND ra 73.846154% thay vì khoảng 36.097561% | Tính từ Revenue/Cost tổng ở ô hiện tại |
| Chỉ so tổng, không so khóa | Mất F04 hoặc F10 vẫn có thể giữ tổng tiền | Kiểm key/payload, ItemCount và zero rows riêng |
| Map customer chỉ bằng C01 | Có thể gán NORTH thành SOUTH nhưng count và tổng vẫn đúng | Giữ namespace đầy đủ, kiểm region từng fact |
| Chữa master trùng bằng chọn một dòng | Che mâu thuẫn, phân nhóm tùy thứ tự | HOLD key cấu trúc và đưa owner nguồn xử lý |
| Bỏ Company khỏi Rows để “giới hạn quyền” | U_ALL vẫn chứa cả hai company dưới mỗi currency | Rà desired row scope và bằng chứng quyền consumer riêng |
| Xem restricted Revenue như filter toàn model | Cost/Count còn khác tập, tỷ suất không cùng mẫu số | Ghi restriction từng measure và thử toàn bộ tổ hợp |
| Thấy Save hoặc preview tốt là báo đã phát hành | Consumer có thể dùng runtime khác hoặc chưa được cấp quyền | Liên kết design/runtime/version và đúng đường đọc |
| Tắt dòng NULL/0 để dashboard sạch | Che F10 và đổi số item, chất lượng không tự được sửa | Duy trì ca không suppression cùng danh sách ngoại lệ |
| Bỏ khóa kỹ thuật để ép allowlist hiển thị | Association mất mapping hoặc không thể chứng minh đúng member | Giữ dependency bắt buộc, đánh giá bề mặt/đường truy cập thực tế |

## Bài thực hành

Mỗi bài là một ca độc lập, không cộng dồn sửa đổi của bài trước. Chỉ tính trên giấy hoặc chạy mã tổng hợp trong bộ nhớ. Đầu ra là hồ sơ/phiếu kiểm, không phải hành động trên một tenant.

### Bài 1. Chọn bề mặt v1

**Đầu vào:** Hợp đồng M17; consumer chỉ cần Company/Currency và drill theo khách/vùng. Nguồn có thêm Product, Quantity/Unit, document/item và load attempt. Revenue/Cost lưu minor units theo fixture.

**Yêu cầu đầu ra:** Phiếu gồm năm measure, sáu chiều hợp đồng, nhóm chưa chọn và lý do. Ghi riêng ít nhất ba loại evidence chưa có trước khi phát hành thật; nêu cách xử lý nếu editor buộc giữ key association. Đừng gọi việc bỏ field là quyền bảo mật.

### Bài 2. Tính tổng và tỷ lệ sau đổi layout

**Đầu vào:** Bốn dòng Company/Currency ở mục 4.1, audience vẫn U_ALL. Người dùng bỏ Company và đề xuất cộng MarginPct của hai company.

**Yêu cầu đầu ra:** Hai dòng Currency với Revenue, Cost, Margin, ItemCount, MarginPct; thêm phép tính chứng minh tỷ lệ VND không cộng được. Giải thích vì sao không tạo một dòng tổng tiền chung VND+USD.

### Bài 3. Count và tiền đúng nhưng vùng sai

**Đầu vào:** Candidate giữ đủ 10 key, amount/cost/currency không đổi. Vì map customer thiếu company, F01–F04 nhận SalesRegion=SOUTH. Các dòng khác giữ nguyên.

**Yêu cầu đầu ra:** Báo missing/extra/changed, các tổng currency, số dòng có payload sai, tác động vùng NORTH/SOUTH theo VND. Kết luận cho phép phân tích Company/Currency và cho toàn sản phẩm có drill vùng, không chỉ nói “số tiền đã khớp”.

### Bài 4. Dòng 0 và nhóm chưa có master

**Đầu vào:** Hai ca độc lập. A chỉ bỏ F04. B chỉ bỏ F10 vì consumer không hiển thị nhóm customer chưa có chủ. Không đổi các dòng khác.

**Yêu cầu đầu ra:** Cho mỗi ca, nêu số key còn lại, key thiếu, ItemCount nhóm bị ảnh hưởng và Revenue/Cost currency có đổi không. Với B, ghi riêng kỳ vọng MarginPct của nhóm F10 trước khi bỏ và lý do 0% không tương đương NULL.

### Bài 5. Layout không phải authorization

**Đầu vào:** Persona U_VN10 theo hợp đồng chỉ được F01–F06. Candidate lấy đủ F01–F10 rồi bỏ Company khỏi axes, báo VND2050000/USD17000 minor.

**Yêu cầu đầu ra:** Expected tiền và count U_VN10, số key ngoài tập được phép theo mô phỏng và chênh lệch Revenue từng currency. Viết kết luận không khẳng định đã phát hiện lỗ hổng SAP thật; liệt kê bằng chứng cần thu để kiểm quyền thật một cách được phép.

### Bài 6. Thiết kế hai ca kiểm mới

**Đầu vào:** (a) Candidate đổi Cost F01 tăng 100 và Cost F02 giảm 100 minor. (b) Contract vẫn M17 nhưng context ghi source cut S16. Các trường hợp độc lập.

**Yêu cầu đầu ra:** Với (a), dự đoán tác động detail và group Company/Currency, viết cổng bắt lỗi mà tổng không thấy. Với (b), giải thích vì sao không chạy so equality rồi kết luận nguồn sai, ghi quyết định và dữ kiện cần bổ sung. Kèm một tiêu chí nghiệm thu tách PASS fixture khỏi phát hành model thật.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Measures: Revenue, Cost, Margin, MarginPct, ItemCount. Dimensions theo hợp đồng: Company, Month, Currency, SoldToCustomer, SalesRegion, CustomerState. Product/Category và Quantity/Unit chưa có câu hỏi/aggregation contract v1; document/item và load attempt thuộc hồ sơ truy vết hoặc đường chi tiết được phép, không mặc định đưa lên bảng tổng. Runtime metadata, phiên bản đang được consumer dùng, quyền/mapping và readback audience thật đều chưa có. Field cần association không bị cắt khỏi mapping để ép danh sách lý tưởng; ghi dependency và bề mặt thực tế để đánh giá. Việc bỏ field không chứng minh column-level security.

**Bài 2.** VND Revenue 2050000, Cost 1310000, Margin 740000, ItemCount 6, MarginPct≈36.097561%. USD 17000/13300/3700, count 4, tỷ lệ≈21.764706%. VND cộng hai tỷ lệ là ≈73.846154%, không đúng vì mẫu số khác nhau. Không có đơn vị cho 2050000 VND cộng 17000 minor USD; cần conversion contract nếu muốn tiền báo cáo chung.

**Bài 3.** Missing 0, extra 0, changed 4: F01–F04. Tổng VND 2050000, Cost 1310000; USD 17000, Cost 13300 đều không đổi. NORTH mất Revenue 1300000/Cost 860000/count 4; SOUTH nhận thêm cùng lượng đó. Toàn bộ vùng SOUTH có VND 1800000/Cost 1160000/count 5 thay vì VND 500000/Cost 300000/count 1. Company/Currency riêng có thể vẫn khớp số nhưng không đủ nghiệm thu hợp đồng bao gồm drill vùng; giữ HOLD sản phẩm và sửa mapping có căn cứ.

**Bài 4.** A có 9 key, thiếu F04, VN10/VND ItemCount còn 3 thay vì 4; tiền VND và USD không đổi. B cũng 9 key, thiếu F10, VN20/USD count còn 1 thay vì 2; hai tổng tiền không đổi. Nhóm riêng F10 có Revenue 0/Cost 0/Margin 0/count 1 và MarginPct=NULL theo hợp đồng. Gán 0% khẳng định một tỷ lệ xác định mà không có mẫu số hợp lệ; không thay NULL bằng 0 chỉ để làm bảng đẹp.

**Bài 5.** Expected U_VN10: 6 fact; VND Revenue 1300000/Cost 860000/Margin 440000/count 4; USD 12000/9800/2200/count 2. Candidate thừa 4 key F07–F10, cao Revenue 750000 VND và 5000 minor USD. Kết luận mô phỏng sai desired policy; chưa có bằng chứng quyền SAP thật bị sai. Cần đúng danh tính/role cho phép, mapping DAC/lineage/version có hiệu lực và readback đúng consumer, cùng expected nằm trong audience được duyệt; không mở rộng quyền hoặc thử truy cập ngoài phạm vi.

**Bài 6.** (a) Hai payload sai, totals Company/Currency và MarginPct giữ nguyên vì hai thay đổi Cost bù nhau ở VN10/VND. Cổng so payload theo key bắt F01/F02; count và tổng không đủ. (b) Context S16 không cùng S17, cổng context chặn trước equality; ghi UNKNOWN/HOLD và yêu cầu bằng chứng source/dimension/model/readback cùng cut. Một tiêu chí hợp lệ: với M17/S17 và audience được chốt, khi key/payload/đơn vị/tổng/ratio khớp expected thì PASS fixture riêng; chỉ phát hành sau khi có thêm metadata runtime, consumer rights và cổng chất lượng theo đúng quyền/phạm vi.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở gợi ý. Các câu kiểm lý do thiết kế và giới hạn bằng chứng, không thay sáu bài thực hành có số liệu ở trên.

1. Vì sao một fact đã đối soát vẫn chưa đủ để quyết định chọn toàn bộ cột của nó vào analytic model?
2. Nếu nguồn của model là một analytic model khác, vì sao không được xem nguồn ấy như fact trần chưa có ngữ cảnh?
3. Editor buộc giữ một attribute dùng cho association, trong khi phiếu v1 ghi không hiển thị nó. Cần giải quyết khác biệt này thế nào trước khi cam kết bề mặt và bảo vệ dữ liệu?
4. Khi chỉ Revenue được restricted còn Cost và ItemCount chưa được hạn chế tương ứng, MarginPct có thể đang trả lời sai câu hỏi nào?
5. Oracle báo changed=0. Vì sao vẫn không được chứng nhận mọi field raw, toàn bộ ngày chi tiết và quyền thật đều đúng?
6. Một nhóm biến mất sau bật zero suppression nhưng tổng tiền không đổi. Cần phân biệt hai khả năng gì, và bằng chứng nào giúp phân biệt?
7. Người thiết kế đã Save và có ảnh preview đúng. Điều gì còn phải nối trước khi dùng ảnh đó để quyết định cho consumer thật?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Đối soát fact chứng minh tập nguồn theo hợp đồng nguồn, không xác định câu hỏi tiêu thụ, tập measure/chiều và quy tắc tổng hợp. Quantity khác unit, attempt và tỷ lệ không tự thành số cộng được; chọn thêm field tạo thêm trách nhiệm và ca kiểm cho sản phẩm.

**Câu 2.** Nguồn model có thể mang theo measure, association, variable, global filter, DAC và dependency. Phải xem phần kế thừa có hiệu lực cùng giá trị biến và phạm vi, nếu không có thể lọc hai lần hoặc dùng expected cho một tập rộng hơn nguồn thật. Tái sử dụng không xóa ngữ cảnh đã có.

**Câu 3.** Giữ mapping/dependency bắt buộc, ghi khác biệt giữa danh sách hợp đồng lý tưởng và bề mặt kỹ thuật thực tế để owner đánh giá. Không cắt key để ép giao diện giống phiếu và không hứa field selection là column-level security; cần kiểm đường consumer/quyền phù hợp trước phát hành.

**Câu 4.** Tử và mẫu có thể không còn cùng tập dòng: doanh thu của một phần sản phẩm bị đem trừ/so với giá vốn toàn tập. Phải ghi restriction riêng của mỗi measure và xác nhận câu hỏi nghiệp vụ; không coi restricted measure như global filter hoặc quyền mức dòng.

**Câu 5.** Equality chỉ phủ payload v1 đã khai báo và các khóa duy nhất sau cổng context. Product, Quantity và ngày chi tiết trong tháng không thuộc payload ấy; oracle không đọc runtime/DAC. Changed=0 cũng không phải kết quả so hoàn tất khi uniqueness hoặc context bị chặn trước đó.

**Câu 6.** Phân biệt nhóm chỉ bị ẩn ở trình bày với fact thật đã mất khỏi output. Giữ query shape/filter/audience/cut, quan sát ca không suppression và đối chiếu khóa/ItemCount; dòng F10 không có tiền vẫn là một item và một ngoại lệ chủ cần truy vết.

**Câu 7.** Cần nối bản design được duyệt với runtime có hiệu lực, source/dimension cut, technical ID model, giá trị biến/filter, audience và readback của đúng consumer được phép. Save/preview riêng chưa chứng minh consumer dùng cùng phiên bản hay quyền; thiếu bằng chứng thì UNKNOWN/HOLD, không tự deploy hoặc đổi role để thử.

</details>

## Checklist nghiệm thu

Một hồ sơ có thể được người khác kiểm lại cần có đủ các dấu kiểm theo đúng phạm vi; dấu chưa kiểm không được mặc định thành đạt.

- [ ] Câu hỏi M17, điều không thuộc v1, source/dimension cut S17 và audience được chốt; thông tin chưa có được ghi UNKNOWN.
- [ ] Fact giữ grain bảy khóa và 15 raw/10 selected/5 ngoài phạm vi; ledger/status/ngày biên được giải trình, không sửa dữ liệu nguồn để khớp model.
- [ ] Phiếu có đúng năm measure và sáu chiều hợp đồng; Product/Category, Quantity/Unit và attempt có lý do chưa chọn, không cắt khóa truy vết.
- [ ] Dependency association buộc giữ và bề mặt thực tế được ghi rõ; field selection không được dùng làm bằng chứng bảo mật cột.
- [ ] Revenue/Cost/Margin giữ dấu, binding Currency và major/minor đúng; VND và USD không bị cộng trước conversion contract riêng.
- [ ] MarginPct là tỷ lệ của tổng tại ô, Revenue=0 trả NULL theo policy; restriction và population của từng measure được kiểm cùng nghĩa.
- [ ] Company/Currency có 4 nhóm và Currency có 2 nhóm; ItemCount10 khác số ô; các tổng VND/USD khớp expected độc lập.
- [ ] Mapping customer đủ namespace, master duy nhất và drill có 6 nhóm; F04/F10 còn key, F10 có cờ thiếu master và owner/policy riêng.
- [ ] So hai phía khóa/payload v1, có ca mất dòng 0 và sai payload bù tổng; giới hạn field không được oracle phủ được ghi tường minh.
- [ ] U_VN10 có expected riêng 6 fact, U_NONE rỗng theo fixture; layout/filter/restricted measure không thay cơ chế quyền thật.
- [ ] Query shape, filter/variable, totals và suppression được lưu cùng quan sát; thay nguồn/cut/hợp đồng cần expected và hồ sơ mới.
- [ ] Phiếu nêu owner và điều kiện kiểm lại, tách PASS fixture khỏi runtime/consumer/phát hành; không có dữ liệu thật, secrets hoặc tuyên bố đã tạo/deploy SAP.

## Ghi nhớ khi bàn giao

Không cần mở rộng model để chứng tỏ hoàn thành. Một lớp phân tích nhỏ, có số đo đúng và hợp đồng rõ, hữu ích hơn một model nhiều field nhưng không ai biết tổng đang nói về tập chứng từ nào. Trong bài này, kết quả mô phỏng đủ để bàn giao thiết kế M17; nó không tự mở cổng SAP runtime hay công bố cho consumer thật.

## Tài liệu tham khảo

Các nguồn chính thức SAP dưới đây được mở và đối chiếu ngày **17/12/2026**. Kiểm tra lại release, loại space và đường consumer trước khi áp dụng thật. Schema lab, persona, quyền mong muốn, fixture, công thức kiểm soát và các nhãn PASS/HOLD là thiết kế của bài, không phải dữ liệu kiểm thử chuẩn hay cơ chế bảo vệ do SAP cung cấp sẵn.

1. [Creating an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/creating-an-analytic-model-e5fbe9e.md): lớp model, nguồn, selection/dependency, standard space và vòng đời.
2. [Add a Fact to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-fact-to-an-analytic-model-27075ee.md): kế thừa semantic/aggregation, cặp currency/unit và nguồn analytic model khác.
3. [Create a Measure in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-measure-in-an-analytic-model-e4cc3e8.md): các loại measure và vai trò.
4. [Add a Dimension to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-dimension-to-an-analytic-model-4caf098.md): chọn dimension/attribute và điều chỉnh tên.
5. [Dimensions in the Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/dimensions-in-the-analytic-model-b05ddf4.md): dimension, text/hierarchy associations và vai trò/alias.
6. [Create a Global Filter in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-global-filter-in-an-analytic-model-e9924dc.md): filter tĩnh cho phạm vi toàn model.
7. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): layout, filter/variable, totals và zero suppression khi thu bằng chứng.
8. [Apply a Data Access Control to an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/apply-a-data-access-control-to-an-analytic-model-8d8e2f9.md): mapping tiêu chí và nhận diện nguồn quyền trực tiếp/qua lineage.
9. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time và runtime.
