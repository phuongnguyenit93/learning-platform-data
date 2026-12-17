# Tạo graphical view ghép dữ liệu chủ với chứng từ

> **Trọng tâm bài học:** Ghép dữ liệu chủ phải làm giàu từng dòng chứng từ mà không mất khóa, nhân tiền hoặc che ngoại lệ tham chiếu. **Nguyên tắc cốt lõi:** Chốt grain, đủ khóa và lát ngôn ngữ trước khi nối; chỉ nghiệm thu logic khi tập khóa, payload và tổng theo từng currency khớp cùng manifest, còn chất lượng phân nhóm được kết luận riêng.

## Mục tiêu học tập

- Thiết kế ba left join với mapping đầy đủ, giữ đúng grain một dòng chứng từ và phạm vi đã chốt.
- Phân biệt thiếu bản chủ, thuộc tính chủ null và thiếu bản dịch bằng định danh đã match cùng cờ chất lượng riêng.
- Tính và đối chiếu số dòng, khóa, payload và tổng tiền có dấu sau từng bước ghép.
- Phát hiện tác động của lọc ngôn ngữ sai vị trí, khóa chủ trùng, inner join và DISTINCT làm mất giao dịch hợp lệ.
- Lập hồ sơ bàn giao tách PASS logic fixture, HOLD phân nhóm và phần runtime SAP chưa kiểm chứng.

Một bảng chứng từ thường cho biết **đã phát sinh điều gì**, còn dữ liệu chủ giúp trả lời **phát sinh đó thuộc khách hàng, nhóm sản phẩm hay vùng nào**. Ghép hai loại dữ liệu không chỉ là kéo một đường nối: nối thiếu client có thể gắn nhầm khách hàng, nối bảng tên nhiều ngôn ngữ có thể nhân đôi tiền, còn dùng inner join có thể làm biến mất chứng từ chưa tìm thấy dữ liệu chủ.

Bài thuộc chương **Biến đổi Datasphere** trong module **SAP_DATA_ANALYTICS**. Đầu ra là thiết kế graphical view ở mức dòng chứng từ, một bộ dữ liệu tổng hợp có thể tự đối chiếu và hồ sơ giải thích vì sao số liệu trước, sau phép ghép được bảo toàn. Đây là bước chuẩn bị dữ liệu có kiểm soát cho phân tích, không phải toàn bộ quy trình dựng analytic model hay SAP Analytics Cloud story.

**Ranh giới thực hành:** Tất cả tên bảng, mã, chứng từ và số tiền dưới đây do bài học tạo ra. JavaScript chỉ tính trên mảng trong bộ nhớ; không kết nối SAP, không gọi mạng, không tạo bảng, không deploy hay ghi dữ liệu nghiệp vụ. Phần giao diện là kế hoạch thao tác cho sandbox được cấp quyền trong tương lai, không phải xác nhận đã tạo graphical view trên tenant thật. Không dùng mật khẩu, token, dữ liệu khách hàng thật hay log chứa thông tin cá nhân.

## 1. Chốt hợp đồng trước khi mở trình thiết kế

### 1.1 Câu hỏi cần trả lời

Nhóm phân tích cần một tập chi tiết của **tháng 11/2026, công ty VN10**, để theo dõi giá trị chứng từ theo vùng khách hàng và nhóm sản phẩm. Chứng từ chưa tìm được dữ liệu chủ phải còn trong tập chi tiết, có nhãn chất lượng riêng. Không được làm tổng giảm chỉ để bảng có đủ tên hiển thị.

Đây là yêu cầu của tình huống học tập, không phải quy tắc mặc định cho mọi doanh nghiệp:

| Thuộc tính | Hợp đồng của bài |
|---|---|
| Nguồn logic | S4A, client 100 |
| Công ty | VN10 |
| Khoảng ngày hạch toán | Từ 2026-11-01, nhỏ hơn 2026-12-01 |
| Phiên bản dữ liệu | Manifest tổng hợp `LAB_GV17`; mọi bảng dưới đây thuộc cùng bộ dữ kiện đã chốt |
| Đơn vị đầu ra | Một dòng cho mỗi dòng chứng từ đã chọn |
| Khóa dòng chứng từ | system, client, company, fiscalYear, document, item |
| Khóa khách hàng của lab | system, client, company, customer |
| Khóa sản phẩm của lab | system, client, product |
| Khóa tên khách hàng của lab | system, client, company, customer, language |
| Ngôn ngữ mong muốn | vi; không có tên vi thì giữ chứng từ và hiển thị mã |
| Kiểu số tiền | Số nguyên `amountMinor` có dấu, kèm `currency` |
| Quy ước đơn vị | VND: 1 minor = 1 VND; USD: 100 minor = 1 USD trong fixture |
| Chính sách thiếu dữ liệu chủ | Giữ dòng, gắn cờ; chưa chứng nhận phân nhóm đầy đủ |
| Chính sách nhiều bản chủ cùng khóa | HOLD; không tự chọn dòng đầu, cuối hoặc DISTINCT |
| Phạm vi thời gian của thuộc tính chủ | Ảnh hiện tại trong LAB_GV17, không phải lịch sử tại ngày chứng từ |

Hai khóa dữ liệu chủ trên là **hợp đồng của các bảng tổng hợp**. Không suy ra rằng một đối tượng chuẩn SAP thật luôn có khóa giống vậy. Trước khi áp dụng, đọc metadata của nguồn được giao, làm rõ chiều tổ chức, sales area, ngôn ngữ và hiệu lực thời gian nếu có.

Một customer có nhiều bản theo công ty, sales area hoặc khoảng hiệu lực không phải mặc nhiên là lỗi trùng. Nó chỉ trở thành đầu vào phù hợp cho phép ghép hiện tại khi quy tắc chọn đúng lát cắt được định nghĩa rõ. Nếu đề bài cần vùng tại thời điểm hạch toán, ảnh hiện tại trong bài không đủ; phải thiết kế quy tắc hiệu lực và kiểm tra chồng lấn riêng, không tự bổ sung điều kiện ngày cho có vẻ hoàn chỉnh.

### 1.2 Grain là cam kết, không phải tên cột

R01 và R02 có cùng số chứng từ nhưng khác item. Chúng phải còn là hai dòng. Nếu chỉ giữ document làm khóa, một bước tổng hợp hoặc loại trùng sau đó có thể gộp chúng mà người xem không nhận ra.

`customer` và `product` là thuộc tính tham chiếu của dòng, không thay thế khóa chứng từ. Hai chứng từ khác nhau cùng khách hàng, sản phẩm và số tiền vẫn là hai phát sinh hợp lệ. Tên hiển thị không đủ định danh: khách hàng có thể đổi tên hoặc hai mã khác nhau có cùng tên.

Trước khi ghép, người thiết kế nên viết được ba câu:

1. Mỗi dòng bên trái đại diện cho điều gì?
2. Với một khóa đầy đủ bên trái, bên phải được phép trả về bao nhiêu dòng?
3. Nếu bên phải trả về 0 dòng hoặc hơn 1 dòng, đầu ra và kết luận chất lượng sẽ ra sao?

Trong bài, mục tiêu là 0 hoặc 1 dòng chủ cho mỗi tham chiếu. Trường hợp 0 vẫn giữ chứng từ; trường hợp hơn 1 không được hợp thức hóa bằng một khai báo cardinality thuận tiện.

## 2. Bộ dữ liệu tổng hợp để dựng view

### 2.1 Chứng từ nguồn `LAB_DOC_ITEM`

`NULL` dưới đây là giá trị null thực, không phải chuỗi ký tự. Các mã có số 0 đầu đều là chuỗi. Nhãn R01–R10 chỉ giúp đọc bài và không tham gia khóa nghiệp vụ.

Mọi dòng mặc định `system=S4A`, `client=100`, `fiscalYear=2026`; company mặc định VN10 trừ R10.

| Nhãn | company | document | item | postingDate | customer | product | currency | amountMinor |
|---|---|---|---|---|---|---|---|---:|
| R01 | VN10 | 900001 | 001 | 2026-11-05 | 0001 | P01 | VND | 1000000 |
| R02 | VN10 | 900001 | 002 | 2026-11-05 | 0001 | P02 | VND | 200000 |
| R03 | VN10 | 900002 | 001 | 2026-11-06 | 0002 | P01 | VND | -150000 |
| R04 | VN10 | 900003 | 001 | 2026-11-07 | 0003 | P03 | USD | 12500 |
| R05 | VN10 | 900004 | 001 | 2026-11-08 | 0004 | P02 | VND | 0 |
| R06 | VN10 | 900005 | 001 | 2026-11-09 | NULL | P99 | USD | -2500 |
| R07 | VN10 | 900006 | 001 | 2026-11-10 | 0001 | P99 | VND | 300000 |
| R08 | VN10 | 900007 | 001 | 2026-11-11 | 0002 | P03 | USD | 10000 |
| R09 | VN10 | 900008 | 001 | 2026-12-01 | 0001 | P01 | VND | 900000 |
| R10 | US10 | 900009 | 001 | 2026-11-12 | 0001 | P01 | USD | 50000 |

Chọn đúng hợp đồng sẽ lấy R01–R08. R09 nằm ngoài tháng, R10 nằm ngoài công ty. Không đợi đến sau khi ghép xong mới tự loại một dòng chỉ vì tên hoặc nhóm không như kỳ vọng.

Tổng kiểm soát của 8 dòng đã chọn:

- VND: `1000000 + 200000 - 150000 + 0 + 300000 = 1350000`.
- USD minor: `12500 - 2500 + 10000 = 20000`, tức 200 USD theo quy ước lab.
- Số dòng vật lý = 8; số khóa chứng từ phân biệt = 8.
- Khóa nhận dạng dòng không có null; customer của R06 có null và phải được báo riêng.

Không cộng 1350000 và 20000 thành một tổng tiền. Đây là hai đơn vị khác nhau. Cũng không đổi dấu lần nữa cho dòng âm: fixture đã cung cấp số tiền có dấu.

### 2.2 Khách hàng `LAB_CUSTOMER`

| system | client | company | customer | region |
|---|---|---|---|---|
| S4A | 100 | VN10 | 0001 | NORTH |
| S4A | 100 | VN10 | 0002 | SOUTH |
| S4A | 100 | VN10 | 0003 | EXPORT |
| S4A | 200 | VN10 | 0001 | WRONG_CLIENT |
| S4B | 100 | VN10 | 0001 | WRONG_SYSTEM |
| S4A | 100 | US10 | 0001 | WRONG_COMPANY |

Ba dòng cuối cố ý cho thấy cùng mã 0001 chưa đủ để nối đúng. Không có khách hàng 0004 trong bộ dữ liệu đã chốt. Không có dòng customer null để làm cầu nối cho R06.

### 2.3 Tên khách hàng `LAB_CUSTOMER_TEXT`

Mọi dòng bảng này có `system=S4A`, `client=100`, `company=VN10`.

| customer | language | customerName |
|---|---|---|
| 0001 | vi | Khách A |
| 0001 | en | Customer A |
| 0002 | vi | Khách B |
| 0002 | en | Customer B |
| 0003 | en | Customer C |

Tên vi của 0003 chưa có. Đây là **thiếu bản dịch**, khác với không tìm thấy khách hàng. Không dùng tên en một cách âm thầm nếu hợp đồng chỉ yêu cầu vi; có thể đề xuất chính sách fallback khác nhưng phải ghi rõ và kiểm lại.

### 2.4 Sản phẩm `LAB_PRODUCT`

| system | client | product | category |
|---|---|---|---|
| S4A | 100 | P01 | GOODS |
| S4A | 100 | P02 | NULL |
| S4A | 100 | P03 | EXPORT |
| S4A | 200 | P01 | WRONG_CLIENT |
| S4B | 100 | P01 | WRONG_SYSTEM |

P02 có bản chủ nhưng category chưa được điền. P99 không có bản chủ. Nếu cùng thay cả hai tình trạng thành chữ “Không rõ” mà không có cờ, người dùng sẽ không biết cần sửa thuộc tính hay cần bổ sung quan hệ tham chiếu.

### 2.5 Bốn nguồn không đồng nghĩa bốn mốc dữ liệu giống nhau

Manifest LAB_GV17 là giả định để bài tính có một đáp án xác định; nó không chứng minh graphical view tạo snapshot nhất quán xuyên nhiều nguồn thật. Khi dữ liệu chủ thay đổi giữa hai lần đọc, phải ghi mốc, phiên bản và cơ chế chốt dữ liệu. Nếu không thể tái lập cùng lát cắt, kết luận đối chiếu phải ghi giới hạn, không lấy ảnh mới nhất bên phải để bác bỏ bằng chứng cũ bên trái.

## 3. Thiết kế đồ thị và hợp đồng cột

### 3.1 Đặt chứng từ ở bên được bảo toàn

Luồng thiết kế của bài:

```mermaid
flowchart LR
    D["LAB_DOC_ITEM"] --> F["F_DOC_SCOPE: tháng 11 và VN10"]
    C["LAB_CUSTOMER"] --> JC["J_CUSTOMER: left, đủ khóa"]
    F --> JC
    P["LAB_PRODUCT"] --> JP["J_PRODUCT: left, đủ khóa"]
    JC --> JP
    T["LAB_CUSTOMER_TEXT"] --> TV["F_TEXT_VI: language vi"]
    TV --> JT["J_TEXT: left, theo khách đã match"]
    JP --> JT
    JT --> Q["P_OUTPUT: giữ khóa và số tiền"]
    Q --> M["C_QUALITY: cờ match và nhãn"]
    M --> O["GV_LAB_DOC_ENRICHED"]
```

Các tên node trên là đề xuất thiết kế của lab, không phải object có sẵn trong SAP. Graphical view riêng trong Data Builder được mô tả cho standard space; không áp nguyên runbook này cho graphical transform bên trong transformation flow on file.

### 3.2 Cạnh nào ghép bằng khóa nào?

| Node | Phía trái | Phía phải | Mapping phải có | Khi không tìm thấy |
|---|---|---|---|---|
| J_CUSTOMER | Dòng chứng từ đã lọc | Khách hàng | system, client, company, customer | Giữ dòng chứng từ; cột chủ null; customerMatched=N |
| J_PRODUCT | Kết quả trước đó | Sản phẩm | system, client, product | Giữ dòng; productMatched=N |
| J_TEXT | Kết quả có khách hàng chủ | Tên đã lọc vi | system, client, company, mã khách hàng **đã match** | Giữ dòng; textMatched=N |

J_TEXT dùng định danh khách hàng từ phía chủ đã tìm thấy, không mượn một tên rời rạc để làm cho tham chiếu sai có vẻ hợp lệ. Trong fixture không có tên của 0004, nhưng nguyên tắc này vẫn quan trọng khi tên và master đến từ các luồng khác nhau.

Giữ đầy đủ phạm vi trong mapping dù đầu trái đã lọc một công ty. Việc lọc đầu trái không ngăn bên phải còn cùng mã ở công ty khác. Đổi nguồn hoặc mở rộng phạm vi sau này càng khiến một mapping rút gọn khó phát hiện lỗi.

### 3.3 Không dùng cardinality để sửa dữ liệu

Tài liệu SAP cho phép chọn kiểu join, mapping và cardinality; inner là mặc định của join trong trình thiết kế. Cardinality tham gia SQL sinh ra, nên cần xem nó như một giả định cần chứng minh, không như nút khử trùng. Với các lát cắt của lab, mục tiêu là nhiều dòng chứng từ đến tối đa một dòng chủ; không khẳng định EXACT ONE vì có tham chiếu chưa khớp. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md)

Nếu xuất hiện hai dòng khách hàng đúng cùng khóa, dừng trước kết luận “view đã đúng”. Có thể cần sửa upstream, chọn đúng phiên bản hiệu lực hoặc thay grain đích. Không có đủ dữ kiện để giữ một vùng bất kỳ chỉ vì báo cáo cần chạy gấp.

Đặc biệt, DISTINCT sau khi bỏ khóa không khôi phục được chân lý nghiệp vụ. Nó có thể che bản nhân do join, nhưng cũng có thể xóa hai phát sinh thật có thuộc tính và số tiền bằng nhau.

### 3.4 Các cột cần giữ ở output

| Nhóm | Cột của lab | Lý do |
|---|---|---|
| Truy vết | system, client, company, fiscalYear, document, item | Đối chiếu từng dòng và giữ grain |
| Phạm vi | postingDate | Chứng minh dòng thuộc khoảng được chọn |
| Tham chiếu nguồn | customer, product | Nhìn thấy mã gốc kể cả khi không match |
| Giá trị | currency, amountMinor | Kiểm tổng, dấu và đơn vị |
| Định danh đã ghép | matchedCustomer, matchedProduct | Tách có bản chủ khỏi thuộc tính chủ null |
| Thuộc tính chủ | region, category | Chiều phân tích lấy đúng bản chủ |
| Tên | customerName | Giá trị gốc đã ghép, có thể null |
| Chất lượng | customerMatched, productMatched, textMatched | Phân loại lỗi không dựa vào tên hiển thị |
| Hiển thị | displayName | Nhãn đọc được, không dùng làm khóa |

Nhãn R01 chỉ dùng trong lời giải/oracle. Không cần xuất nhãn học tập này như một khóa chính của sản phẩm thật.

Quy tắc cờ:

- `customerMatched=Y` khi định danh không-null từ bản chủ được tìm thấy; không dựa vào region.
- `productMatched=Y` khi định danh sản phẩm bên phải tồn tại; P02 vẫn là Y dù category null.
- `textMatched=Y` khi đã ghép đúng bản tên vi; thiếu tên không làm customerMatched đổi thành N.
- `displayName` lấy tên vi nếu có; nếu có mã nguồn nhưng chưa có tên thì dùng `[mã]`; customer nguồn null dùng `[NO_CUSTOMER_ID]`.

Các dấu ngoặc vuông chỉ là quy ước hiển thị trong lab, không sửa khóa hoặc đẩy ngược dữ liệu vào nguồn.

## 4. Runbook dựng graphical view có thể rà soát

Phần này là **bản thiết kế thao tác**, chưa thực hiện trong SAP. Trước mỗi lần làm thật, xác minh sandbox, space, nguồn được phép dùng và người có quyền chỉnh sửa. Nếu chỉ có quyền đọc, dừng ở sơ đồ/mapping và bàn giao; không bật expose hoặc xin quyền rộng hơn để lách một bước preview.

### 4.1 Mở đúng loại đối tượng, đúng nguồn

Trong Data Builder của space được giao, chọn **New Graphical View**, đưa chứng từ vào trước và đặt business/technical name rõ nghĩa. SAP phân biệt các semantic usage; bài này giữ một **Relational Dataset** ở tầng chuẩn bị, chưa tự gọi nó là analytic model. [SAP: Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md)

Dùng các đối tượng đã được quản trị viên chuẩn bị và phê duyệt trong Repository của sandbox. Ghi technical name và metadata của từng nguồn vào phiếu thiết kế. Không coi một đối tượng có business name giống nhau là cùng bảng.

Lưu ý quan trọng: chọn nguồn qua tab Sources có thể kéo theo import và deploy tự động. Runbook lab vì vậy không yêu cầu import đối tượng mới; nguồn thiếu thì bàn giao cho người phụ trách, không thử kéo một connection thật vào sơ đồ. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md)

### 4.2 Chốt phạm vi chứng từ và ngôn ngữ ở nhánh nguồn

Filter node nhận một biểu thức SQL và có kiểm tra cú pháp. Trên nhánh chứng từ, thiết kế điều kiện system/client/company và khoảng ngày nửa mở. Trên nhánh text, đặt điều kiện language=vi **trước** left join. [SAP: Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md)

Đặc tả điều kiện của lab, không phải đoạn lệnh được gửi tới SAP:

```text
F_DOC_SCOPE:
  system = S4A
  AND client = 100
  AND company = VN10
  AND postingDate >= 2026-11-01
  AND postingDate < 2026-12-01

F_TEXT_VI:
  language = vi
```

Khi nhập biểu thức thật phải dùng đúng technical name, kiểu DATE và cú pháp literal của editor đang dùng; không dán đoạn đặc tả text này như SQL đã được biên dịch. Trong oracle, ngày được chuẩn hóa ISO cố định nên so sánh chuỗi theo thứ tự tương đương so ngày của fixture, không phải bộ phân tích ngày cho dữ liệu tùy ý.

Vì sao lọc text trước? Left join với tập tên vi vẫn giữ khách hàng không có bản dịch. Nếu join tất cả ngôn ngữ rồi lọc `language=vi` trên kết quả cuối, các dòng không match có language null sẽ không thỏa điều kiện; R04, R05 và R06 biến mất. Đây là thay đổi ý nghĩa dữ liệu, không chỉ thay vị trí một node cho gọn sơ đồ.

### 4.3 Tạo từng join và kiểm mapping bằng technical name

Sau khi thêm khách hàng, kiểm hướng trái/phải và chọn Left thay vì giữ mặc định. Lập bảng mapping từ mục 3.2 rồi đánh dấu từng cặp đã xem. Không chấp nhận auto-map chỉ vì tên hai cột trùng nhau; cột `ID` có thể định danh hai thực thể khác nhau.

Với lab, cần so kết quả ngay sau J_CUSTOMER trước khi thêm sản phẩm; sau đó mới kiểm J_PRODUCT và J_TEXT. Nếu số dòng tăng ở J_CUSTOMER thì kiểm multiplicity của khách hàng trước, không đi sửa nhánh text. Nếu số dòng không đổi nhưng vùng bị sai, kiểm phạm vi khóa và payload, không chỉ đếm dòng.

### 4.4 Projection và cột chất lượng

Projection có công cụ đổi tên, sắp xếp và loại cột. Dùng tên rõ như `matchedCustomer` để phân biệt với mã khách hàng gốc; giữ cột khóa và tiền cho đến khi kiểm xong. Việc ẩn cột trong sản phẩm người dùng nên làm sau khi đã có đầu ra đối chiếu riêng. [SAP: Reorder, Rename, and Exclude Columns in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reorder-rename-and-exclude-columns-in-a-graphical-view-b846d0d.md)

Calculated Columns cho phép khai báo tên, kiểu và biểu thức SQL. Có thể thiết kế các cờ Y/N bằng CASE dựa trên định danh đã ghép. Nhãn hiển thị là một cột khác; không ghi đè customer gốc bằng nhãn. [SAP: Create a Calculated Column in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-calculated-column-in-a-graphical-view-3897f48.md)

Đặc tả logic của một cờ là “nếu matchedProduct không null thì Y, ngược lại N”. Không dùng “category không null” làm bằng chứng có sản phẩm. Với P02, cách thứ hai báo sai là thiếu bản chủ và dẫn việc điều tra sang sai nhóm phụ trách.

### 4.5 Preview, validation và runtime là ba lớp khác nhau

Data Viewer có thể xem output của node; bảng hiển thị tối đa 1.000 dòng. Vì vậy một màn preview đẹp không chứng minh toàn bộ tập sản xuất đầy đủ. Quyền xem node cũng khác quyền chỉ xem output được expose; thiếu quyền không được hiểu là tập dữ liệu rỗng. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Với fixture nhỏ, có thể kiểm hết 8 khóa. Với nguồn lớn, thiết kế phép đối chiếu read-only được phép ở nơi quản lý dữ liệu: số dòng, số khóa, khóa thiếu/thừa, multiplicity và tổng theo currency. Ghi rõ lấy toàn tập hay lấy mẫu. Nếu chỉ quan sát được mẫu, không kết luận toàn tập không có lặp.

Data Validation có các quy tắc khóa như duy nhất và không null, nhưng khả năng chạy một số quy tắc phụ thuộc nguồn và cấu hình; referential integrity được tài liệu mô tả cho Fact với association tới dimension. Không coi việc tạo left join trong Relational Dataset là tự có mọi kiểm tra quan hệ đó. [SAP: Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md)

Save lưu định nghĩa design-time, còn Deploy đưa thay đổi sang runtime. Hai trạng thái không tương đương. Deploy còn có thể tác động đối tượng trong lineage, nên cần người có quyền xác minh phạm vi và ảnh hưởng; bài học không yêu cầu thực hiện Deploy, Share hay Expose for Consumption. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

## 5. Kết quả mong đợi và ý nghĩa nghiệp vụ

### 5.1 Đối chiếu từng dòng

Tất cả dòng dưới đây giữ nguyên khóa đầy đủ, ngày, currency và amountMinor của chứng từ. Bảng rút gọn chỉ hiển thị phần làm giàu.

| Nhãn | customerMatched | productMatched | textMatched | region | category | displayName |
|---|---|---|---|---|---|---|
| R01 | Y | Y | Y | NORTH | GOODS | Khách A |
| R02 | Y | Y | Y | NORTH | NULL | Khách A |
| R03 | Y | Y | Y | SOUTH | GOODS | Khách B |
| R04 | Y | Y | N | EXPORT | EXPORT | [0003] |
| R05 | N | Y | N | NULL | NULL | [0004] |
| R06 | N | N | N | NULL | NULL | [NO_CUSTOMER_ID] |
| R07 | Y | N | Y | NORTH | NULL | Khách A |
| R08 | Y | Y | Y | SOUTH | EXPORT | Khách B |

R05 vẫn tồn tại dù amountMinor=0. Đó là chứng từ cần điều tra quan hệ chủ; tổng tiền không phát hiện được nếu nó bị xóa. R06 có tiền âm nên inner join khách hàng làm tổng USD **tăng**, không giảm.

Các số đếm bắt buộc sau từng join của thiết kế đúng:

| Mốc | Số dòng | Số khóa dòng phân biệt | VND minor | USD minor |
|---|---:|---:|---:|---:|
| Sau lọc chứng từ | 8 | 8 | 1350000 | 20000 |
| Sau J_CUSTOMER | 8 | 8 | 1350000 | 20000 |
| Sau J_PRODUCT | 8 | 8 | 1350000 | 20000 |
| Sau J_TEXT vi | 8 | 8 | 1350000 | 20000 |
| Sau output chi tiết | 8 | 8 | 1350000 | 20000 |

Đếm match cuối: customer Y/N=6/2; product Y/N=6/2; text Y/N=5/3. Trong 3 dòng không có tên, chỉ R04 là “có khách hàng nhưng thiếu bản dịch”; R05 thiếu bản chủ, R06 thiếu mã nguồn.

### 5.2 Tổng theo vùng không được làm mất nhóm ngoại lệ

Để trình bày, đặt nhãn nhóm `NO_CUSTOMER` khi customerMatched=N. Đây là nhóm báo cáo, không ghi lại region gốc.

| Nhóm khách hàng | currency | Số dòng | Tổng amountMinor |
|---|---|---:|---:|
| NORTH | VND | 3 | 1500000 |
| SOUTH | VND | 1 | -150000 |
| SOUTH | USD | 1 | 10000 |
| EXPORT | USD | 1 | 12500 |
| NO_CUSTOMER | VND | 1 | 0 |
| NO_CUSTOMER | USD | 1 | -2500 |

Gộp các nhóm cùng currency phải quay lại tổng nguồn. Không cộng các currency với nhau. Nhóm ngoại lệ VND có 0 tiền nhưng 1 dòng; không ẩn nó chỉ vì giao diện tổng hợp thường không chú ý giá trị 0.

Theo sản phẩm, có ba tình trạng khác nhau:

| Nhóm sản phẩm | currency | Số dòng | Tổng amountMinor |
|---|---|---:|---:|
| GOODS | VND | 2 | 850000 |
| MATCHED_NULL_CATEGORY | VND | 2 | 200000 |
| EXPORT | USD | 2 | 22500 |
| NO_PRODUCT | VND | 1 | 300000 |
| NO_PRODUCT | USD | 1 | -2500 |

Nếu người tiêu dùng chỉ muốn “doanh thu có nhóm sản phẩm đầy đủ”, đó là một chỉ tiêu lọc khác, phải đặt tên và đối chiếu chênh lệch. Không thay định nghĩa tập chi tiết hiện tại bằng một bộ lọc bí mật.

### 5.3 Đúng phép ghép chưa có nghĩa dữ liệu đã sạch

Đối chiếu với oracle có thể PASS cho yêu cầu **bảo toàn và làm giàu đúng như dữ kiện**. Tuy nhiên, bộ dữ kiện có chủ ý để lại chất lượng chưa hoàn chỉnh:

- R05 không tìm thấy khách hàng 0004.
- R06 chưa có customer ID và không có sản phẩm P99.
- R07 không có sản phẩm P99.
- R02/R05 có sản phẩm nhưng chưa có category.
- R04 có khách hàng nhưng chưa có tên vi.

Bởi vậy không viết “mọi chiều phân tích đã hoàn chỉnh”. Biên bản nên tách:

1. PASS kiểm tra logic fixture: đủ khóa, không nhân dòng, đúng payload và tổng.
2. HOLD chứng nhận phân nhóm đầy đủ: các ngoại lệ bắt buộc chưa giải quyết.
3. SAP runtime: chưa thực hiện, chưa có bằng chứng tenant.

## 6. Oracle độc lập trong bộ nhớ

Đoạn JavaScript dưới đây tự chứa toàn bộ fixture. Hàm `build` mô phỏng phép ghép, còn `expected` ghi riêng tám kết quả mong đợi, không tạo bằng cách gọi lại `build`. Các phép so sánh kiểm cả khóa và payload; tổng đúng không đủ để PASS.

Không cần package, filesystem hay mạng. Chạy trong runtime JavaScript phù hợp hoặc đọc kết quả trên giấy. `amountMinor` đều là số nguyên an toàn trong giới hạn fixture; cách dùng Number ở đây không phải khuyến nghị dùng số thực cho mọi số tiền sản xuất.

```javascript
'use strict';
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const S = {system:'S4A', client:'100', company:'VN10', fiscalYear:'2026'};
const makeDoc = (id, document, item, postingDate, customer, product, currency, amountMinor, company='VN10') =>
  ({...S, id, document, item, postingDate, customer, product, currency, amountMinor, company});
const docs = [
  makeDoc('R01','900001','001','2026-11-05','0001','P01','VND',1000000),
  makeDoc('R02','900001','002','2026-11-05','0001','P02','VND',200000),
  makeDoc('R03','900002','001','2026-11-06','0002','P01','VND',-150000),
  makeDoc('R04','900003','001','2026-11-07','0003','P03','USD',12500),
  makeDoc('R05','900004','001','2026-11-08','0004','P02','VND',0),
  makeDoc('R06','900005','001','2026-11-09',null,'P99','USD',-2500),
  makeDoc('R07','900006','001','2026-11-10','0001','P99','VND',300000),
  makeDoc('R08','900007','001','2026-11-11','0002','P03','USD',10000),
  makeDoc('R09','900008','001','2026-12-01','0001','P01','VND',900000),
  makeDoc('R10','900009','001','2026-11-12','0001','P01','USD',50000,'US10')
];
const cust = (customer, region, changes={}) =>
  ({system:'S4A', client:'100', company:'VN10', customer, region, ...changes});
const customers = [
  cust('0001','NORTH'), cust('0002','SOUTH'), cust('0003','EXPORT'),
  cust('0001','WRONG_CLIENT',{client:'200'}),
  cust('0001','WRONG_SYSTEM',{system:'S4B'}),
  cust('0001','WRONG_COMPANY',{company:'US10'})
];
const text = (customer, language, customerName) =>
  ({system:'S4A', client:'100', company:'VN10', customer, language, customerName});
const texts = [
  text('0001','vi','Khách A'), text('0001','en','Customer A'),
  text('0002','vi','Khách B'), text('0002','en','Customer B'),
  text('0003','en','Customer C')
];
const prod = (product, category, changes={}) =>
  ({system:'S4A', client:'100', product, category, ...changes});
const products = [
  prod('P01','GOODS'), prod('P02',null), prod('P03','EXPORT'),
  prod('P01','WRONG_CLIENT',{client:'200'}),
  prod('P01','WRONG_SYSTEM',{system:'S4B'})
];
const fk = ['system','client','company','fiscalYear','document','item'];
const ck = ['system','client','company','customer'];
const pk = ['system','client','product'];
const tk = [...ck,'language'];
const key = (row, columns) => JSON.stringify(columns.map(c => row[c]));
// SQL equality in this fixture: NULL never matches NULL.
const same = (a,b,columns) => columns.every(c => a[c] != null && b[c] != null && a[c] === b[c]);
const selected = docs.filter(d => d.system==='S4A' && d.client==='100' && d.company==='VN10' &&
  d.postingDate>='2026-11-01' && d.postingDate<'2026-12-01');
const sums = rows => [...rows.reduce((m,r) => {
  assert(Number.isSafeInteger(r.amountMinor),'amount not safe integer');
  m.set(r.currency,(m.get(r.currency)||0)+r.amountMinor); return m;
},new Map())].sort((a,b)=>a[0].localeCompare(b[0]));
const duplicates = (rows, columns) => {
  const m = new Map();
  for (const r of rows) m.set(key(r,columns),(m.get(key(r,columns))||0)+1);
  return [...m].filter(([,n])=>n>1);
};
const assertUnique = (rows, columns, name) => {
  assert(rows.every(r=>columns.every(c=>r[c]!=null && r[c]!=='')),name+': null/empty key');
  assert(duplicates(rows,columns).length===0,name+': duplicate key');
};
assertUnique(selected,fk,'docs');
assertUnique(customers,ck,'customers');
assertUnique(products,pk,'products');
assertUnique(texts,tk,'texts');
const leftOrInner = (matches, inner) => matches.length ? matches : (inner ? [] : [null]);
function build({cs=customers, ps=products, ts=texts, customerColumns=ck,
                innerCustomer=false, innerProduct=false, language='vi', input=selected}={}) {
  const out=[];
  const tsFiltered=language===null ? ts : ts.filter(t=>t.language===language);
  for (const d of input) {
    const cm=cs.filter(c=>same(d,c,customerColumns));
    for (const c of leftOrInner(cm,innerCustomer)) {
      const pm=ps.filter(p=>same(d,p,pk));
      for (const p of leftOrInner(pm,innerProduct)) {
        const tm=c===null ? [] : tsFiltered.filter(t=>same(c,t,ck));
        for (const t of leftOrInner(tm,false)) {
          out.push({...d,
            matchedCustomer:c?.customer ?? null, matchedProduct:p?.product ?? null,
            customerMatched:c===null?'N':'Y', productMatched:p===null?'N':'Y',
            textMatched:t===null?'N':'Y', region:c?.region ?? null, category:p?.category ?? null,
            language:t?.language ?? null, customerName:t?.customerName ?? null,
            displayName:t?.customerName ?? (d.customer===null?'[NO_CUSTOMER_ID]':'['+d.customer+']')
          });
        }
      }
    }
  }
  return out;
}
// Independent oracle: full fact key + unchanged fact payload + expected enrichment.
const expected = [
  ['900001','001','2026-11-05','0001','P01','VND',1000000,'Y','Y','Y','NORTH','GOODS','Khách A'],
  ['900001','002','2026-11-05','0001','P02','VND',200000,'Y','Y','Y','NORTH',null,'Khách A'],
  ['900002','001','2026-11-06','0002','P01','VND',-150000,'Y','Y','Y','SOUTH','GOODS','Khách B'],
  ['900003','001','2026-11-07','0003','P03','USD',12500,'Y','Y','N','EXPORT','EXPORT','[0003]'],
  ['900004','001','2026-11-08','0004','P02','VND',0,'N','Y','N',null,null,'[0004]'],
  ['900005','001','2026-11-09',null,'P99','USD',-2500,'N','N','N',null,null,'[NO_CUSTOMER_ID]'],
  ['900006','001','2026-11-10','0001','P99','VND',300000,'Y','N','Y','NORTH',null,'Khách A'],
  ['900007','001','2026-11-11','0002','P03','USD',10000,'Y','Y','Y','SOUTH','EXPORT','Khách B']
].map(x=>({
  ...S, document:x[0],item:x[1],postingDate:x[2],customer:x[3],product:x[4],currency:x[5],amountMinor:x[6],
  customerMatched:x[7],productMatched:x[8],textMatched:x[9],region:x[10],category:x[11],displayName:x[12],
  matchedCustomer:x[7]==='Y'?x[3]:null,matchedProduct:x[8]==='Y'?x[4]:null,
  language:x[9]==='Y'?'vi':null,customerName:x[9]==='Y'?x[12]:null
}));
const payloadColumns = ['postingDate','customer','product','currency','amountMinor',
  'matchedCustomer','matchedProduct','customerMatched','productMatched','textMatched',
  'region','category','language','customerName','displayName'];
function compare(actual, oracle=expected) {
  const a = new Map(), e = new Map(oracle.map(r=>[key(r,fk),r]));
  for (const r of actual) { const k=key(r,fk); if (!a.has(k)) a.set(k,[]); a.get(k).push(r); }
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!e.has(k)).length,
    duplicateCopies:[...a.values()].reduce((n,rs)=>n+rs.length-1,0),
    wrongPayload:[...a].filter(([k,rs])=>e.has(k)&&rs.some(r=>!eq(
      payloadColumns.map(c=>r[c]),payloadColumns.map(c=>e.get(k)[c])))).length
  };
}
const totals=[['USD',20000],['VND',1350000]];
const good=build();
assert(selected.length===8 && good.length===8,'baseline rows');
assert(eq(sums(selected),totals)&&eq(sums(good),totals),'baseline totals');
assert(eq(compare(good),{missing:0,extra:0,duplicateCopies:0,wrongPayload:0}),'full oracle');
assert(good.filter(r=>r.customerMatched==='N').length===2,'customer unmatched');
assert(good.filter(r=>r.productMatched==='N').length===2,'product unmatched');
assert(good.filter(r=>r.textMatched==='N').length===3,'text unmatched');
assert(good.filter(r=>r.productMatched==='Y'&&r.category===null).length===2,'matched-null attribute');
const cases=[];
const record=(name,rows)=>cases.push({name,rows:rows.length,sums:sums(rows),checks:compare(rows)});
record('A_CORRECT',good);
const ic=build({innerCustomer:true});
assert(ic.length===6&&eq(sums(ic),[['USD',22500],['VND',1350000]]),'inner customer');
record('B_INNER_CUSTOMER',ic);
const ip=build({innerProduct:true});
assert(ip.length===6&&eq(sums(ip),[['USD',22500],['VND',1050000]]),'inner product');
record('C_INNER_PRODUCT',ip);
const allText=build({language:null});
assert(allText.length===13&&eq(sums(allText),[['USD',30000],['VND',2700000]]),'all text');
record('D_ALL_LANGUAGES',allText);
const postFilter=allText.filter(r=>r.language==='vi');
assert(postFilter.length===5&&eq(sums(postFilter),[['USD',10000],['VND',1350000]]),'post filter');
record('E_POST_FILTER_VI',postFilter);
const weak=build({customerColumns:['customer']});
assert(weak.length===17&&eq(sums(weak),[['USD',20000],['VND',5850000]]),'weak customer key');
record('F_CUSTOMER_CODE_ONLY',weak);
const dupeCustomers=[...customers,cust('0002','NORTH')];
let duplicateCaught=false;
try { assertUnique(dupeCustomers,ck,'negative'); } catch { duplicateCaught=true; }
assert(duplicateCaught,'master duplicate not caught');
const dup=build({cs:dupeCustomers});
assert(dup.length===10&&eq(sums(dup),[['USD',30000],['VND',1200000]]),'duplicate customer effect');
record('G_DUPLICATE_MASTER',dup);
const noZero=good.filter(r=>r.id!=='R05');
assert(eq(sums(noZero),totals)&&compare(noZero).missing===1,'zero loss');
record('H_DROP_ZERO',noZero);
const swapped=good.map(r=>r.id==='R04'?{...r,document:'999999'}:r);
assert(swapped.length===8&&eq(sums(swapped),totals),'swap controls');
assert(compare(swapped).missing===1&&compare(swapped).extra===1,'swap keys');
record('I_SAME_TOTAL_WRONG_KEY',swapped);
const wrongRegion=good.map(r=>r.id==='R08'?{...r,region:'NORTH'}:r);
assert(eq(sums(wrongRegion),totals)&&compare(wrongRegion).wrongPayload===1,'wrong region');
record('J_SAME_TOTAL_WRONG_REGION',wrongRegion);
const secondValid={...selected[0],id:'R11',document:'900011'};
const twoValid=build({input:[...selected,secondValid]});
assert(twoValid.length===9&&new Set(twoValid.map(r=>key(r,fk))).size===9,'two valid docs');
assert(eq(sums(twoValid),[['USD',20000],['VND',2350000]]),'second valid amount');
// A dangerous projection discards every identifier before DISTINCT.
const visibleOnly=twoValid.map(r=>JSON.stringify([r.postingDate,r.customer,r.product,
  r.currency,r.amountMinor,r.region,r.category,r.displayName]));
assert(new Set(visibleOnly).size===8,'distinct hides valid doc');
console.log(JSON.stringify(cases,null,2));
console.log('K_TWO_VALID_DOCS: 9 keys; visible DISTINCT would leave 8 rows');
console.log('ALL_SYNTHETIC_ASSERTIONS_PASSED');
```

### 6.1 Cách đọc các ca sai

Các ca B–J là **độc lập**. Mỗi ca bắt đầu lại từ fixture ban đầu, không lấy kết quả sai của ca trước làm đầu vào cho ca sau.

| Ca | Thay đổi duy nhất | Dòng đầu ra | VND minor | USD minor | Cổng phải phát hiện |
|---|---|---:|---:|---:|---|
| A | Thiết kế đúng | 8 | 1350000 | 20000 | Khớp oracle; chất lượng vẫn có ngoại lệ |
| B | Inner customer | 6 | 1350000 | 22500 | Thiếu R05, R06 |
| C | Inner product | 6 | 1050000 | 22500 | Thiếu R06, R07 |
| D | Không lọc ngôn ngữ text | 13 | 2700000 | 30000 | Nhân dòng, text sai ngôn ngữ |
| E | Lọc vi sau join tất cả text | 5 | 1350000 | 10000 | Thiếu R04, R05, R06 |
| F | Customer chỉ nối theo customer code | 17 | 5850000 | 20000 | Ghép sai phạm vi và nhân dòng |
| G | Thêm bản chủ 0002/NORTH trùng đủ khóa | 10 | 1200000 | 30000 | Khóa chủ không duy nhất; payload/multiplicity |
| H | Bỏ dòng R05 bằng 0 | 7 | 1350000 | 20000 | Tổng đúng nhưng thiếu khóa |
| I | Đổi document của R04 thành 999999 | 8 | 1350000 | 20000 | Count/tổng đúng nhưng 1 khóa thiếu, 1 khóa thừa |
| J | Đổi region của R08 thành NORTH | 8 | 1350000 | 20000 | Khóa/tổng đúng nhưng 1 payload sai |

Ở G, thêm bản chủ SOUTH→NORTH không phải thay thế bản hiện có; cả hai cùng tồn tại. Vì vậy R03 và R08 mỗi dòng xuất hiện thêm một lần. Phần tiền tăng thêm là -150000 VND và 10000 USD: tổng VND giảm dù số dòng tăng. Chỉ dùng quy tắc “join nhân dòng thì tổng luôn tăng” sẽ diễn giải sai các tập có số âm.

Ở D, 0001 và 0002 có hai ngôn ngữ; 0003 chỉ có en. Ba dòng của 0001 và hai dòng của 0002 bị nhân; hai dòng không có khách hàng vẫn được giữ một lần. Tổng là 13, không phải 16. R04 có tên tiếng Anh trong ca D nhưng vẫn là sai hợp đồng vi; có chữ hiển thị không đủ chứng minh đúng phép ghép.

Ca K là mở rộng độc lập: thêm R11 là chứng từ mới, giống R01 về ngày, khách hàng, sản phẩm và tiền nhưng document=900011. Đầu ra đúng có 9 khóa, VND=2350000, USD=20000. Nếu bỏ mọi cột nhận dạng rồi DISTINCT trên các cột hiển thị, hai giao dịch hợp lệ có thể bị gộp thành một.

### 6.2 Điều oracle chưa chứng minh

Oracle chứng minh phép tính của mô hình học tập với các giả định đã khai báo. Nó không chạy generated SQL trong SAP, không kiểm adapter, quyền truy cập, hiệu năng, consistency thực tế, persistence hoặc consumer. Một assertion PASS không xác nhận tenant đã deploy hay người dùng cuối nhìn thấy cùng dữ liệu.

Nếu một phép mô phỏng cần thay đổi để khớp metadata thực, phải sửa hợp đồng và bộ expected độc lập theo dữ kiện được xác nhận. Không dùng chính output đang nghi ngờ để sinh expected rồi tuyên bố mọi thứ đều đúng.

## 7. Sản phẩm mẫu và quyết định bàn giao

### 7.1 Một bộ bàn giao có thể kiểm tra lại

Không chỉ gửi hình sơ đồ. Bộ sản phẩm của lab gồm:

1. Hợp đồng LAB_GV17, khóa/grain và phạm vi.
2. Bảng mapping của ba join, vị trí filter text và chính sách thiếu dữ liệu chủ.
3. Tám khóa nguồn cùng tám kết quả oracle.
4. Bảng kiểm số dòng, số khóa, tổng tiền và match flags.
5. Danh sách ngoại lệ có chủ xử lý dự kiến, không chứa thông tin cá nhân.
6. Phiếu kết luận phân biệt logic fixture, chất lượng và runtime.

Chuỗi đầu-cuối là: chốt phạm vi → kiểm tính duy nhất bên phải → lọc chứng từ/text → left join từng nhánh → giữ cột truy vết → tính cờ → đối chiếu → phân loại ngoại lệ → ghi kết luận. Khi bản chủ trùng khóa, dừng ở cổng multiplicity thay vì tiếp tục xây một báo cáo có vẻ hợp lý.

| Quyết định thiết kế | Lý do trong tình huống | Bằng chứng |
|---|---|---|
| Giữ item-level, đủ khóa | R01 và R02 cùng document nhưng là hai dòng khác nhau | 8 dòng/8 khóa sau mọi join |
| Dùng left join và cờ riêng | Không xóa R05 bằng 0 hoặc R06 âm để che thiếu master | Match count và danh sách thiếu |
| Lọc text vi trước join | Thiếu bản dịch không được làm mất R04 | R04 có customerMatched=Y, textMatched=N |
| Tách matched key khỏi category | P02 tồn tại nhưng thuộc tính chưa điền | R02/R05 productMatched=Y, category=null |
| So payload sau khi so khóa | R08 có thể bị gắn sai vùng mà mọi tổng vẫn đúng | Ca J wrongPayload=1 |

### 7.2 Phiếu kết luận mẫu

```text
Artifact: LAB_GV17 / GV_LAB_DOC_ENRICHED / SYNTHETIC
Scope: S4A, client 100, VN10, 2026-11-01 <= postingDate < 2026-12-01
Grain: one row per system+client+company+fiscalYear+document+item
Sources: LAB_DOC_ITEM, LAB_CUSTOMER, LAB_PRODUCT, LAB_CUSTOMER_TEXT
Language policy: vi only before text left join; no silent English fallback
Expected/observed in-memory rows: 8/8
Expected/observed distinct fact keys: 8/8
Missing/extra/duplicate fact keys: 0/0/0
Wrong fact/enrichment payload: 0
VND minor: 1350000; USD minor: 20000
Customer match Y/N: 6/2; product match Y/N: 6/2; text match Y/N: 5/3
Logic fixture: PASS
Full classification quality: HOLD (exceptions retained)
SAP creation/deployment/runtime: NOT EXECUTED
Exposure/sharing/production certification: NOT REQUESTED
```

Phiếu này có thể ghi observed **trong bộ nhớ** khi đã chạy đoạn mã đúng như lưu trong bài. Nó không được đổi thành observed SAP. Nếu chỉ đọc mà chưa chạy, ghi expected-only thay vì tự ghi đã quan sát.

### 7.3 Nhánh ngoại lệ và điều kiện mở lại

| Phát hiện | Phạm vi cần điều tra | Điều kiện kiểm lại |
|---|---|---|
| 0004 chưa có bản chủ | Đối chiếu mã nguồn và phạm vi master với chủ dữ liệu | Có bản chủ được duyệt hoặc lý do ngoại lệ hợp lệ; không tự bịa region |
| R06 customer null | Dữ liệu tham chiếu ở dòng chứng từ | Chủ nguồn xác nhận mã hoặc cách phân loại thiếu; không lấy mã dòng lân cận |
| P99 chưa có sản phẩm | Dữ liệu sản phẩm và mapping nguồn | Xác minh mã/phạm vi; ghi phiên bản master mới nếu bổ sung |
| P02 category null | Thuộc tính sản phẩm, không phải join không match | Bổ sung có căn cứ hoặc chấp thuận nhóm chưa phân loại |
| 0003 thiếu tên vi | Bản dịch/ngôn ngữ | Có bản vi hoặc chính sách fallback mới được thống nhất |
| Một khóa master có hai dòng | Grain/phiên bản/hiệu lực của master | Chứng minh lát cắt tối đa một dòng; chạy lại cả multiplicity và đối chiếu |
| Không đọc được source/node do quyền | Truy cập được phép và bằng chứng thiếu | Người được cấp quyền cung cấp kết quả kiểm đúng scope; không đổi quyền để che lỗi |

Khi dữ liệu chủ được sửa, tổng nguồn có thể giữ nguyên nhưng region hoặc category thay đổi. Phải giữ phiếu LAB_GV17 và tạo bộ bằng chứng của mốc mới; không sửa hồi tố phiếu cũ để nó có vẻ chưa từng có ngoại lệ.

### 7.4 Tiêu chí nghiệm thu của bộ sản phẩm

Các cổng dưới đây áp dụng cho LAB_GV17 trong bộ nhớ. Người nhận bàn giao có thể đọc từng tiêu chí cùng bảng kết quả ở mục 5 và oracle; không cần tin vào tên node hay một ảnh màn hình đẹp.

| Given — Dữ kiện | When — Phép kiểm | Then — Kết luận theo hợp đồng |
|---|---|---|
| Đúng bốn bảng của LAB_GV17, phạm vi S4A/100/VN10/tháng 11 | Lọc R01–R08, kiểm duy nhất master rồi ghép đủ ba nhánh theo mapping | 8 dòng/8 khóa; thiếu/thừa/lặp/sai payload đều 0; VND=1350000 và USD=20000 minor |
| R05 chưa có khách hàng và có amountMinor=0 | Đối chiếu khóa nguồn với output, không chỉ kiểm tổng | R05 vẫn hiện với customerMatched=N; mất R05 phải HOLD logic dù hai tổng không đổi |
| P02 tồn tại với category null, P99 chưa tồn tại | Kiểm matchedProduct và cờ trước khi phân nhóm | R02/R05 là matched-null attribute; R06/R07 là no-product; không gộp hai nguyên nhân |
| 0003 chỉ có tên en trong manifest | Lọc vi ở nhánh text rồi left join theo khách đã match | R04 vẫn còn, customerMatched=Y, textMatched=N, displayName=[0003]; không dùng en âm thầm |
| Master 0002 có thêm bản NORTH cùng đủ khóa | Kiểm multiplicity trước và đối chiếu ca G độc lập | HOLD; không dùng cardinality hay DISTINCT để chọn một vùng; sửa lát cắt có căn cứ rồi kiểm lại toàn bộ |
| Logic fixture khớp nhưng các ngoại lệ phân nhóm còn mở | Đọc phiếu kết luận và giới hạn bằng chứng | PASS riêng logic trong bộ nhớ; HOLD phân nhóm đầy đủ; SAP runtime vẫn NOT EXECUTED |

Thiếu quyền xem một source/node không phải ca “không có dữ liệu”. Khi đó hồ sơ ghi rõ bằng chứng chưa có, người có quyền cần cung cấp gì và phạm vi chưa chứng nhận; không tự bật expose, sửa role hay thay nguồn để làm cổng có vẻ đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả có thể quan sát | Cách sửa có căn cứ |
|---|---|---|
| Nối customer code mà bỏ system/client/company | R01 có thể gắn nhiều vùng hoặc sai phạm vi | Kiểm đủ mapping và multiplicity theo metadata; dùng ca F để thấy tác động |
| Giữ inner join mặc định | Mất dòng tham chiếu chưa khớp, tổng USD có thể tăng | Chọn chính sách giữ chứng từ bằng left join; báo cờ thiếu riêng |
| Nối mọi ngôn ngữ | Nhân tiền theo số bản tên | Chuẩn bị lát text duy nhất theo ngôn ngữ/quy tắc đã chốt |
| Lọc language ở output cuối | Null bên phải bị loại, mất cả chứng từ | Đặt điều kiện ở nhánh text trước phép ghép theo thiết kế lab |
| Dùng category null để kết luận không có sản phẩm | Nhầm P02 với P99 | Dựa vào matched key và giữ null thuộc tính riêng |
| Bật DISTINCT để số dòng quay về 8 | Có thể che multiplicity hoặc xóa giao dịch hợp lệ | Sửa quan hệ ở nguồn/mapping; kiểm ca K trước khi bỏ khóa |
| Chỉ so count và tổng | Ca I/J vẫn lọt | So đủ tập khóa hai chiều và payload của từng khóa |
| Loại dòng 0 hoặc đổi dấu lần nữa | Mất bằng chứng hoặc sai tổng | Giữ dòng 0, số âm theo hợp đồng có dấu; kiểm ca H |
| Xem master hiện tại như lịch sử tại ngày chứng từ | Phân nhóm quá khứ bị diễn giải sai | Ghi rõ ảnh hiện tại; thiết kế as-of riêng khi yêu cầu nghiệp vụ cần |
| Xem một trang preview là toàn tập | Không thấy lặp/thiếu ở ngoài phần hiển thị | Ghi giới hạn preview, dùng kiểm soát toàn tập read-only được phép |
| Gọi Save là đã đưa vào runtime | Người dùng vẫn dùng phiên bản khác | Phân biệt design/runtime và bằng chứng phiên bản; chưa deploy thì ghi đúng |
| Bật expose chỉ để tiện xem | Thay đổi phạm vi tiêu thụ ngoài yêu cầu | Không tự expose/share; bàn giao thiếu quyền cho người phụ trách |

## Bài thực hành

Mọi bài dùng LAB_GV17 và bắt đầu lại từ dữ kiện gốc, trừ khi nêu rõ ca mở rộng. Chỉ tính trên giấy hoặc mảng trong bộ nhớ; không thao tác SAP thật.

### Bài 1. Vẽ mapping và hợp đồng đầu ra

**Đầu vào:** Bốn bảng ở mục 2, yêu cầu giữ chi tiết tháng 11/VN10 và tên vi nếu có.

**Đầu ra:** Danh sách đầy đủ khóa chứng từ, khóa hai master, ba join và cột mapping. Chỉ vị trí filter ngôn ngữ, định nghĩa ba cờ và giải thích R04/R05/R06 khác nhau thế nào. Không dùng tên làm khóa.

### Bài 2. Tính hậu quả của inner join

**Đầu vào:** Hai ca độc lập B và C.

**Đầu ra:** Tập nhãn bị mất, số dòng, tổng theo từng currency và giải thích vì sao một tổng tăng dù dữ liệu bị mất. Nêu bằng chứng nào còn bắt được mất dòng khi giá trị bằng 0.

### Bài 3. Điều tra text và chủ trùng khóa

**Đầu vào:** Ca D không lọc ngôn ngữ; ca G thêm đúng một dòng khách hàng 0002/NORTH trùng đủ khóa.

**Đầu ra:** Dự đoán số dòng/tổng của từng ca, liệt kê dòng bị nhân và đề xuất cổng phải giữ HOLD. Không tự chọn tiếng Anh hay giữ dòng đầu của master.

### Bài 4. Viết biên bản khi tổng vẫn đúng

**Đầu vào:** Ca I đổi document của R04; ca J đổi region của R08. Hai ca không cộng dồn.

**Đầu ra:** Một bảng so missing/extra/duplicate/wrongPayload cho từng ca. Viết một kết luận hai câu nêu cổng không đạt, không viết rằng đã kiểm SAP.

### Bài 5. Một giao dịch mới giống hệt về giá trị

**Đầu vào:** Thêm R11 giống R01 về mọi payload, nhưng document=900011 và nhãn=R11.

**Đầu ra:** Số khóa/số dòng và tổng mới. Giải thích vì sao loại khóa rồi DISTINCT chỉ còn 8 dòng không phải sửa lỗi nhân dòng. Nêu cách giữ một đầu ra truy vết bên cạnh phần trình bày gọn.

<details>
<summary>Gợi ý tự đối chiếu 5 bài</summary>

**Bài 1.** Khóa chứng từ gồm sáu trường ở mục 1.1. J_CUSTOMER nối system/client/company/customer; J_PRODUCT nối system/client/product; J_TEXT theo khách hàng đã match và lát tên vi. Cả ba left join, filter vi ở nhánh text. R04 có khách hàng và sản phẩm nhưng thiếu bản vi; R05 thiếu khách hàng nhưng có P02/category null; R06 thiếu customer ID và P99 chưa có chủ. Match flag dựa định danh bên phải, không dựa thuộc tính có thể null.

**Bài 2.** B mất R05/R06: 6 dòng, VND=1350000, USD=22500. C mất R06/R07: 6 dòng, VND=1050000, USD=22500. Loại khoản âm -2500 làm tổng USD tăng 2500. Dòng R05 bằng 0 chỉ bị bắt bằng sự hiện diện khóa/count và danh sách thiếu, không bằng tổng tiền.

**Bài 3.** D: 13 dòng, VND=2700000, USD=30000. R01/R02/R07 nhân hai theo hai tên của 0001; R03/R08 nhân hai theo hai tên của 0002; R04 chỉ có en nên một dòng; R05/R06 mỗi dòng một lần null bên phải. G: 10 dòng, VND=1200000, USD=30000 vì thêm bản R03 -150000 VND và R08 10000 USD. Khóa master 0002 không duy nhất; giữ HOLD và xác minh grain/phiên bản thay vì chọn một vùng tùy ý.

**Bài 4.** I: missing=1, extra=1, duplicateCopies=0, wrongPayload=0 theo quy ước oracle so payload chỉ tại khóa chung. J: missing=0, extra=0, duplicateCopies=0, wrongPayload=1. Có thể ghi: “Count và tổng theo currency khớp nhưng đối chiếu khóa/payload chưa đạt, giữ HOLD cho ca đang xét. Đây là kết quả fixture trong bộ nhớ, chưa xác minh runtime SAP.” Không cộng 1+1+1 giữa hai ca.

**Bài 5.** 9 dòng/9 khóa; VND=2350000, USD=20000. R01/R11 là hai khóa hợp lệ, không phải hai bản cùng sự kiện. Projection mất định danh làm chúng có vẻ giống nhau; DISTINCT xóa mất một giao dịch. Giữ view/bằng chứng chi tiết đủ khóa để kiểm, rồi tạo đầu ra trình bày theo hợp đồng khác nếu được yêu cầu, không dùng phần trình bày để chứng minh uniqueness nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao company được lọc ở đầu chứng từ nhưng vẫn phải nằm trong mapping khách hàng của lab?
2. R02 category=null có chứng minh J_PRODUCT không match không? Cần cột nào để kết luận?
3. Nếu chỉ xóa R05 thì tổng nào thay đổi, và cổng nào vẫn phải FAIL?
4. Trường hợp nào count/tổng đúng nhưng sai tập khóa, trường hợp nào cả tập khóa đúng nhưng thuộc tính sai?
5. Nếu người dùng yêu cầu vùng khách hàng tại ngày hạch toán thay vì ảnh hiện tại, dữ kiện nào của LAB_GV17 chưa đủ?
6. Một role chỉ thấy output đã expose có đồng nghĩa được xem mọi node và source không? Có nên bật expose chỉ để hoàn tất bài tập?
7. Có thể gọi việc tạo association là đã làm giàu sẵn các cột như một join không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Bên phải vẫn có customer 0001 ở US10; lọc trái không tự lọc quan hệ đúng ở phải. Mapping phải phản ánh đầy đủ grain được xác nhận.
2. Không. matchedProduct=P02 và productMatched=Y; category là thuộc tính còn thiếu. P99 mới không match trong fixture.
3. Cả tổng VND/USD giữ nguyên; còn 7 dòng và thiếu một khóa. Kiểm đầy đủ khóa phải FAIL.
4. I đổi document cho missing/extra trong khi count/tổng đúng; J đổi region làm sai payload trong khi tập khóa và tổng đúng.
5. Chưa có lịch sử hiệu lực chủ, quy tắc as-of và bằng chứng không chồng lấn/khoảng hở. Không tự suy ảnh quá khứ từ ảnh hiện tại.
6. Không. Quyền preview có phạm vi. Không mở expose chỉ để lách quyền; ghi phần bằng chứng chưa có và bàn giao cho người có thẩm quyền.
7. Không. Theo tài liệu SAP, join kết hợp dữ liệu theo mapping, còn association mô tả quan hệ để dùng khi cần. Bài này dựng đầu ra chi tiết bằng join, không khẳng định đã dựng mô hình ngữ nghĩa hoàn chỉnh.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt manifest, nguồn logic, client/company, khoảng ngày nửa mở và ngôn ngữ; không đối chiếu các ảnh dữ liệu khác mốc như cùng một chuẩn.
- [ ] Khóa output giữ đủ system/client/company/fiscalYear/document/item; mã có số 0 đầu là chuỗi và tên không thay khóa.
- [ ] Ba mapping phản ánh đầy đủ khóa master của lab; metadata thực tế phải được xác nhận riêng, không suy khóa chuẩn SAP từ fixture.
- [ ] Chứng từ ở bên trái của cả ba left join; chính sách 0 hoặc 1 match được kiểm từ dữ liệu, không dùng EXACT ONE để che thiếu hoặc trùng.
- [ ] Text được lọc vi trước join và dùng khách hàng đã match; không loại dòng không có tên, không fallback en ngoài hợp đồng.
- [ ] Output giữ mã nguồn, matched key, ba cờ và thuộc tính riêng; phân biệt P02/category null, P99 không có chủ và R06 thiếu mã.
- [ ] Sau từng join vẫn có 8 dòng/8 khóa ở ca đúng; đối chiếu hai phía không thiếu/thừa/lặp và không sai payload, không chỉ count.
- [ ] Tổng VND=1350000 và USD=20000 minor được kiểm riêng; số âm giữ nguyên dấu, R05 bằng 0 vẫn phải có mặt.
- [ ] Các ca B–J được thử độc lập; khóa master trùng, đổi khóa cùng tổng và sai region đều bị phát hiện thay vì chữa bằng DISTINCT.
- [ ] Ca K giữ 9 giao dịch hợp lệ và 9 khóa; đầu ra trình bày bỏ khóa không được dùng để chứng minh uniqueness nghiệp vụ.
- [ ] Phiếu bàn giao tách PASS logic, HOLD phân nhóm và SAP runtime NOT EXECUTED; ngoại lệ có phạm vi xử lý và điều kiện kiểm lại, không tự bịa thuộc tính.
- [ ] Ranh giới quyền, preview và design/runtime được ghi rõ; không import/deploy/expose/share hoặc dùng bí mật và dữ liệu thật để hoàn tất bài học.

## 8. Giới hạn và hướng sử dụng tiếp

Graphical view đã làm giàu chi tiết có thể trở thành một tầng trung gian để đội phân tích dùng tiếp. Tuy nhiên, thiết kế Fact, dimension, association và analytic model cần hợp đồng riêng. Tài liệu SAP phân biệt join kết hợp dữ liệu với association chuẩn bị quan hệ ngữ nghĩa; chỉ thêm đường association không đồng nghĩa mọi thuộc tính chủ đã xuất hiện trong tập đầu ra hiện tại. [SAP: Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md)

Bài không chọn chiến lược persistence, tuning hay phân quyền cho dữ liệu thật. Cũng không giả định một view tự giải quyết việc đồng bộ nhiều nguồn. Điều cần mang đi là: **mỗi dòng chứng từ phải có lý do tồn tại, mỗi thuộc tính chủ phải truy được về đúng khóa và mỗi ngoại lệ phải còn nhìn thấy**. Một tên đẹp hoặc một tổng đúng không thay thế được ba điều đó.

## Tài liệu tham khảo

Nguồn sản phẩm SAP chính thức đã đối chiếu ngày **17/12/2026**. Các bảng, số tiền, sơ đồ lab, thuật toán và tiêu chí PASS/HOLD là thiết kế học tập của bài, không phải fixture do SAP cung cấp. Khi áp dụng, mở lại tài liệu đúng release, loại space, metadata và quyền thực tế.

- [Creating a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-graphical-view-27efb47.md): loại editor và cấu trúc đầu ra.
- [Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md): join, mapping, cardinality và lưu ý nguồn được import.
- [Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md): biểu thức filter.
- [Reorder, Rename, and Exclude Columns in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reorder-rename-and-exclude-columns-in-a-graphical-view-b846d0d.md): projection và quản lý cột.
- [Create a Calculated Column in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-calculated-column-in-a-graphical-view-3897f48.md): cột tính và kiểu dữ liệu.
- [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): quyền preview và giới hạn phần hiển thị.
- [Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md): quy tắc kiểm khóa/quan hệ và các điều kiện khả dụng.
- [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time với runtime.
- [Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md): phạm vi của association so với join.
