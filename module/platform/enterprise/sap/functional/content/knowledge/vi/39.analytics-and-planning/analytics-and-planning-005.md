# Cấu hình story, filter, input control và drill theo đơn vị tổ chức, sản phẩm hoặc dự án

## 1. Mục tiêu và bối cảnh nghiệp vụ

Một dashboard có nhiều biểu đồ chưa chắc đã giúp người dùng ra quyết định đúng. Nếu biểu đồ doanh thu áp dụng filter **company code**, bảng chi phí lại sử dụng **plant** mà không có ánh xạ rõ ràng, còn KPI lợi nhuận giữ dữ liệu toàn công ty, ba thành phần có thể hiển thị các con số hoàn toàn khác nhau nhưng trông như cùng một báo cáo. Tương tự, kéo một danh mục sản phẩm vào trục biểu đồ chưa có nghĩa là người xem có thể drill đúng xuống dự án; hiệu quả còn phụ thuộc mô hình dữ liệu, phân cấp và phạm vi tương tác được thiết lập.

Bài học thuộc chương **Phân tích và kế hoạch** của module `SAP_FUNCTIONAL`, tập trung thiết kế và kiểm chứng **story** trong **SAP Analytics Cloud (SAC)**, kết nối dữ liệu từ SAP S/4HANA hoặc nguồn đã được kiểm soát. Bài không giới hạn trong thao tác giao diện: người học cần hiểu cách phân hệ FI/CO, bán hàng, sản xuất, logistics và dữ liệu chủ cung cấp số liệu để báo cáo đúng ở các chiều **đơn vị tổ chức, sản phẩm, dự án**. Sau bài học, người học có thể:

1. Chuẩn bị model với đúng **grain, dimension, hierarchy, measure, currency, period và version**.
2. Tạo story gồm KPI cards, biểu đồ, bảng chi tiết; cấu hình **story-level, page-level, widget-level filters** theo mục tiêu người dùng.
3. Thiết kế **input control** để người xem chọn organization, product và project mà không vô tình phá vỡ filter bắt buộc.
4. Phân biệt **hierarchy drill**, **drill across dimensions** và **linked analysis/cross-filtering**, kiểm soát cách chúng tác động đến các widget.
5. Kiểm chứng phép cộng, phép tính tỷ suất, dữ liệu nguồn, refresh, phân quyền và sai lệch do mapping giữa các phân hệ.
6. Ghi test evidence và nghiệm thu một story có thể sử dụng an toàn để xem Actual hoặc lập kế hoạch theo version khi được phân quyền.

Các tên chức năng và ví dụ trong bài dựa trên những khái niệm phổ biến của SAC. **Tên menu, vị trí lệnh, trải nghiệm optimized story, tính năng drill/linked analysis, mô hình live/import và quyền sử dụng có thể khác theo release, loại chart và thiết lập tenant.** Không xem các mã model, dimension, story hay số liệu ở đây là những đối tượng SAP chuẩn. Chúng là dữ kiện mô phỏng để học kiểm chứng; khi vận hành cần đối chiếu cấu hình được cấp quyền và hướng dẫn của doanh nghiệp.

## 2. Hiểu đúng các lớp tương tác trong story

### 2.1. Story, model, widget, dimension và measure

| Khái niệm | Vai trò | Ví dụ trong bài |
|---|---|---|
| **Model** | Định nghĩa nguồn dữ liệu, grain, dimensions, measures, tính toán, thời gian, currency, quyền | `M_SALES_PROFIT_11` |
| **Story** | Giao diện trình bày nhiều trang, KPI, chart, table và bộ lọc | `ST_PROFIT_BY_ORG_PRODUCT_PROJECT` |
| **Page** | Nhóm visual theo mục đích | `P1_TONG_QUAN`, `P2_CHI_TIET` |
| **Widget / chart / table** | Đối tượng hiển thị dữ liệu theo context được áp dụng | Bar chart doanh thu, table chi tiết dự án |
| **Dimension** | Chiều phân tích, thường là mã và thuộc tính | `Org`, `Product`, `Project`, `Date`, `Version` |
| **Hierarchy** | Cấu trúc cha–con có quan hệ nghiệp vụ hợp lệ trong một dimension | `Region → Org` nếu master data xác lập |
| **Measure** | Số lượng/giá trị có phép tổng hợp cụ thể | `Quantity_EA`, `Revenue_VND`, `COGS_VND`, `Profit_VND` |
| **Calculated measure** | Công thức tạo từ measure khác | `Gross_Margin_% = Profit / Revenue` |
| **Input control** | Điều khiển cho người xem chọn/loại thành viên của một dimension hoặc measure được hỗ trợ | Chọn `Org = O-HN` |
| **Linked analysis** | Truyền selection/filter từ một widget sang widget liên kết theo phạm vi đã cấu hình | Chọn cột `P-A` để lọc table khác |

**Input control dùng để chọn giá trị lọc** không đồng nghĩa với **planning input để nhập số kế hoạch**. Một story analytical có thể cho người dùng đổi tổ chức/dự án bằng input control mà **không có quyền ghi hoặc thay đổi bất kỳ bút toán nào** trong SAP. Ngược lại, trong planning model có thể tồn tại data entry, version publishing, data locks và workflow riêng; không suy ra người xem được sửa kế hoạch chỉ vì họ thay đổi bộ lọc.

### 2.2. Ba cấp filter và một lớp bảo mật

| Lớp | Phạm vi mong đợi | Ví dụ | Cảnh báo |
|---|---|---|---|
| **Story filter** | Áp dụng tới các widget/model tương thích trong phạm vi story được thiết kế | `Period = 2026-11`, `Version = ACT` | Một widget nguồn/model khác có thể không nhận filter nếu không được liên kết/ánh xạ |
| **Page filter** | Tác động tới các widget tương thích trên một page | Page chi tiết chỉ xem `Product = P-A` | Page khác không nhất thiết cùng scope |
| **Widget filter** | Chỉ điều chỉnh một chart/table | Chart tồn kho chỉ hiển thị top products | Có thể khiến tổng chart không bằng KPI toàn story |
| **Data access control / authorization** | Giới hạn dữ liệu người dùng **được phép thấy ở nguồn/model**, không phải tùy chọn hiển thị | Nhân viên chỉ được xem `O-HN` | Xóa filter không được dùng để vượt phân quyền; cần kiểm cả export và drill |

Trong các hệ thống có nhiều model/datasource, cần xác định **filter có được propagate sang tất cả widget không**; không tự giả định tên dimension `Org` ở hai model luôn được tự động ghép đúng. Bảo mật phải nằm ở lớp ủy quyền được hỗ trợ (SAC model/data access control, quyền dữ liệu nguồn của live connection), không dựa vào một story filter dễ sửa.

## 3. Thiết kế mô hình dữ liệu trước khi tạo story

### 3.1. Chọn grain và khóa nguồn nhất quán

Mô hình thực hành sử dụng **một dòng dữ liệu tổng hợp cho mỗi tổ hợp**:

```text
FiscalPeriod × Version × Org × Product × Project × Currency

FiscalPeriod = 2026-11
Version      = ACT (Actual)
Currency     = VND
Org          = O-HN hoặc O-HCM
Product      = P-A hoặc P-B
Project      = PRJ-01 hoặc PRJ-02
```

Các measure `Revenue`, `COGS`, `Quantity` của mỗi dòng được giả định **đã đối chiếu tại cùng grain**. Đây là điều kiện quan trọng khi lấy số từ nhiều phân hệ. Ví dụ doanh thu đến từ SD billing/FI và chi phí từ FI/CO; một invoice line có thể gắn nhiều accounting lines. Nếu join thẳng theo invoice header mà không chuẩn hóa grain, **doanh thu dễ bị nhân đôi**. Cần xây dựng data model có khóa giao dịch và allocation rule hợp lệ trước khi aggregate, sau đó kiểm tổng nguồn theo company code/period.

Không có `Project` trên mọi giao dịch thực tế: chi phí chung hoặc giao dịch không gắn dự án phải được ánh xạ vào **thành viên rõ ràng như `NO_PROJECT`** hoặc phân bổ theo chính sách, không tự gán vào `PRJ-01`. Trong bộ case bên dưới, cả tám dòng đều có dự án xác định; không suy kết quả này đúng cho mọi hoạt động của doanh nghiệp.

### 3.2. Định nghĩa dimension và thuộc tính

| Dimension | Mã minh họa | Ý nghĩa / quy tắc |
|---|---|---|
| `Org` | `O-HN`, `O-HCM` | Đơn vị tổ chức báo cáo; không mặc định là company code, plant hoặc sales organization |
| `Product` | `P-A`, `P-B` | Product ID chuẩn, có thể ánh xạ từ material master/nhóm sản phẩm theo mô hình |
| `Project` | `PRJ-01`, `PRJ-02` | Dự án/kênh công việc phân tích, phải có phương pháp gán từ chứng từ hoặc allocation |
| `FiscalPeriod` | `2026-11` | Kỳ tài chính, dùng cùng định nghĩa YTD/periodic ở các báo cáo |
| `Version` | `ACT` | Actual; nếu dùng planning thì có thêm version khác nhưng không trộn |
| `Currency` | `VND` | Tất cả measure tiền đã được quy về VND đúng cách |

**Hierarchy không được bịa từ trật tự sắp xếp trên biểu đồ.** Với đơn vị tổ chức, có thể có `Region → Org` nếu master data phê duyệt quan hệ đó. Tuy nhiên, **`Org → Product → Project` không phải một hierarchy cha–con nội tại**: một sản phẩm có thể xuất hiện ở nhiều tổ chức và dự án. Phân tích liên tiếp theo ba chiều đó là **drill qua các dimension/cross-dimensional analysis** hoặc thay đổi cấu hình dimensions của chart, không phải hierarchy master data bắt buộc.

### 3.3. Measures và phép tổng hợp đúng

| Measure | Đơn vị | Phép tổng hợp | Ý nghĩa |
|---|---|---|---|
| `Quantity_EA` | EA | `SUM` | Số lượng sản phẩm đã thống nhất UoM |
| `Revenue_VND` | VND | `SUM` | Doanh thu thuần theo chính sách báo cáo |
| `COGS_VND` | VND | `SUM` | Giá vốn/chi phí gắn cùng grain |
| `Profit_VND` | VND | `SUM(Revenue) − SUM(COGS)` | Lãi gộp theo phạm vi báo cáo |
| `GrossMargin_Pct` | % | `(SUM(Revenue) − SUM(COGS)) / SUM(Revenue) × 100%` | **Tỷ lệ tính lại từ tổng**, không cộng hoặc bình quân đơn giản các tỷ lệ dòng |

Khi doanh thu bằng 0, tỷ lệ cần có quy ước **blank/not applicable** hoặc xử lý ngoại lệ được duyệt; không chia cho 0 hoặc tự đặt `100%`. Currency conversion, quy tắc dấu doanh thu/chi phí, discount, credit memo và hàng trả phải thống nhất với FI/SD/CO. Không tính `Profit` của một chart bằng revenue đã filter nhưng cost của chart khác chưa nhận filter.

## 4. Dữ liệu bài tập và số đối chiếu chuẩn

### 4.1. Bộ dữ liệu Actual P11/2026

Giả định doanh nghiệp đã khóa dữ liệu nguồn **tháng 11/2026**, version `ACT`, currency `VND`. Các cột **Revenue** và **COGS** dưới đây dùng đơn vị **triệu VND** để dễ đọc, `Quantity` là **EA**. Không có giao dịch ngoài tám dòng; không có credit memo hoặc khoản chi phí chưa phân bổ. Tỷ lệ lợi nhuận gộp chỉ tính từ revenue và COGS trong phạm vi này, không phải lợi nhuận sau thuế.

| Row | Org | Product | Project | Quantity (EA) | Revenue (triệu VND) | COGS (triệu VND) | Profit (triệu VND) |
|---|---|---|---|---:|---:|---:|---:|
| R01 | `O-HN` | `P-A` | `PRJ-01` | 100 | 200 | 120 | 80 |
| R02 | `O-HN` | `P-A` | `PRJ-02` | 40 | 80 | 52 | 28 |
| R03 | `O-HN` | `P-B` | `PRJ-01` | 50 | 150 | 105 | 45 |
| R04 | `O-HN` | `P-B` | `PRJ-02` | 30 | 90 | 66 | 24 |
| R05 | `O-HCM` | `P-A` | `PRJ-01` | 60 | 120 | 78 | 42 |
| R06 | `O-HCM` | `P-A` | `PRJ-02` | 80 | 160 | 104 | 56 |
| R07 | `O-HCM` | `P-B` | `PRJ-01` | 20 | 60 | 42 | 18 |
| R08 | `O-HCM` | `P-B` | `PRJ-02` | 40 | 120 | 90 | 30 |
| **Tổng** | | | | **420** | **980** | **657** | **323** |

Kiểm số tổng:

```text
Revenue total  = 200 + 80 + 150 + 90 + 120 + 160 + 60 + 120
               = 980 triệu VND
COGS total     = 120 + 52 + 105 + 66 + 78 + 104 + 42 + 90
               = 657 triệu VND
Profit total   = 980 - 657 = 323 triệu VND
Quantity total = 100 + 40 + 50 + 30 + 60 + 80 + 20 + 40 = 420 EA
Gross margin   = 323 / 980 × 100% ≈ 32,96%
```

Nếu nhập `Revenue` trong model với đơn vị **VND thay vì triệu VND**, phải nhân số trong bảng với **1.000.000**. Không được để một widget hiểu giá trị `200` là `200 VND` còn widget khác ghi `200 triệu VND`. Kiểm scale factor và formatting ở tầng model/chart.

### 4.2. Tổng hợp theo từng dimension

| Nhóm | Quantity (EA) | Revenue (triệu VND) | COGS (triệu VND) | Profit (triệu VND) | Gross margin |
|---|---:|---:|---:|---:|---:|
| Org `O-HN` | **220** | **520** | **343** | **177** | **34,04%** |
| Org `O-HCM` | **200** | **460** | **314** | **146** | **31,74%** |
| Product `P-A` | **280** | **560** | **354** | **206** | **36,79%** |
| Product `P-B` | **140** | **420** | **303** | **117** | **27,86%** |
| Project `PRJ-01` | **230** | **530** | **345** | **185** | **34,91%** |
| Project `PRJ-02` | **190** | **450** | **312** | **138** | **30,67%** |

**Cách đọc bảng:** mỗi cặp hàng trong một nhóm đều cộng về **980 revenue, 657 COGS, 323 profit, 420 EA**. Không cộng **cả sáu hàng** với nhau, vì đó là **ba lần nhìn cùng một tập dữ liệu qua các dimensions khác nhau**. Lãi gộp của `P-A` là `206/560 ≈ 36,79%`, không phải bình quân cộng các tỷ lệ của `O-HN` và `O-HCM`.

### 4.3. Bảng đối chiếu tình huống lọc

| Điều kiện lọc | Dòng được chọn | Revenue | COGS | Profit | Gross margin |
|---|---|---:|---:|---:|---:|
| Không lọc Org/Product/Project | R01–R08 | 980 | 657 | 323 | 32,96% |
| `Org = O-HN` | R01–R04 | **520** | **343** | **177** | 34,04% |
| `Org = O-HCM` | R05–R08 | **460** | **314** | **146** | 31,74% |
| `Product = P-A` | R01, R02, R05, R06 | **560** | **354** | **206** | 36,79% |
| `Project = PRJ-02` | R02, R04, R06, R08 | **450** | **312** | **138** | 30,67% |
| `Org = O-HN` **AND** `Product = P-A` | R01, R02 | **280** | **172** | **108** | **38,57%** |
| `Org = O-HCM` **AND** `Product = P-B` | R07, R08 | **180** | **132** | **48** | **26,67%** |

Trong cùng một dimension, chọn nhiều giá trị thường mang nghĩa thành viên **OR** (ví dụ `O-HN` hoặc `O-HCM`); chọn điều kiện trên hai dimensions khác nhau mang nghĩa **AND**. Tuy nhiên, khi có include/exclude, measure filters, cascading input controls hoặc filter tương tác nhiều lớp, phải xem **effective filter context** cuối cùng thay vì áp quy tắc này một cách máy móc.

## 5. Tạo story và thiết kế trang theo câu hỏi nghiệp vụ

### 5.1. Kiến trúc story được đề xuất

| Thành phần | Cấu hình đề xuất | Mục tiêu |
|---|---|---|
| Story | `ST_PROFIT_BY_ORG_PRODUCT_PROJECT` dùng model `M_SALES_PROFIT_11` | Cùng nguồn đã đối chiếu |
| Page 1: Tổng quan | KPI `Revenue`, `COGS`, `Profit`, `Gross margin`; chart theo Org/Product | Ban giám đốc thấy tổng và phân bổ |
| Page 2: Chi tiết | Bảng `Org × Product × Project`, chart theo Project, drill/breadcrumb | Nhân sự phân tích có thể truy tới cấu phần |
| Story filters | `FiscalPeriod = 2026-11`, `Version = ACT`, `Currency = VND` | Giữ scope báo cáo nhất quán |
| Input control | Chọn Org, Product, Project với label và default rõ ràng | Cho người xem thay phạm vi phân tích |
| Widget drill/linked analysis | Điều khiển chart Org/Product tác động đến table khi được cấu hình | Đi từ tổng đến nguyên nhân |
| Footer metadata | Source snapshot, fiscal period, version, currency, đơn vị hiển thị, owner | Ngăn hiểu nhầm số liệu |

Không cần xây dựng một màn hình dày đặc chỉ vì SAC cho phép nhiều widget. Với số liệu tám dòng, một trang tổng quan và một trang chi tiết đủ để test. Sau khi vận hành, phân chia thêm page theo tổ chức/dự án nếu có nhu cầu, nhưng vẫn phải đồng nhất filter scopes.

### 5.2. Các bước cấu hình thực hành

1. **Kiểm model** `M_SALES_PROFIT_11`: đủ 8 records, dimensions, measures, currency, time, version và đúng định nghĩa profit/margin. Xem mẫu dữ liệu và kiểm tổng `980 / 657 / 323` trước khi thiết kế.
2. **Tạo story** và chọn đúng model/connection đã được phê duyệt. Xác định experience và loại datasource; ghi lại giới hạn tính năng nếu live/import hoặc chart loại khác nhau.
3. **Đặt story-level scope:** `FiscalPeriod = 2026-11`, `Version = ACT`, `Currency = VND` hoặc cơ chế cố định tương đương. Ghi rõ nếu người xem được phép đổi version; với báo cáo Actual chuẩn, không để reset tình cờ làm lẫn forecast.
4. **Tạo KPI cards:** revenue 980, COGS 657, profit 323 triệu VND, margin khoảng 32,96% khi chưa áp lọc Org/Product/Project. Cấu hình number formatting và chú thích `triệu VND`.
5. **Tạo chart theo Org**: Category `Org`, measure `Revenue`; kỳ vọng `O-HN 520`, `O-HCM 460`.
6. **Tạo chart theo Product**: Category `Product`, measures Revenue/COGS hoặc Profit; kỳ vọng `P-A Revenue 560`, `P-B Revenue 420`.
7. **Tạo bảng chi tiết**: Rows `Org`, `Product`, `Project`; measures Quantity, Revenue, COGS, Profit, Margin; cho phép expand/collapse nếu cấu trúc table hỗ trợ. Kiểm tổng trên table và label khác KPI nếu widget có filter riêng.
8. **Tạo input controls** cho Org, Product, Project; thiết lập default, kiểu chọn single/multiple, scope, sự phụ thuộc member selection nếu dùng; thử chọn `O-HN + P-A`.
9. **Cấu hình interaction/drill**: chọn một cột trên chart Org và kiểm bảng chi tiết nhận selection nếu đã bật linked analysis; thao tác drill theo hierarchies/dimensions phù hợp.
10. **Lưu và kiểm ở chế độ viewer**: không chỉ kiểm khi author/edit story, vì quyền hạn, bookmark/default input controls và quyền live datasource có thể khác.

## 6. Filter: xác định phạm vi trước khi đọc KPI

### 6.1. Dùng story, page và widget filters có chủ đích

Trong bài tập, `Period=2026-11`, `Version=ACT` và `Currency=VND` là **scope nền cố định**. Ba input controls của người xem là **dimensions phân tích động**. Điều này giúp tránh tình huống một người xem bấm reset để vô tình mở thêm P10 hoặc version Budget.

Một quy tắc thiết kế đề xuất:

- **Story-level:** thời gian, version, currency và các giới hạn nghiệp vụ bắt buộc chung.
- **Page-level:** một trang chi tiết có thể chỉ tập trung loại giao dịch, sản phẩm hoặc mục tiêu phân tích riêng, nhưng phải gắn nhãn rõ.
- **Widget-level:** top N, loại trừ null, hoặc phạm vi chart đặc thù; ghi chú nếu không còn đại diện cho tổng toàn story.
- **Security filter:** giới hạn dữ liệu theo quyền; phải thực hiện trong model/nguồn được hỗ trợ, không dựa trên story filter thông thường.

Ví dụ, nếu chart Product được cấu hình **top 1 theo revenue**, nó chỉ có `P-A = 560` trong khi KPI tổng vẫn `980`. Chênh `420` không nhất thiết là lỗi dữ liệu: chart chỉ hiển thị **tập con**. Tuy nhiên, nếu chart này bị trình bày là “Tổng doanh thu mọi sản phẩm”, đó là lỗi thiết kế/diễn giải và phải sửa nhãn hoặc lọc.

### 6.2. Filter context cần được ghi và kiểm

Khi một người dùng báo **“Sao tôi thấy 280 còn đồng nghiệp thấy 980?”**, phải ghi lại:

```text
Model: M_SALES_PROFIT_11
Story: ST_PROFIT_BY_ORG_PRODUCT_PROJECT
Period: 2026-11
Version: ACT
Currency: VND
Story input controls: Org=O-HN, Product=P-A, Project=ALL
Page filters: none
Widget filters: none
Linked chart selection: none
Access scope: quyền xem Org của người dùng
Expected revenue: 280 triệu VND
```

Thay đổi `Org=ALL`, `Product=ALL` nếu quyền cho phép sẽ đưa số lên **980 triệu** theo case. Nếu vẫn chỉ thấy 520 hoặc 460, cần kiểm scope phân quyền hoặc linked analysis giữ selection. Không mặc định `ALL` nghĩa là mọi dữ liệu trên toàn hệ thống; **ALL là toàn bộ members người dùng thực sự được phép truy cập trong context**.

### 6.3. Null, member ngoài phạm vi và time/version

Với dữ liệu thật có nhiều năm và dự án chưa gán, input controls phải cho phép nhận diện `NO_PROJECT` theo chính sách, không âm thầm bỏ dòng khỏi total. Một report có `Version=ACT` không được trộn với `Version=PLAN` nếu chưa có measure tách riêng; một story P11 không được cộng số **YTD** của cả P01–P11 nếu các giá trị được lưu theo YTD tại mỗi kỳ.

Khi sử dụng hierarchy filters, cần định nghĩa ý nghĩa chọn **node cha** (gồm toàn bộ descendants có quyền truy cập hay chỉ bản thân node) và hiệu lực hierarchy theo thời gian. Với dữ liệu tổ chức tái cơ cấu, cùng đơn vị có thể chuyển vùng trong kỳ mới; phải xác định hierarchy version/historical reporting policy trước khi so hai tháng.

## 7. Input controls: thiết kế trải nghiệm chọn Org, Product và Project

### 7.1. Ba input controls minh họa

| Control | Dimension | Kiểu chọn minh họa | Default | Kết quả mong đợi |
|---|---|---|---|---|
| `IC_ORG` | `Org` | Multi-select (có thể chọn 1 hoặc nhiều) | All authorized members | Khi chọn `O-HN`, KPI revenue 520 |
| `IC_PRODUCT` | `Product` | Multi-select | All available products | Khi chọn `P-A`, KPI revenue 560 |
| `IC_PROJECT` | `Project` | Multi-select | All available projects | Khi chọn `PRJ-02`, KPI revenue 450 |

Nếu user chọn đồng thời `O-HN` và `P-A`, revenue phải là **280**, không phải `520 + 560 = 1.080`. Đây là phép **giao tập dữ liệu** (AND giữa dimensions), không cộng hai chỉ tiêu của các bộ lọc khác nhau.

**Điểm phụ thuộc giữa input controls:** nếu một dự án chỉ hoạt động ở một đơn vị trên dữ liệu thật, member list của Project có thể được thiết kế để lọc theo Org (cascading) hoặc giữ toàn bộ danh mục, tùy khả năng và UX được chọn. Khi đổi Org, hãy quyết định **Project selection trước đó có được giữ, xóa hay tự thay đổi**. Nếu giữ một Project không tồn tại trong Org mới, dashboard có thể hiển thị rỗng; phải có thông điệp “Không có dữ liệu trong bộ lọc hiện tại” thay vì hiển thị zero như kết quả kinh doanh.

### 7.2. Kịch bản kiểm input control

| Thao tác | Context dự kiến | Revenue | Profit | Ý nghĩa |
|---|---|---:|---:|---|
| Mở story, Org/Product/Project = All | 8 rows | **980** | **323** | Tổng được phép xem |
| Chọn `Org=O-HN` | R01–R04 | **520** | **177** | Lọc một chiều |
| Giữ Org, chọn thêm `Product=P-A` | R01–R02 | **280** | **108** | Giao hai dimensions |
| Giữ hai filter, chọn `Project=PRJ-01` | R01 | **200** | **80** | Giao ba dimensions |
| Reset Project nhưng giữ Org/Product | R01–R02 | **280** | **108** | Khôi phục chỉ một control |
| Reset Org/Product/Project | 8 rows | **980** | **323** | Không reset kỳ/version cố định |

Kiểm **số tổng của cả KPI, chart và table** sau từng thao tác. Một widget không thay đổi khi input control đổi có thể là **filter scope không áp dụng, widget dùng model khác hoặc đã bị tách khỏi linked analysis**; không kết luận ngay dữ liệu nguồn sai.

### 7.3. Những câu hỏi UX cần chốt trước khi bàn giao

1. Có cho chọn **nhiều** Org/Product/Project không; nếu có thì hiển thị các selection ra sao?
2. Default là **All accessible** hay một giá trị do user chọn; bookmark/user preference có thể ghi đè default không?
3. Chọn Org có giới hạn danh sách Project hay Product không; membership được tính theo dữ liệu thực hay master data?
4. Trường hợp không có record phù hợp thì hiển thị **blank** hay **0**; business hiểu các trạng thái đó khác nhau thế nào?
5. Nút reset có xóa cả chart selection/drill state không, hay chỉ đặt lại input controls?
6. Khi export, screenshot hoặc share link, **filter context và quyền dữ liệu** có được giữ đúng không?

## 8. Drill theo hierarchy và drill qua các dimensions

### 8.1. Hierarchy drill trong một dimension

Ví dụ khác có master data **`Region → Org`** đã phê duyệt: `NORTH → O-HN`, `SOUTH → O-HCM`. Chart ban đầu theo Region cho ra `NORTH Revenue 520`, `SOUTH Revenue 460`. Khi drill từ `NORTH` xuống leaf `O-HN`, ta đang đi theo **quan hệ cha–con cùng hierarchy tổ chức**.

Một hierarchy thực tế có thể là `Group → Company Code → Plant → Profit Center` hoặc `Project Portfolio → Program → WBS`, nhưng chỉ dùng nếu dữ liệu master và cấu trúc đã được xác minh. **Không tự gộp company code, plant và project thành một hierarchy** chỉ vì chúng có thể được hiển thị theo các cấp trên một table.

### 8.2. Drill qua Org → Product → Project là phân tích đa chiều

Từ chart doanh thu theo Org, người dùng muốn biết doanh thu `O-HN=520` đến từ sản phẩm nào và sau đó dự án nào. Sử dụng **drill qua dimension hoặc bảng nhiều chiều** theo tính năng cho phép:

```text
Tổng Revenue                       980
  Chọn/giữ Org = O-HN             520
    Product P-A                   280
       Project PRJ-01             200
       Project PRJ-02              80
    Product P-B                   240
       Project PRJ-01             150
       Project PRJ-02              90
```

Các nhánh đúng: **`280 + 240 = 520`** cho Org `O-HN`, và **`200 + 80 = 280`** cho `P-A`. Không nói `O-HN` là **cha master-data** của `P-A` hay `P-B` vì sản phẩm có thể được bán ở cả `O-HCM`.

### 8.3. Drill không tự có nghĩa là filter toàn story

**Drill** thường đổi cấp/đường dẫn phân tích trên widget đang thao tác; **linked analysis** có thể truyền selection sang widget khác nếu được cấu hình và chart/model hỗ trợ. Phân biệt ba trường hợp:

| Tương tác | Hành vi kỳ vọng | Kiểm thử |
|---|---|---|
| Drill một chart từ Org xuống Product | Chart trình bày Product trong context đã chọn | Check breadcrumb và giá trị `O-HN/P-A=280`, `O-HN/P-B=240` |
| Chọn cột `O-HN` và bật linked analysis tới table | Table lọc về R01–R04 | Table còn 520 revenue; KPI khác đổi hay không theo cấu hình |
| Chọn Project trên input control | Các widget trong scope control được lọc | Với PRJ-02, tổng revenue trong scope là 450 |

Nếu muốn một selection tác động đến tất cả KPI, cần kiểm chính xác **interaction scope** và tránh vòng liên kết gây hiểu nhầm. Nếu cần giữ KPI “toàn công ty” để làm benchmark so với KPI “đang chọn”, nên **tách rõ label và filter behavior** của hai KPI.

### 8.4. Dấu hiệu drill bị sai

- Tổng trước và sau khi drill **khác nhau dù không có filter thay đổi hoặc missing members**: kiểm hierarchy nodes, unassigned members, duplicate joins, metric definition.
- Drill từ `P-A` tạo số liệu của cả `P-A` và `P-B`: có thể dimension không liên kết đúng, context/breadcrumb sai hoặc model dùng grain không tương thích.
- Drill đúng trong chart nhưng table bên cạnh không đổi: kiểm linked analysis và scope, không mặc định đây là lỗi.
- Drill có hiển thị các Project bị hạn chế theo quyền: lỗi **data access/authorization**, nghiêm trọng hơn lỗi trình bày.
- Tỷ lệ `GrossMargin_Pct` sau drill không khớp `Profit/Revenue`: khả năng formula đang **average margin các row** thay vì tính lại từ tổng.

## 9. Linked analysis, kế hoạch và quản trị story

### 9.1. Tương tác nhiều widget phải có hợp đồng dữ liệu

Khi cấu hình chart Org điều khiển bảng Project, hãy xác định: widget nào là **nguồn selection**, widget nào **nhận filter**, shared dimensions có tương thích giữa model, selection có thể xóa, filter context bị chồng bởi page/story/widget filters hay không. Người xem phải biết có thể **clear selection** ở đâu.

Ví dụ trên Page 1:

```mermaid
flowchart LR
    A[Source: ACT 2026-11 VND] --> B[Model đã đối chiếu]
    B --> C[Story scope: Period Version Currency]
    C --> D[Input control Org Product Project]
    D --> E[KPI cards]
    D --> F[Chart theo Org]
    D --> G[Chart theo Product]
    D --> H[Table chi tiết]
    F -. linked selection nếu bật .-> H
    G -. linked selection nếu bật .-> H
```

Nếu chart dùng data source live và table dùng model imported độc lập, cần kiểm **cách liên kết dimensions**, thời điểm refresh và những giới hạn của linked analysis. Không dùng một selection trên chart để giả định tất cả widget đang hiển thị cùng snapshot.

### 9.2. Khi đưa planning version vào story

Trong một triển khai planning, có thể có `ACT` và `PLAN-2027` theo mô hình, với dữ liệu đầu vào cho forecast/plan. Khi đó:

- **Version filter** phải minh bạch: KPI Actual ở P11/2026 không thể đổi thành Plan 2027 nhưng vẫn giữ nhãn “Actual tháng 11”.
- **Variance** cần cùng chiều đo, kỳ so sánh, currency, grain và mẫu số; ví dụ `Plan - Actual` có dấu ý nghĩa riêng theo từng measure. Bài này **không cung cấp số Plan**, vì vậy không tự tạo giá trị variance từ tám dòng Actual.
- **Data entry/publish** đòi quyền planning, data locks, validation và workflow phê duyệt riêng; input control chọn Org/Project không phải chức năng nhập số.
- **Version management** và copy data phải có audit trail; không cho phép một bảng planning hiển thị như số đã hạch toán FI.

### 9.3. Refresh, latency và phân quyền

Nguồn **live** có thể truy dữ liệu hiện tại theo quyền/truy vấn, nhưng thời điểm và tốc độ phụ thuộc connection, cache và hệ thống nguồn. Nguồn **imported/acquired** có dữ liệu tại lần refresh/replication cuối. Cả hai cần hiển thị **snapshot timestamp**, trạng thái kỳ và owner. Một số refresh/recalculation có độ trễ, nên không đối chiếu hai widget trong lúc một nguồn đã đổi còn nguồn khác chưa đồng bộ.

**Bảo mật:** thử bằng user viewer có quyền hạn tương đương nhóm người dùng thật, không chỉ tài khoản admin. Cần kiểm member-level access, model privileges, S/4 authorization nếu là live source, quyền export/download và phân quyền story. Việc ẩn một chart hoặc áp filter `Org=O-HN` không đủ để ngăn người khác dùng model/query khác truy `O-HCM` nếu nguồn không có kiểm soát dữ liệu phù hợp.

## 10. Chẩn đoán sai lệch giữa số liệu SAP và story

| Triệu chứng | Kiểm đầu tiên | Nguyên nhân có thể | Bằng chứng xử lý |
|---|---|---|---|
| FI/SD Revenue 980, SAC hiển thị 1.960 | Grain, join cardinality, duplicated invoice lines | Nhân đôi sau join SD–FI hoặc import lặp | Source row count/key và tổng Revenue trở lại 980 |
| KPI 980, chart Product chỉ có 560 | Widget top 1/filter `P-A`; hidden members | Widget đang trình bày tập con | Label filter/top N rõ; khi bỏ filter chart trở lại tổng 980 |
| Chọn Org HN nhưng table vẫn 980 | Scope input control/linked analysis, datasource widget | Filter không áp đến table | Table về 520 và có filter context hiển thị |
| Chọn HN + P-A mà KPI thành 1.080 | Cách kết hợp điều kiện, measure/data blending | Cộng hai aggregates thay vì lấy giao tập | KPI đúng 280; dòng R01–R02 |
| HN + P-A hiển thị 280 nhưng margin sai | Formula aggregation/format | Average tỷ lệ thay vì ratio of sums | Profit 108 / Revenue 280 = 38,57% |
| Dự án thiếu trên chart nhưng tổng FI đúng | Unassigned project, null exclusion, allocation rule | Dropped records hoặc join inner loại dữ liệu | Có `NO_PROJECT`/quy tắc phân bổ, tổng khớp |
| Cùng story, hai user thấy khác số | Authorization, personal filters, bookmark | Scope bảo mật hoặc saved state khác | User context được ghi, giải thích theo quyền |
| Tháng 11 xem như tháng 10 | Time mapping, fiscal calendar, refresh | Kỳ/model chưa cập nhật | Posting period/version/snapshot trùng nguồn |
| Actual thay bằng Plan | Version filter, label, dataset | Lẫn data version | `ACT`/`PLAN` được tách và ghi nhãn rõ |
| Revenue hiển thị 980 VND thay vì 980 triệu | Unit scale và format | Không nhân `1.000.000` hoặc nhãn sai | Giá trị VND nguồn và format khớp |

### Trình tự truy nguyên đề xuất

```mermaid
flowchart TD
    A[Phát hiện số story lệch kỳ vọng] --> B{Cùng period/version/currency và quyền?}
    B -- Không --> C[Chốt filter context, user role, snapshot]
    B -- Có --> D{Số liệu model đúng theo source?}
    D -- Không --> E[Kiểm grain, join, UoM, FI/SD/CO mapping, load]
    D -- Có --> F{Widget effective filters đúng?}
    F -- Không --> G[Kiểm story/page/widget filter, input control, linked selection]
    F -- Có --> H{Aggregation và drill đúng?}
    H -- Không --> I[Kiểm measure formula, hierarchy, member/blank, drill path]
    H -- Có --> J[Đối chiếu lại KPI/chart/table với test case]
    C --> J
    E --> J
    G --> J
    I --> J
```

**Không sửa bằng cách thêm một calculated measure “bù”** khi chưa biết nguồn lệch. Ví dụ, nếu Revenue 1.960 vì nhân đôi dữ liệu, chia đôi kết quả ở chart chỉ che lỗi: các lựa chọn Project/Org có thể không chia đôi đều và các KPI khác vẫn sai. Phải sửa **grain, quan hệ dữ liệu hoặc logic nạp**, rồi kiểm lại toàn bộ chiều phân tích.

## 11. Bài tập thực hành độc lập

Sử dụng dữ liệu mục 4. Nếu không có quyền SAC, mô phỏng bằng pivot table có cùng dimensions, measures và bộ lọc. **Các ca sai lệch ở mục 10 độc lập**, không cộng dồn lỗi giữa các trường hợp.

### Phần A — Tạo mô hình và story

1. Liệt kê các dimension, measure, grain và nguồn cần kiểm trước khi build story. Nêu nguy cơ khi join invoice header với nhiều FI line items.
2. Thiết kế hai pages gồm tối thiểu **4 KPI, 2 charts và 1 table**, phân biệt story filters cố định với input controls người xem thay đổi.
3. Định nghĩa `GrossMargin_Pct` sao cho khi tổng hợp không cộng tỷ lệ dòng; nêu hành vi khi Revenue bằng 0.
4. Nêu bộ thử nghiệm bằng account viewer chỉ được xem `O-HN` và giải thích vì sao story filter **không phải** lớp kiểm soát bảo mật chính.

### Phần B — Bộ lọc và input controls

1. Tính Revenue, COGS, Profit, Margin khi chọn `Org=O-HN` và `Product=P-A`. Những dòng dữ liệu nào phải còn lại?
2. Khi chọn thêm `Project=PRJ-01`, các chỉ tiêu thay đổi thành bao nhiêu? Reset Project nhưng không reset Org/Product đưa kết quả về đâu?
3. Chọn `Org=O-HCM` và `Product=P-B`, tính lợi nhuận và tỷ suất. Phải kiểm gì nếu table vẫn cho tổng toàn công ty?
4. Một Product chart áp **top 1** và chỉ hiển thị revenue 560. Giải thích điều kiện để đây là một thiết kế hợp lệ, thay vì sai nguồn.

### Phần C — Drill và linked analysis

1. Từ Org `O-HN`, drill qua Product và Project; vẽ cấu trúc có các nút và amount đúng, kiểm total 520.
2. Phân biệt một **hierarchy** `Region → Org` hợp lệ với thao tác đi từ Org sang Product → Project. Vì sao không nên xây hierarchy master giả cho ba dimensions?
3. Nếu chart đã drill đúng nhưng KPI chưa đổi, đây có chắc là lỗi không? Cần kiểm cấu hình nào?
4. Đề xuất thông điệp UI và logic cho tổ hợp filter không có record vì một dự án không hoạt động trong Org đã chọn.

### Phần D — Điều tra nguyên nhân dữ liệu

1. Giả sử story Revenue 1.960 thay vì 980 nhưng số nguồn FI vẫn 980. Liệt kê ít nhất ba bằng chứng truy join/load.
2. Một báo cáo FI có doanh thu toàn company code nhưng model SAC tách theo Org là plant; kiểm master data nào trước khi so số?
3. Đề xuất bảng nghiệm thu theo các trường `user, role, model, period, version, currency, Org, Product, Project, page, chart, effective filter, result, expected, evidence`.

**Bài nộp tối thiểu:** sơ đồ model dimensions/measures; hai trang story (hoặc sketch), bảng kết quả cho ít nhất sáu trạng thái filter, drill path từ `O-HN`, định nghĩa Gross Margin, danh sách test quyền và bộ evidence kiểm số với nguồn.

## 12. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án mẫu sau khi hoàn thành bài tập</summary>

### Phần A

- Grain: `FiscalPeriod × Version × Org × Product × Project × Currency`; dimensions và các measure như mục 3. Revenue, COGS, Quantity phải cùng grain, không nhân đôi khi join SD/FI/CO.
- Story nền giữ `2026-11 / ACT / VND`. KPI tổng: **Revenue 980, COGS 657, Profit 323 triệu VND, Margin khoảng 32,96%**.
- Margin tổng bằng **`323 ÷ 980 × 100%`**, không lấy trung bình các tỷ lệ dòng. Khi revenue bằng 0, áp quy tắc blank/N.A. được phê duyệt.
- Viewer chỉ thấy `O-HN` theo quyền phải không truy được `O-HCM` khi reset story filter, drill hoặc export; quyền cần được áp ở tầng model/live source phù hợp.

### Phần B

| Filter | Revenue | COGS | Profit | Margin |
|---|---:|---:|---:|---:|
| All Org, Product, Project | 980 | 657 | 323 | 32,96% |
| `O-HN` | 520 | 343 | 177 | 34,04% |
| `P-A` | 560 | 354 | 206 | 36,79% |
| `PRJ-02` | 450 | 312 | 138 | 30,67% |
| `O-HN` + `P-A` | **280** | **172** | **108** | **38,57%** |
| `O-HN` + `P-A` + `PRJ-01` | **200** | **120** | **80** | **40,00%** |
| `O-HCM` + `P-B` | **180** | **132** | **48** | **26,67%** |

Reset Project sau khi lọc `O-HN + P-A + PRJ-01` đưa về **280/172/108**. Nếu table vẫn cho 980 trong khi KPI đã lọc, kiểm input-control scope, widget filter context và linked analysis, không đoán ngay bị lỗi dữ liệu nguồn.

### Phần C

- `O-HN 520` → `P-A 280` (`PRJ-01 200`, `PRJ-02 80`) + `P-B 240` (`PRJ-01 150`, `PRJ-02 90`). Mỗi bước phải cộng về parent total.
- `Region → Org` có thể là hierarchy nếu master data xác lập; `Org → Product → Project` là **đổi chiều phân tích**, không phải hierarchy cha–con cố định.
- Drill chỉ đổi widget đang thao tác nếu không có linked analysis/filter truyền selection. KPI chưa đổi có thể là **thiết kế benchmark có chủ đích**; cần đọc scope, label và mục tiêu trang.
- Khi filter không có record, hiển thị **“Không có dữ liệu phù hợp với bộ lọc hiện tại”** và tùy UX cung cấp clear/reset; tránh coi blank là kết quả 0 lợi nhuận đã xác minh.

### Phần D

- Revenue gấp đôi cần đối chiếu source count, khóa invoice/item/accounting line, join cardinality, load batch/replay, duplicate records, filter period, mapping Org và exchange rate/scale. Không chia đôi measure để che dữ liệu gốc.
- Phạm vi FI company code và SAC Org mapping theo plant cần có bảng ánh xạ **company code ↔ plant ↔ Org**, quy tắc hiệu lực và ownership; không so hai aggregation khác phạm vi rồi kết luận FI sai.
- Mỗi test có **actual vs expected**, trạng thái filters, role, source snapshot, widget và drill history, người duyệt; phải thử cả user viewer, multi-select, reset và trường hợp không có record.

</details>

## 13. Checklist nghiệm thu story, filter và drill

- [ ] Model có đúng grain, dimensions, cardinality của join và các measure cộng được; không có duplicate hoặc mất record do join.
- [ ] Tập dữ liệu case gồm đúng **8 dòng Actual P11/2026**; Revenue **980**, COGS **657**, Profit **323** triệu VND và Quantity **420 EA**.
- [ ] Org, Product, Project có mã thành viên, nhãn, UoM/currency và quy tắc gán từ master data/chứng từ gốc.
- [ ] Scope cố định `FiscalPeriod=2026-11`, `Version=ACT`, `Currency=VND` được áp tới các widget đúng thiết kế.
- [ ] Story/page/widget filters và mọi top N/exclude/null filters được nhận diện rõ; KPI tổng không bị so với chart subset mà không ghi nhãn.
- [ ] Input controls của Org, Product, Project có default, multi-select, reset, member availability/cascading và empty-state hợp lệ.
- [ ] Khi chọn `O-HN + P-A`, Revenue **280**, COGS **172**, Profit **108**, Margin **38,57%**; chọn thêm `PRJ-01` ra **200/120/80**.
- [ ] Calculated margin được tính **ratio of sums**, không phải trung bình các tỷ lệ tại các row.
- [ ] Drill hierarchy dùng đúng quan hệ master data; drill qua Product/Project giữ context Org và cộng được total.
- [ ] Linked analysis có phạm vi widget/source–target, hành vi clear selection và label được kiểm trong chế độ viewer.
- [ ] Security được kiểm ở model/nguồn và quyền export; người dùng không vượt quyền bằng reset filter hoặc drill.
- [ ] Model live/import có metadata snapshot/refresh và cùng kỳ, version, currency với FI/SD/CO báo cáo gốc.
- [ ] Nếu có planning data entry, quyền, version và publish/lock workflow được phân biệt rõ với input control lọc.
- [ ] Hồ sơ nghiệm thu có user/role, source data, filter context, result, expected, lỗi/owner và người ký duyệt.

**Nguyên tắc thực hành:** một story có thể tương tác được **chưa chắc đã đúng về dữ liệu**. Để sử dụng cho phân tích và kế hoạch, phải thống nhất **nguồn chứng từ, grain, phạm vi filter, quyền truy cập và cách tính**, rồi chứng minh bằng phép cộng và drill rằng số tổng luôn nối được đến từng đơn vị tổ chức, sản phẩm và dự án.
