# Xử lý dimension thay đổi theo thời gian hiệu lực

> **Trọng tâm bài học:** Một dimension có nhiều phiên bản chỉ trả lời đúng khi ngày chọn phiên bản và ảnh dữ liệu đã được chốt; cùng tổng tiền không chứng minh từng chứng từ được gán đúng vùng. **Nguyên tắc cốt lõi:** Phân biệt ngày từng fact D, ngày tham chiếu chung K và snapshot hiểu biết R, rồi kiểm đủ namespace, khoảng hiệu lực và payload trước khi kết luận cho sản phẩm.

## Mục tiêu học tập

- Phân biệt D, K, thời điểm biết tin và phạm vi kỳ fact bằng hợp đồng có thể kiểm.
- Thiết kế khóa thành viên, khóa phiên bản và predicate khoảng đúng quy ước biên.
- Tính số match, ngoại lệ và tổng theo currency khi dimension có gap, overlap hoặc thuộc tính NULL.
- Kiểm chứng việc bảo toàn từng fact, bao gồm dòng 0, và cầu nối phân nhóm sau sửa muộn.
- Lập hồ sơ snapshot trước/sau để tái lập đúng báo cáo hoặc ghi rõ phần không thể chứng minh.
- Viết quyết định PASS/HOLD/UNKNOWN tách logic fixture khỏi association, consumer và runtime chưa kiểm.

Một trung tâm chi phí được chuyển từ miền Bắc sang miền Nam có thể làm doanh thu tháng trước đổi nhóm mà không có chứng từ nào đổi tiền. Điều đó có thể đúng nếu người dùng đang hỏi “toàn bộ doanh thu thuộc cơ cấu ngày hôm nay”, nhưng sai nếu họ hỏi “doanh thu thuộc cơ cấu có hiệu lực tại ngày từng chứng từ”. Cả hai còn khác câu hỏi “báo cáo đã biết gì vào ngày khóa sổ trước khi nhận bản sửa muộn”.

Bài thuộc chương **Mô hình Datasphere** của module **SAP_DATA_ANALYTICS**. Mục đích là theo vết chứng từ, khóa và số tiền từ nguồn đến kết quả phân tích, trong phạm vi xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu với SAP Datasphere cùng các hệ thống SAP liên quan. Bài tập trung vào hợp đồng thời gian của dimension, không dạy lại toàn bộ mô hình sao hay cách vận hành luồng nạp.

**Ranh giới thực hành:** Toàn bộ mã nguồn, công ty, trung tâm, ngày và tiền trong bài là tổng hợp. Đoạn JavaScript chỉ đọc các hằng số và tính trong bộ nhớ; không truy cập SAP, không dùng tài khoản hay dữ liệu thật, không gọi API, không tạo bảng, không chạy truy vấn tenant và không triển khai cấu hình. Runbook là thiết kế kiểm chứng cho một môi trường được phép trong tương lai, không phải bằng chứng đã làm trên SAP.

## 1. Chốt ba câu hỏi thời gian trước khi chọn cách ghép

### 1.1 Hiệu lực nghiệp vụ không phải lúc hệ thống biết tin

Gọi `D` là ngày nghiệp vụ dùng để chọn phiên bản dimension. Trong tình huống này, chủ báo cáo chọn **postingDate của từng dòng fact**, không chọn ngày nhận dữ liệu. Ngày khác như documentDate, serviceDate hay ngày thanh toán chỉ được thay thế sau khi hợp đồng chỉ tiêu được sửa và kết quả được đánh giá lại.

Gọi `K` là một ngày tham chiếu chung do người xem chọn cho cả báo cáo. Nếu `K=2026-07-01`, mọi dòng được phân nhóm theo cơ cấu ngày đó, kể cả dòng có postingDate tháng 6 hoặc tháng 10. Đây là sản phẩm “cơ cấu tại K”, không phải “cơ cấu tại ngày từng fact”.

Gọi `R` là mã ảnh dimension đã chốt để tái lập phép tính. `R0` và `R1` có thể mô tả cùng lịch sử nghiệp vụ nhưng chứa các xác nhận khác nhau vì một bản sửa đến muộn. Trong bài, R là **snapshot tổng hợp được giữ riêng**, không phải tính năng time-travel tự động của SAP.

| Câu hỏi cần trả lời | Ngày chọn phiên bản | Ảnh dimension | Kết luận không được suy thêm |
|---|---|---|---|
| Tại ngày chứng từ, trung tâm thuộc vùng nào? | D của từng fact | R đã chốt | Không tự biết người lập báo cáo hồi trước đã có thông tin nào |
| Theo cơ cấu tại ngày tham chiếu, số liệu được phân loại thế nào? | K chung | R đã chốt | Không đồng nghĩa lọc fact chỉ còn chứng từ tại ngày K |
| Báo cáo trước khi biết bản sửa muộn đã hiển thị gì? | D hoặc K theo báo cáo cũ | Phải có R cũ và logic cũ | Không dựng lại được nếu chỉ còn bản đã sửa và không có lịch sử được lưu |
| Kết quả mới nhất sau xác nhận sửa muộn là gì? | D hoặc K theo hợp đồng mới | R mới được duyệt | Không được ghi đè lịch sử kết luận của báo cáo cũ |

Một tên cột `AS_OF_DATE` mơ hồ không đủ. Phiếu thiết kế cần viết rõ đó là **business reference date**, **ngày fact**, **cutoff nguồn** hay **knowledge snapshot**. Tránh dùng một biến cho cả bốn nghĩa rồi suy kết quả đúng chỉ vì truy vấn trả về dữ liệu.

### 1.2 Thời gian hiệu lực không phải bộ lọc kỳ báo cáo

Giả sử fact được chọn theo `2026-01-01 <= postingDate < 2027-01-01`. Đó là phạm vi chứng từ. Sau khi chọn fact, một dimension có thể được đánh giá tại D hoặc K tùy sản phẩm. Đổi K từ tháng 6 sang tháng 7 không mặc nhiên đổi tập fact năm 2026.

Ngược lại, nếu người dùng thật sự muốn thay cả kỳ fact và ngày tham chiếu dimension, phải khai báo hai tác động trong hợp đồng. Khi kiểm, so **tập khóa fact trước phân nhóm** để phân biệt thay phạm vi với đổi thuộc tính. Một tổng vùng đổi chưa cho biết loại thay đổi nào đã xảy ra.

### 1.3 Ba loại ngày trong ca sửa muộn

Trung tâm C10 được ghi nhận chuyển vùng từ 01/07 trong R0. Ngày 15/12, chủ dữ liệu xác nhận ngày hiệu lực đúng là 15/06. R1 chứa lịch sử đã sửa, nhưng không có nghĩa chuyển vùng diễn ra ngày 15/12.

- `validFrom=2026-06-15` trả lời lúc thay đổi có hiệu lực nghiệp vụ.
- `knownAt=2026-12-15T03:00:00Z` là thông tin của manifest tổng hợp, lúc xác nhận mới được ghi nhận trong tình huống.
- `reportExecutedAt` là lúc chạy báo cáo; nó không thay thế hai mốc trên.
- `postingDate` của fact vẫn giữ nguyên; sửa dimension không cho phép sửa chứng từ để làm kết quả khớp.

Nếu chỉ giữ R1, có thể tính lại lịch sử theo hiểu biết mới. Không thể từ đó khẳng định đã tái tạo báo cáo đúng như trước ngày 15/12. Đó là giới hạn dữ liệu cần ghi trong biên bản, không phải lỗi có thể sửa bằng một `ORDER BY loaded_at DESC`.

## 2. Đặt thiết kế vào đúng semantics của SAP Datasphere

### 2.1 Những điểm được tài liệu sản phẩm xác nhận

Trong Datasphere, xác định hai cột **Business Date - From/To** cùng kiểu Date hoặc chuỗi ngày phù hợp; có ngày hiệu lực trong khóa. SAP cảnh báo khoảng chồng lấn có thể gây lặp dữ liệu. Hai biên mặc định được tính bao gồm; thay biên cần annotation được tài liệu mô tả. [SAP: Enable Time-Dependency](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md)

Tài liệu dimension đặt **Semantic Usage=Dimension** và yêu cầu identifier cùng ngày bắt đầu hiệu lực khi có time-dependency. [SAP: Create a Dimension](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md)

Theo tài liệu time-dependency, analytic model dùng ngày hiện tại theo mặc định khi tiêu thụ. Một **reference date variable** cho phép chọn ngày khác để hiển thị thành viên dimension phụ thuộc thời gian. Không tự diễn giải nó thành phép ghép theo postingDate riêng của từng fact. [SAP: Create a Variable](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-variable-in-an-analytic-model-cdd8fa0.md)

Các nhận xét trên là mô tả sản phẩm; toàn bộ schema, tên trạng thái và cổng chấp nhận bên dưới là thiết kế học tập. Khi áp dụng thật, phải kiểm đúng loại object, phiên bản, đường association và consumer. Đặc biệt không mang hướng dẫn của Analytical Dataset đã deprecated sang analytic model mà không xác minh.

### 2.2 Hai đường triển khai cần kiểm riêng

**Đường A: association có time-dependency và ngày tham chiếu chung.** Hợp đồng chỉ rõ K, cách người xem chọn K, giá trị mặc định và ảnh dữ liệu được phục vụ. Màn preview và consumer phải được kiểm tại cùng K. Không chứng nhận đường này đáp ứng phân loại tại D nếu chưa có bằng chứng hành vi đó.

**Đường B: lớp enrichment rõ ràng theo ngày từng fact.** Thiết kế một phép đọc so namespace và D với khoảng hiệu lực; đầu ra phải giữ đúng grain fact và phân biệt số match. Trong bài, oracle minh họa đường B. Đây không phải khẳng định native association tự phát sinh SQL giống mã minh họa hoặc đã được cấu hình để dùng postingDate.

Nếu output đã chứa vùng được ghép tại D rồi lại thêm association dùng K và cho người xem chọn nhầm thuộc tính, hai cột có thể cùng tên “Vùng” nhưng khác nghĩa. Nên đặt tên nghiệp vụ rõ, chẳng hạn `RegionAtPostingDate` và `RegionAtReferenceDate`, hoặc chỉ đưa cột phù hợp sản phẩm vào lớp công bố.

### 2.3 Khóa phiên bản không thay khóa thành viên

Khóa một thành viên lab là `sourceSystem + client + company + center`. Khóa một dòng phiên bản thêm `validFrom`. Version label như `A1` chỉ giúp đọc, không thay thế việc kiểm đủ khóa và khoảng.

SAP yêu cầu khóa duy nhất, không NULL; representative key không thay toàn bộ compound key. [SAP: Set Key Columns](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md)

Với association thực tế, kiểm mapping theo semantics và trình biên tập hiện hành; không tự nối ngày fact bằng dấu bằng với validFrom để “đủ cột khóa”. Nối bằng như vậy chỉ tìm đúng ngày bắt đầu, không tìm mọi ngày trong khoảng. Mã center giống nhau ở VN10 và VN20 cũng không được coi là một thành viên.

## 3. Hợp đồng khoảng hiệu lực của fixture

### 3.1 Quy ước đóng hai biên

Lab chọn ngày lịch ISO `YYYY-MM-DD`, độ phân giải một ngày, biên **[from,to]**. Không có giờ hoặc chuyển múi giờ trong các khoảng này. Một phiên bản phù hợp khi `from <= D AND D <= to` và namespace bằng nhau. Đây là quy ước explicit của lab, đồng thời phù hợp với mặc định biên mà tài liệu SAP được dẫn mô tả; nếu tenant đổi annotation thì phải đổi oracle theo hợp đồng tương ứng.

Với hai phiên bản liên tiếp, nếu bản trước kết thúc 30/06 thì bản sau có thể bắt đầu 01/07 mà không chồng lấn. Nếu cả hai cùng chứa 01/07 thì ngày đó có hai match. Không áp dụng công thức `< to` của khoảng nửa mở lên dữ liệu có ngày kết thúc bao gồm mà không chuyển đổi có kiểm soát.

`9999-12-31` trong fixture là ngày kết thúc xa được thỏa thuận. Không cộng một ngày vào giá trị này để lấy biên exclusive vì có thể tràn miền ngày. NULL không được mặc nhiên đồng nghĩa vô hạn. Trường hợp nguồn thật dùng NULL hoặc ngày zero cần có bước chuẩn hóa được xác nhận, không tự đoán trong phép join.

### 3.2 Invariant cần chứng minh

1. Khóa, from, to có dữ liệu hợp lệ; from không sau to.
2. Không có hai dòng cùng khóa phiên bản trong một R.
3. Không có cặp khoảng của cùng thành viên chồng lấn theo đúng quy ước biên.
4. Coverage chỉ bắt buộc trên miền ngày đã cam kết. Một gap trước ngày thành viên ra đời có thể hợp lệ; gap tại ngày fact cần dùng vẫn phải được phát hiện.
5. Với mỗi fact cần enrichment, số phiên bản phù hợp là đúng một và thuộc tính bắt buộc đủ.
6. Fact không bị mất hoặc nhân qua enrichment; payload tiền, currency, khóa và ngày nguồn giữ nguyên.
7. Kiểm cả nhóm dimension và toàn tập; hai cách gán vùng có thể cùng tổng toàn công ty.

Kiểm khóa phiên bản duy nhất không đủ cho điều 3: hai bản có validFrom khác nhau vẫn có thể chồng lấn. Kiểm không overlap cũng chưa chứng minh có coverage: một ngày trống giữa hai khoảng vẫn không có match.

### 3.3 Trạng thái một dòng trong mô hình quan sát

| Số match tại ngày được hỏi | Trường hợp | Cách giữ bằng chứng | Cổng của sản phẩm cần vùng đầy đủ |
|---|---|---|---|
| 0, thành viên có lịch sử khác ngày | GAP | Giữ fact, namespace, ngày và lý do | HOLD |
| 0, không có thành viên trong R | NO_MEMBER | Giữ fact và ảnh R cần kiểm | HOLD |
| 1, region có giá trị | MATCHED | Giữ version/from/to/region cùng fact | Mới đạt cổng dòng |
| 1, region NULL | NULL_ATTR | Giữ version, phân biệt với không có member | HOLD |
| >1 | AMBIGUOUS | Giữ danh sách candidate ID, không chọn bản đầu | HOLD |

Đầu ra kiểm chứng giữ **một dòng chẩn đoán cho mỗi fact**, kể cả AMBIGUOUS. Nó không phải một fact table đã sạch để tổng hợp theo vùng. Danh sách candidate có thể đặt trong bằng chứng ngoại lệ; không biến từng candidate thành một giao dịch mới rồi cộng tiền.

### 3.4 Luồng quyết định để giữ đúng nghĩa thời gian

```mermaid
flowchart TD
    A["Chốt câu hỏi và tập fact F0"] --> B["Phân biệt D từng fact, K chung và snapshot R"]
    B --> C["Chọn một R và giữ đủ namespace"]
    C --> D["Kiểm kiểu ngày, khóa phiên bản và biên"]
    D --> E{"Khoảng hợp lệ và không mâu thuẫn?"}
    E -- Chưa --> H["Giữ bằng chứng ngoại lệ, không tự sửa khoảng"]
    E -- Có --> F["Đếm candidate theo ngày và khóa từng fact"]
    H --> F
    F --> G{"Đúng một match và đủ thuộc tính?"}
    G -- Không --> I["Giữ một dòng chẩn đoán và HOLD enrichment"]
    G -- Có --> J["So version, region và payload với expected"]
    I --> L["Giải thích vùng ảnh hưởng và lưu hồ sơ riêng"]
    J --> K{"Đủ khóa, tiền và phân nhóm đúng?"}
    K -- Không --> I
    K -- Có --> M["PASS riêng logic fixture cùng policy và R"]
    M --> L
    L --> N["Kiểm bằng chứng consumer, lịch sử và quyền riêng"]
```

Nhánh chẩn đoán không biến dimension lỗi thành dimension sạch. Với R0, oracle vẫn đi tiếp để giữ được F07 cùng hai candidate và F05 bằng 0; cổng sử dụng phân nhóm đầy đủ vẫn HOLD. Chỉ khi đúng policy, đúng R và các cổng dữ liệu đạt mới lập PASS cho phạm vi đã kiểm.

## 4. Bộ dữ liệu tổng hợp đầy đủ

### 4.1 Manifest và grain

Fact thuộc manifest `SYN_TD03_FACT_F0`: sourceSystem=`SYN_S4`, client=`100`, ledger=`0L`, fiscalYear=`2026`, item=`001` cho tất cả dòng. `document` được ghi trong bảng; mỗi document khác nhau. Grain là một dòng chứng từ; khóa đầy đủ gồm system/client/ledger/company/year/document/item. Mã có số 0 đầu là chuỗi.

Cả VN10 và VN20 nằm trong phạm vi học tập. Amount là **signed minor units đã có dấu**; VND scale 0, USD scale 2 được chủ fixture quy định. Không đổi dấu theo region, không cộng VND với USD và không làm tròn sau enrichment.

| ID | company | document | postingDate | center | currency | signedMinor |
|---|---|---|---|---|---|---:|
| F01 | VN10 | 000001 | 2026-06-14 | C10 | VND | 1000000 |
| F02 | VN10 | 000002 | 2026-06-15 | C10 | VND | -200000 |
| F03 | VN10 | 000003 | 2026-06-30 | C10 | VND | 300000 |
| F04 | VN10 | 000004 | 2026-07-01 | C10 | VND | 400000 |
| F05 | VN10 | 000005 | 2026-04-01 | C20 | VND | 0 |
| F06 | VN10 | 000006 | 2026-04-02 | C20 | VND | 250000 |
| F07 | VN10 | 000007 | 2026-09-20 | C30 | USD | 5000 |
| F08 | VN10 | 000008 | 2026-10-01 | C30 | USD | -500 |
| F09 | VN10 | 000009 | 2026-02-01 | C40 | VND | 150000 |
| F10 | VN10 | 000010 | 2026-03-01 | C50 | VND | 50000 |
| F11 | VN10 | 000011 | 2026-12-01 | C10 | USD | 12000 |
| F12 | VN20 | 000012 | 2026-06-30 | C10 | VND | 900000 |

Tổng độc lập: VND=`1000000-200000+300000+400000+0+250000+150000+50000+900000=2850000`; USD=`5000-500+12000=16500` minor. Số dòng và số khóa đều 12. F05 bằng 0 vẫn là chứng từ bắt buộc hiện diện.

### 4.2 Ảnh dimension R0

Mọi dòng dưới có sourceSystem=`SYN_S4`, client=`100`. R0 được chốt theo manifest `SYN_TD03_DIM_R0`, knownAt tổng hợp `2026-12-10T03:00:00Z`. NULL được ghi rõ, không phải chuỗi rỗng.

| version | company | center | from | to | region |
|---|---|---|---|---|---|
| A1 | VN10 | C10 | 2026-01-01 | 2026-06-30 | NORTH |
| A2 | VN10 | C10 | 2026-07-01 | 9999-12-31 | SOUTH |
| B1 | VN10 | C20 | 2026-01-01 | 2026-03-31 | EAST |
| B2 | VN10 | C20 | 2026-04-02 | 9999-12-31 | WEST |
| C1 | VN10 | C30 | 2026-01-01 | 2026-09-30 | CENTRAL |
| C2 | VN10 | C30 | 2026-09-15 | 9999-12-31 | EXPORT |
| D1 | VN20 | C10 | 2026-01-01 | 9999-12-31 | OUTSIDE |
| E1 | VN10 | C50 | 2026-01-01 | 9999-12-31 | NULL |

Không có C40 trong R0. D1 không phải dòng thừa: nó giúp chứng minh join cần company. C20 trống đúng 01/04; C30 chồng lấn 15/09–30/09; C50 có member nhưng thiếu thuộc tính bắt buộc. Không tự sửa các lỗi này trước khi người học nhìn thấy hậu quả.

### 4.3 Ảnh R1: chỉ sửa muộn ngày chuyển C10

Ngày 15/12 trong tình huống, chủ nguồn xác nhận C10 VN10 chuyển vùng từ 15/06, không phải 01/07. Manifest `SYN_TD03_DIM_R1`, knownAt=`2026-12-15T03:00:00Z`, giữ R0 nguyên vẹn và thay đúng:

- A1: to=`2026-06-14`, region NORTH không đổi.
- A2: from=`2026-06-15`, region SOUTH không đổi.
- B1, B2, C1, C2, D1, E1 giữ nguyên.

R1 không tự xử lý gap, overlap hoặc NULL khác. Nếu chỉ so tổng chung, R0 và R1 trông như nhau; nhưng F02/F03 phải đổi từ NORTH sang SOUTH. Hai dòng dịch chuyển ròng `-200000+300000=100000` VND, không phải tăng doanh thu 100000.

### 4.4 Ảnh R2: giả định đã xác nhận đầy đủ để nghiệm thu lại

Đây là **ca sửa độc lập theo xác nhận giả định**, không cho phép người học điền dữ liệu thật. Manifest `SYN_TD03_DIM_R2`, knownAt=`2026-12-16T03:00:00Z` được dựng từ R1 bằng các thay đổi:

| Dòng | Thay đổi được giả định có xác nhận | Vì sao cần ảnh mới |
|---|---|---|
| B2 | from từ 02/04 về 01/04 | Đóng gap đúng ngày F05 |
| C1 | to từ 30/09 về 14/09 | Không chồng C2 từ 15/09 |
| E1 | region từ NULL thành LOCAL | Không biến chưa biết thành nhãn đoán |
| G1 mới | VN10/C40, 01/01–9999-12-31, PARTNER | Bổ sung member được xác nhận, không dùng mã khác thay thế |

R2 giữ việc sửa C10 của R1. R2 có 9 phiên bản, không có overlap trong tập và phủ mọi ngày fact được yêu cầu. Điều này không chứng minh coverage cho mọi ngày, mọi center ngoài fixture.

## 5. Tự tính trước khi xem oracle

### 5.1 Phân loại tại ngày từng fact

| Fact | R0 tại D | R1 tại D | R2 tại D |
|---|---|---|---|
| F01 | A1/NORTH | A1/NORTH | A1/NORTH |
| F02 | A1/NORTH | A2/SOUTH | A2/SOUTH |
| F03 | A1/NORTH | A2/SOUTH | A2/SOUTH |
| F04 | A2/SOUTH | A2/SOUTH | A2/SOUTH |
| F05 | GAP | GAP | B2/WEST |
| F06 | B2/WEST | B2/WEST | B2/WEST |
| F07 | AMBIGUOUS C1,C2 | AMBIGUOUS C1,C2 | C2/EXPORT |
| F08 | C2/EXPORT | C2/EXPORT | C2/EXPORT |
| F09 | NO_MEMBER | NO_MEMBER | G1/PARTNER |
| F10 | E1/NULL_ATTR | E1/NULL_ATTR | E1/LOCAL |
| F11 | A2/SOUTH | A2/SOUTH | A2/SOUTH |
| F12 | D1/OUTSIDE | D1/OUTSIDE | D1/OUTSIDE |

R0/R1 có 9 dòng match đúng một phiên bản, trong đó 8 dòng có region và 1 NULL_ATTR. Còn 1 GAP, 1 NO_MEMBER, 1 AMBIGUOUS. Số dòng chẩn đoán vẫn là 12, số tiền giữ nguyên. Vì hợp đồng sản phẩm cần vùng đầy đủ, cổng enrichment của R0/R1 là HOLD.

R2 có 12 MATCHED, 0 ngoại lệ. Chỉ được ghi PASS cho logic và fixture R2 sau khi so từng payload với expected độc lập; chưa được kết luận tenant đã hoạt động đúng.

### 5.2 Tổng nhóm R2 và cầu nối R0 sang R1

| region R2 | VND minor | USD minor |
|---|---:|---:|
| NORTH | 1000000 | 0 |
| SOUTH | 500000 | 12000 |
| WEST | 250000 | 0 |
| EXPORT | 0 | 4500 |
| PARTNER | 150000 | 0 |
| LOCAL | 50000 | 0 |
| OUTSIDE | 900000 | 0 |
| Tổng từng currency | 2850000 | 16500 |

Các ô 0 trong bảng nhóm là kết quả tổng hợp của fixture, không phải thay thế NULL thuộc tính trong R0. Không cộng hai cột tổng thành một số tiền.

Ở R0, NORTH VND=`1100000`; SOUTH VND=`400000`. Sang R1, NORTH=`1000000`; SOUTH=`500000`. Cầu nối `NORTH -100000`, `SOUTH +100000`, tổng thay đổi 0. Hai dòng dịch chuyển là F02/F03, không phải một chứng từ điều chỉnh 100000 mới được tạo.

### 5.3 Hai truy vấn khác nghĩa nhưng đều có thể đúng theo hợp đồng riêng

Với K chung `2026-07-01` trên R0, C10 VN10 đều là SOUTH; C20 tại K là WEST; C30 tại K là CENTRAL. Khi vẫn giữ toàn bộ fact F0, kết quả này khác phép ghép tại D:

- F01 chuyển NORTH→SOUTH dù postingDate 14/06 không đổi.
- F05 tại K match WEST, dù theo D=01/04 có gap trong R0.
- F07 tại K chỉ match C1/CENTRAL, trong khi theo D có hai candidate.
- F08 tại K là CENTRAL thay vì EXPORT.
- F09 và F10 vẫn còn ngoại lệ; K không tự tạo master hoặc region.

Không dùng việc F07 hết lặp ở K để tuyên bố overlap nguồn đã được sửa. Nó chỉ cho biết điểm K được hỏi không rơi vào vùng chồng lấn.

### 5.4 Các cách làm sai cần định lượng

Nếu join trực tiếp mọi candidate của R0 tại D, rồi left join để giữ dòng không match, F07 tạo hai dòng. Có 13 dòng và USD=`21500`, cao hơn chuẩn 5000; VND vẫn 2850000. Nếu dùng inner join, mất F05 và F09 nhưng F07 vẫn nhân: còn 11 dòng; VND=2700000; USD=21500.

Nếu lọc mất riêng F05 bằng 0, tổng tiền không đổi nhưng chỉ còn 11 khóa. Nếu chọn C1 hoặc C2 bằng `ROW_NUMBER` để có một dòng F07, count và tổng có thể đúng nhưng assignment được đoán, không phải đã xử lý mâu thuẫn.

Nếu quên company trong predicate, các fact C10 của VN10 còn nhìn thấy D1 của VN20 và ngược lại. Không chữa bằng `DISTINCT region`, chọn region có tên ngắn nhất, hay tăng giá trị declared cardinality. Cần sửa miền định danh rồi đo lại số match.

## 6. Oracle tự chứa: tính trong bộ nhớ, không phải SAP runtime

Sao chép nguyên khối sau vào một trình chạy JavaScript cục bộ được phép. Khối không có network, filesystem hay thư viện bên ngoài. Nó kiểm các hằng số tổng hợp, không sinh câu lệnh sửa dữ liệu. `knownAt` chỉ ở manifest minh họa; thuật toán không mô phỏng một kho bitemporal hay cơ chế versioning nội bộ SAP.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const copy = x => JSON.parse(JSON.stringify(x));
const base = {system:'SYN_S4',client:'100',ledger:'0L',year:'2026',item:'001'};
const rawFacts = [
 ['F01','VN10','000001','2026-06-14','C10','VND',1000000],
 ['F02','VN10','000002','2026-06-15','C10','VND',-200000],
 ['F03','VN10','000003','2026-06-30','C10','VND',300000],
 ['F04','VN10','000004','2026-07-01','C10','VND',400000],
 ['F05','VN10','000005','2026-04-01','C20','VND',0],
 ['F06','VN10','000006','2026-04-02','C20','VND',250000],
 ['F07','VN10','000007','2026-09-20','C30','USD',5000],
 ['F08','VN10','000008','2026-10-01','C30','USD',-500],
 ['F09','VN10','000009','2026-02-01','C40','VND',150000],
 ['F10','VN10','000010','2026-03-01','C50','VND',50000],
 ['F11','VN10','000011','2026-12-01','C10','USD',12000],
 ['F12','VN20','000012','2026-06-30','C10','VND',900000]
];
const facts = rawFacts.map(([id,company,document,date,center,currency,minor]) =>
 ({...base,id,company,document,date,center,currency,minor}));
const rawDim = [
 ['A1','VN10','C10','2026-01-01','2026-06-30','NORTH'],
 ['A2','VN10','C10','2026-07-01','9999-12-31','SOUTH'],
 ['B1','VN10','C20','2026-01-01','2026-03-31','EAST'],
 ['B2','VN10','C20','2026-04-02','9999-12-31','WEST'],
 ['C1','VN10','C30','2026-01-01','2026-09-30','CENTRAL'],
 ['C2','VN10','C30','2026-09-15','9999-12-31','EXPORT'],
 ['D1','VN20','C10','2026-01-01','9999-12-31','OUTSIDE'],
 ['E1','VN10','C50','2026-01-01','9999-12-31',null]
];
const r0 = rawDim.map(([version,company,center,from,to,region]) =>
 ({system:'SYN_S4',client:'100',version,company,center,from,to,region}));
const r1 = copy(r0);
r1.find(x=>x.version==='A1').to='2026-06-14';
r1.find(x=>x.version==='A2').from='2026-06-15';
const r2 = copy(r1);
r2.find(x=>x.version==='B2').from='2026-04-01';
r2.find(x=>x.version==='C1').to='2026-09-14';
r2.find(x=>x.version==='E1').region='LOCAL';
r2.push({system:'SYN_S4',client:'100',version:'G1',company:'VN10',center:'C40',
 from:'2026-01-01',to:'9999-12-31',region:'PARTNER'});
const manifests = [
 {id:'SYN_TD03_DIM_R0',knownAt:'2026-12-10T03:00:00Z'},
 {id:'SYN_TD03_DIM_R1',knownAt:'2026-12-15T03:00:00Z'},
 {id:'SYN_TD03_DIM_R2',knownAt:'2026-12-16T03:00:00Z'}
];
const nonempty = x => typeof x==='string' && x.length>0 && x.trim()===x;
function day(x) {
 assert(typeof x==='string' && /^\d{4}-\d{2}-\d{2}$/.test(x),'DATE_FORMAT');
 const z=new Date(x+'T00:00:00Z');
 assert(Number.isFinite(z.getTime()) && z.toISOString().slice(0,10)===x,'DATE_VALUE');
 return x;
}
function nextDay(x) {
 day(x); if(x==='9999-12-31') return null;
 const z=new Date(x+'T00:00:00Z'); z.setUTCDate(z.getUTCDate()+1);
 return z.toISOString().slice(0,10);
}
const memberKey = x => JSON.stringify([x.system,x.client,x.company,x.center]);
const versionKey = x => JSON.stringify([x.system,x.client,x.company,x.center,x.from]);
const factKey = x => JSON.stringify([x.system,x.client,x.ledger,x.company,
 x.year,x.document,x.item]);
const sameMember = (f,d,omitCompany=false) => f.system===d.system &&
 f.client===d.client && (omitCompany || f.company===d.company) && f.center===d.center;
const contains = (v,d) => v.from<=d && d<=v.to;
function checkFacts(fs) {
 const seen=new Set();
 for(const f of fs) {
  for(const p of ['system','client','ledger','company','year','document','item','center'])
   assert(nonempty(f[p]),'FACT_KEY_OR_MEMBER');
  day(f.date); assert(['VND','USD'].includes(f.currency),'FACT_CURRENCY');
  assert(Number.isSafeInteger(f.minor),'FACT_AMOUNT');
  const k=factKey(f); assert(!seen.has(k),'DUPLICATE_FACT_KEY'); seen.add(k);
 }
}
function checkDimension(ds) {
 const seen=new Set();
 for(const d of ds) {
  for(const p of ['system','client','company','center','version'])
   assert(nonempty(d[p]),'DIM_KEY');
  day(d.from); day(d.to); assert(d.from<=d.to,'REVERSED_INTERVAL');
  assert(d.region===null || nonempty(d.region),'DIM_REGION_TYPE');
  const k=versionKey(d); assert(!seen.has(k),'DUPLICATE_VERSION_KEY'); seen.add(k);
 }
 const overlaps=[], gaps=[];
 for(let i=0;i<ds.length;i++) for(let j=i+1;j<ds.length;j++) {
  const a=ds[i],b=ds[j]; if(memberKey(a)!==memberKey(b)) continue;
  if(a.from<=b.to && b.from<=a.to) overlaps.push([a.version,b.version].sort());
 }
 const groups=new Map();
 for(const d of ds) { const k=memberKey(d); if(!groups.has(k))groups.set(k,[]); groups.get(k).push(d); }
 for(const list of groups.values()) {
  list.sort((a,b)=>a.from.localeCompare(b.from));
  let coveredTo=list[0].to;
  for(let i=1;i<list.length;i++) {
   const d=list[i], after=nextDay(coveredTo);
   if(after!==null && after<d.from) gaps.push({member:memberKey(d),from:after,before:d.from});
   if(d.to>coveredTo) coveredTo=d.to;
  }
 }
 return {overlaps:overlaps.sort(),gaps};
}
function enrich(fs,ds,keyDate=null,omitCompany=false) {
 checkFacts(fs); checkDimension(ds); if(keyDate!==null)day(keyDate);
 return fs.map(f=>{
  const q=keyDate===null?f.date:keyDate;
  const members=ds.filter(d=>sameMember(f,d,omitCompany));
  const matches=members.filter(d=>contains(d,q));
  const status=matches.length===0?(members.length?'GAP':'NO_MEMBER'):
   matches.length>1?'AMBIGUOUS':matches[0].region===null?'NULL_ATTR':'MATCHED';
  return {...f,queryDate:q,candidates:matches.map(x=>x.version).sort(),status,
   version:matches.length===1?matches[0].version:null,
   region:matches.length===1?matches[0].region:null};
 });
}
function totals(rows) {
 const z={VND:0,USD:0};
 for(const r of rows) { assert(Number.isSafeInteger(r.minor),'TOTAL_BAD_AMOUNT'); z[r.currency]+=r.minor; }
 return z;
}
function statusCounts(rows) {
 const z={MATCHED:0,GAP:0,NO_MEMBER:0,NULL_ATTR:0,AMBIGUOUS:0};
 for(const r of rows)z[r.status]++; return z;
}
function groupTotals(rows) {
 const m=new Map();
 for(const r of rows) {
  assert(r.status==='MATCHED','NOT_FULLY_ENRICHED');
  const k=r.region+'/'+r.currency; m.set(k,(m.get(k)||0)+r.minor);
 }
 return Object.fromEntries([...m].sort(([a],[b])=>a.localeCompare(b)));
}
function expected(list,fs=facts) {
 assert(list.length===fs.length,'EXPECTED_LENGTH');
 return fs.map((f,i)=>({...f,queryDate:f.date,status:list[i][0],version:list[i][1],
  region:list[i][2],candidates:list[i][3]}));
}
const e0 = expected([
 ['MATCHED','A1','NORTH',['A1']],['MATCHED','A1','NORTH',['A1']],
 ['MATCHED','A1','NORTH',['A1']],['MATCHED','A2','SOUTH',['A2']],
 ['GAP',null,null,[]],['MATCHED','B2','WEST',['B2']],
 ['AMBIGUOUS',null,null,['C1','C2']],['MATCHED','C2','EXPORT',['C2']],
 ['NO_MEMBER',null,null,[]],['NULL_ATTR','E1',null,['E1']],
 ['MATCHED','A2','SOUTH',['A2']],['MATCHED','D1','OUTSIDE',['D1']]
]);
const e1=copy(e0);
for(const i of [1,2])Object.assign(e1[i],{version:'A2',region:'SOUTH',candidates:['A2']});
const e2=copy(e1);
Object.assign(e2[4],{status:'MATCHED',version:'B2',region:'WEST',candidates:['B2']});
Object.assign(e2[6],{status:'MATCHED',version:'C2',region:'EXPORT',candidates:['C2']});
Object.assign(e2[8],{status:'MATCHED',version:'G1',region:'PARTNER',candidates:['G1']});
Object.assign(e2[9],{status:'MATCHED',version:'E1',region:'LOCAL',candidates:['E1']});
function compare(actual,exp) {
 checkFacts(actual); checkFacts(exp);
 const a=new Map(actual.map(x=>[factKey(x),x])),e=new Map(exp.map(x=>[factKey(x),x]));
 const missing=[...e.keys()].filter(k=>!a.has(k)), extra=[...a.keys()].filter(k=>!e.has(k));
 const fields=['system','client','ledger','company','year','document','item','date',
  'center','currency','minor','queryDate','status','version','region','candidates'];
 const changed=[...e.keys()].filter(k=>a.has(k) && fields.some(p=>!same(a.get(k)[p],e.get(k)[p])));
 return {missing:missing.length,extra:extra.length,changed:changed.length};
}
function mustThrow(fn,label) { let failed=false; try{fn();}catch{failed=true;} assert(failed,label); }
const d0=checkDimension(r0),d1=checkDimension(r1),d2=checkDimension(r2);
assert(same(d0.overlaps,[['C1','C2']]),'OVERLAP_R0');
assert(d0.gaps.length===1 && d0.gaps[0].from==='2026-04-01' && d0.gaps[0].before==='2026-04-02','GAP_R0');
assert(d1.overlaps.length===1 && d1.gaps.length===1,'R1_NOT_MAGIC_CLEANUP');
assert(d2.overlaps.length===0 && d2.gaps.length===0 && r2.length===9,'R2_INTERVALS');
const a0=enrich(facts,r0),a1=enrich(facts,r1),a2=enrich(facts,r2);
const clean={missing:0,extra:0,changed:0};
assert(same(compare(a0,e0),clean),'R0_PAYLOAD');
assert(same(compare(a1,e1),clean),'R1_PAYLOAD');
assert(same(compare(a2,e2),clean),'R2_PAYLOAD');
assert(same(statusCounts(a0),{MATCHED:8,GAP:1,NO_MEMBER:1,NULL_ATTR:1,AMBIGUOUS:1}),'STATUS_R0');
assert(same(statusCounts(a1),statusCounts(a0)),'STATUS_R1');
assert(same(statusCounts(a2),{MATCHED:12,GAP:0,NO_MEMBER:0,NULL_ATTR:0,AMBIGUOUS:0}),'STATUS_R2');
for(const a of [facts,a0,a1,a2])assert(same(totals(a),{VND:2850000,USD:16500}),'TOTALS');
assert(same(groupTotals(a2),{
 'EXPORT/USD':4500,'LOCAL/VND':50000,'NORTH/VND':1000000,'OUTSIDE/VND':900000,
 'PARTNER/VND':150000,'SOUTH/USD':12000,'SOUTH/VND':500000,'WEST/VND':250000
}),'R2_GROUPS');
mustThrow(()=>groupTotals(a0),'NO_GROUP_CERTIFICATE_ON_BAD_ENRICHMENT');
assert(compare(a1,e0).changed===2,'LATE_CORRECTION_TWO_FACTS');
const regionTotal=(rows,region,currency)=>rows.filter(x=>x.status==='MATCHED' &&
 x.region===region && x.currency===currency).reduce((s,x)=>s+x.minor,0);
assert(regionTotal(a0,'NORTH','VND')===1100000 && regionTotal(a1,'NORTH','VND')===1000000,'NORTH_BRIDGE');
assert(regionTotal(a0,'SOUTH','VND')===400000 && regionTotal(a1,'SOUTH','VND')===500000,'SOUTH_BRIDGE');
const k=enrich(facts,r0,'2026-07-01');
assert(k[0].region==='SOUTH' && k[4].region==='WEST' && k[6].region==='CENTRAL' &&
 k[7].region==='CENTRAL','REFERENCE_DATE_NOT_FACT_DATE');
assert(k[8].status==='NO_MEMBER' && k[9].status==='NULL_ATTR','REFERENCE_DATE_NOT_FIX');
// Mô hình join thô: dùng riêng để nhìn multiplicity, không dùng như kết quả sạch.
function rawJoin(fs,ds,left=true) {
 const z=[];
 for(const f of fs) {
  const ms=ds.filter(d=>sameMember(f,d) && contains(d,f.date));
  if(ms.length)for(const d of ms)z.push({...f,region:d.region});
  else if(left)z.push({...f,region:null});
 }
 return z;
}
const left=rawJoin(facts,r0),inner=rawJoin(facts,r0,false);
assert(left.length===13 && same(totals(left),{VND:2850000,USD:21500}),'RAW_LEFT');
assert(inner.length===11 && same(totals(inner),{VND:2700000,USD:21500}),'RAW_INNER');
const boundary=copy(r0); boundary.find(x=>x.version==='A1').to='2026-07-01';
assert(enrich(facts,boundary)[3].status==='AMBIGUOUS','INCLUSIVE_BOUNDARY_OVERLAP');
const halfFix=copy(r0); halfFix.find(x=>x.version==='A2').from='2026-06-15';
assert(enrich(facts,halfFix)[1].status==='AMBIGUOUS' &&
 enrich(facts,halfFix)[2].status==='AMBIGUOUS','HALF_CORRECTION_OVERLAP');
assert(r0.filter(d=>sameMember(facts[2],d) && d.from<=facts[2].date && facts[2].date<d.to).length===0,
 'WRONG_EXCLUSIVE_DROPS_VALID_END');
const noCompany=enrich(facts,r0,null,true);
assert(noCompany[0].status==='AMBIGUOUS' && noCompany[11].status==='AMBIGUOUS','NAMESPACE');
const lostZero=a2.filter(f=>f.id!=='F05');
assert(same(totals(lostZero),totals(a2)) && compare(lostZero,e2).missing===1,'LOST_ZERO');
const wrongPayload=copy(a2); wrongPayload[0].minor+=100; wrongPayload[3].minor-=100;
assert(same(totals(wrongPayload),totals(a2)) && compare(wrongPayload,e2).changed===2,'COMPENSATING');
const wrongRegion=copy(a2); wrongRegion[0].region='SOUTH';
assert(same(totals(wrongRegion),totals(a2)) && compare(wrongRegion,e2).changed===1,'REGION_NOT_TOTAL');
const fakePick=copy(a0); Object.assign(fakePick[6],{status:'MATCHED',version:'C2',region:'EXPORT',candidates:['C2']});
assert(compare(fakePick,e0).changed===1,'FIRST_PICK_DOES_NOT_REPAIR');
const invalid=copy(r0); invalid[0].from='2026-02-30';
mustThrow(()=>checkDimension(invalid),'INVALID_DATE_REJECTED');
const reversed=copy(r0); reversed[0].from='2027-01-01';
mustThrow(()=>checkDimension(reversed),'REVERSED_REJECTED');
mustThrow(()=>checkDimension([...r0,copy(r0[0])]),'DUPLICATE_VERSION_REJECTED');
mustThrow(()=>checkDimension([...r0,...r1]),'SNAPSHOTS_NOT_UNIONED');
const nullFact=copy(facts); nullFact[0].minor=null;
mustThrow(()=>enrich(nullFact,r2),'NULL_AMOUNT_NOT_ZERO');
const badFact=copy(facts); badFact[0].date='2026-13-01';
mustThrow(()=>enrich(badFact,r2),'FACT_DATE_REJECTED');
mustThrow(()=>enrich([...facts,copy(facts[0])],r2),'FACT_DUPLICATE_REJECTED');
assert(a0[9].candidates.length===1 && a0[8].candidates.length===0,'NULL_ATTR_NOT_NO_MEMBER');
assert(r0[0].to==='2026-06-30' && r0[1].from==='2026-07-01','R0_PRESERVED');
assert(nextDay('9999-12-31')===null,'NO_SENTINEL_OVERFLOW');
assert(same(manifests.map(x=>x.id),['SYN_TD03_DIM_R0','SYN_TD03_DIM_R1','SYN_TD03_DIM_R2']),'MANIFESTS');
console.log('R0/R1: rows=12 matched=8 gap=1 noMember=1 nullAttr=1 ambiguous=1');
console.log('R2: rows=12 matched=12 VND=2850000 USD=16500 minor');
console.log('RAW_R0: left13 VND2850000 USD21500; inner11 VND2700000 USD21500');
console.log('ALL_SYNTHETIC_TEMPORAL_ASSERTIONS_PASSED');
```

### 6.1 Cách đọc kết quả

Dòng `ALL_SYNTHETIC_TEMPORAL_ASSERTIONS_PASSED` chỉ xuất hiện khi mọi assertion trong khối đạt. Nó không nói R0 sạch; ngược lại oracle xác nhận R0 phải có đúng bốn loại ngoại lệ như đề. Một phép thử âm đạt nghĩa là lỗi cài vào đã bị phát hiện, không phải dữ liệu lỗi được chấp nhận.

Expected được khai báo theo danh sách fact và gán vùng tường minh, không lấy từ chính hàm `enrich`. Các totals và nhóm cuối cũng là hằng số độc lập. Đổi predicate nhưng không đổi expected phải làm assertion thất bại ở ca liên quan. Nếu người học sửa cả thuật toán và expected để chúng khớp, cần quay lại hợp đồng và bảng đầu vào để kiểm độc lập.

`checkDimension` báo mọi cặp overlap và gap giữa các khoảng đã có; nó không tự lấp gap, không quyết định ngày ra đời của thành viên, không tự xem from/to hợp lệ là đủ để công bố. `enrich` vẫn tạo chẩn đoán cho tập có overlap để quan sát đúng F07; một pipeline sản phẩm có thể chọn chặn toàn batch sớm hơn. Đó là lựa chọn cổng vận hành cần viết rõ, không phải khác biệt số học.

### 6.2 Giới hạn của oracle

- Chỉ xét ngày lịch; không mô phỏng timestamp có độ chính xác giây/phần giây, lịch nhà máy hay múi giờ nghiệp vụ.
- Dùng số nguyên trong miền an toàn cho bộ số nhỏ; không thay thế DECIMAL và chính sách overflow của HANA.
- Không mô phỏng optimizer, association runtime, cache, persistence, quyền hay story SAP Analytics Cloud.
- Giữ ba snapshot bằng mảng riêng; không chứng minh transactional update, concurrent readers hoặc tự động lưu lịch sử đã biết.
- Không mô phỏng dimension nhiều thuộc tính mỗi thuộc tính có lịch hiệu lực riêng; trường hợp đó cần giao các khoảng và kiểm theo grain kết quả.
- Không giải quyết phân quyền lịch sử. Người có quyền đọc fact không mặc nhiên được xem mọi phiên bản master hoặc manifest cũ.
- Pairwise overlap O(n²) phù hợp fixture nhỏ; không phải đề xuất kéo toàn bộ dimension thật về máy để kiểm.

## 7. Thiết kế phép đọc kiểm chứng khi chuyển sang một mô hình thật

Phần này là **blueprint read-only**, không có lệnh chạy trong tenant. Tên `DIM_SNAPSHOT` và `FACT_SNAPSHOT` là tên tổng hợp; cú pháp phải được người có quyền kiểm trong đúng môi trường. Chưa có xác nhận HANA runtime cho các truy vấn dưới đây.

### 7.1 Kiểm khoảng trước khi join với fact

Trước hết chốt một R duy nhất rồi kiểm khóa và kiểu ngày. Nếu nguồn chứa chuỗi ngày, không để phép so chuỗi tùy định dạng quyết định hiệu lực. Giá trị dạng ISO trong oracle so được theo thứ tự từ điển vì đã qua kiểm strict; không suy ra mọi chuỗi như `1/7/2026` đều so đúng.

Blueprint phát hiện cặp overlap theo quy ước biên bao gồm, sau khi khóa phiên bản đã được xác nhận duy nhất:

```sql
-- Blueprint read-only; tên và dữ liệu tổng hợp, chưa chạy trên SAP.
SELECT a.SOURCE_SYSTEM, a.CLIENT, a.COMPANY, a.CENTER,
       a.VALID_FROM AS A_FROM, a.VALID_TO AS A_TO,
       b.VALID_FROM AS B_FROM, b.VALID_TO AS B_TO
FROM DIM_SNAPSHOT a
JOIN DIM_SNAPSHOT b
  ON a.SOURCE_SYSTEM = b.SOURCE_SYSTEM
 AND a.CLIENT = b.CLIENT
 AND a.COMPANY = b.COMPANY
 AND a.CENTER = b.CENTER
 AND a.VALID_FROM < b.VALID_FROM
 AND a.VALID_FROM <= b.VALID_TO
 AND b.VALID_FROM <= a.VALID_TO
WHERE a.SNAPSHOT_ID = :P_R
  AND b.SNAPSHOT_ID = :P_R;
```

Điều kiện `a.VALID_FROM < b.VALID_FROM` loại cặp đối xứng, không thay phép kiểm duplicate key trước đó: hai dòng cùng from phải bị bắt ở cổng khóa. Không viết `NOT BETWEEN` với NULL rồi cho mọi dòng UNKNOWN biến mất. Ghi riêng invalid key/date, duplicate-version, overlap và coverage tại các ngày fact.

### 7.2 Đếm candidate theo đúng grain fact

Chỉ cần một dòng tiền bị nhân hai lần là tổng bị sai, nhưng có nhiều tình huống tổng vẫn không đổi. Vì vậy cần kiểm từng khóa fact và số candidate. Blueprint sau chỉ đếm ứng viên, chưa tạo sản phẩm sạch:

```sql
-- Blueprint read-only; COUNT cột version key sau khi key đã NOT NULL.
SELECT f.SOURCE_SYSTEM, f.CLIENT, f.LEDGER, f.COMPANY,
       f.FISCAL_YEAR, f.DOCUMENT, f.ITEM,
       COUNT(d.VALID_FROM) AS MATCH_COUNT
FROM FACT_SNAPSHOT f
LEFT JOIN DIM_SNAPSHOT d
  ON d.SNAPSHOT_ID = :P_R
 AND d.SOURCE_SYSTEM = f.SOURCE_SYSTEM
 AND d.CLIENT = f.CLIENT
 AND d.COMPANY = f.COMPANY
 AND d.CENTER = f.CENTER
 AND d.VALID_FROM <= f.POSTING_DATE
 AND f.POSTING_DATE <= d.VALID_TO
WHERE f.SNAPSHOT_ID = :P_F
GROUP BY f.SOURCE_SYSTEM, f.CLIENT, f.LEDGER, f.COMPANY,
         f.FISCAL_YEAR, f.DOCUMENT, f.ITEM;
```

Không dùng `COUNT(*)` để đếm số match ở left join vì dòng không match vẫn có một hàng đầu ra. Cũng không đếm `region` nếu region được phép NULL: F10 có một version nhưng region NULL, phải ra match count=1 rồi kiểm thuộc tính riêng.

Sau bảng match count, thiết kế đầu ra chẩn đoán một dòng mỗi fact hoặc bảng fact giữ nguyên kết hợp bảng ngoại lệ. Nếu cần danh sách candidate, lưu chúng ở grain fact–version và không lấy bảng đó làm nguồn SUM amount mà không có cổng multiplicity.

### 7.3 Kiểm đầu ra không chỉ bằng tổng

Một phép kiểm đầy đủ cho output tại D cần nối được:

1. Manifest fact F0 và dimension R, schema/rule version, vai trò hoặc audience dùng để đọc.
2. Đúng tập khóa fact: không thiếu/thừa/lặp, bao gồm dòng bằng 0.
3. Nguyên trạng amount/currency/postingDate/center ở mỗi khóa.
4. Số candidate, version được chọn, from/to và region đúng expected.
5. Tổng tiền theo currency và nhóm region, kèm số fact trong từng nhóm.
6. Ngoại lệ GAP/NO_MEMBER/NULL_ATTR/AMBIGUOUS riêng; không cộng chúng thành “số dòng mất” khi fact vẫn được giữ.
7. Cổng quyền và công bố độc lập với kết quả số học.

SAP có khung **Data Validation** cho các quy tắc dữ liệu; khả năng chạy phụ thuộc nguồn và điều kiện của view. Kết quả đó không nên bị đọc thành bảo đảm cho mọi invariant temporal do bài tự đặt. [SAP: Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md)

## 8. Xử lý sửa muộn và phục hồi kết quả có kiểm soát

### 8.1 Sửa một khoảng thường ảnh hưởng ít nhất hai biên

Đổi A2.from về 15/06 nhưng để A1.to ở 30/06 tạo overlap 15/06–30/06. Đây là lý do một yêu cầu “đổi ngày hiệu lực” cần ảnh trước/sau của cả dãy phiên bản cùng member, không chỉ một cell của một row.

Trong R1, cặp A1/A2 được sửa đồng bộ ở mô hình snapshot: A1 kết thúc 14/06 và A2 bắt đầu 15/06. Điều này không phải hướng dẫn cập nhật từng row trên bảng dùng chung. Nếu hai cập nhật thật có thể bị consumer nhìn thấy dở dang, cần cơ chế công bố nhất quán đã được thiết kế và cho phép, không dùng oracle làm bằng chứng giao dịch nguyên tử.

### 8.2 Tìm phạm vi ảnh hưởng bằng khóa và cửa sổ, không bằng tổng

Vùng nghi bị ảnh hưởng của R0→R1 là VN10/C10 trong 15/06–30/06. Trong F0, tập ảnh hưởng đúng là F02/F03. Nhưng việc chỉ truy vấn cửa sổ này không tự chứng minh ngoài cửa sổ được giữ nguyên: cần kiểm diff dimension và kiểm output ngoài vùng bất biến theo hợp đồng.

Hồ sơ nên có:

- Khóa member, khoảng cũ/mới, nguyên nhân và người xác nhận được phép.
- Manifest trước/sau và cách giữ báo cáo đã phát hành nếu có.
- Tập fact bị ảnh hưởng, count, tổng theo currency và thay đổi phân nhóm.
- Kiểm không mất hoặc nhân fact, không đổi amount, không đổi phạm vi quyền.
- Điều kiện consumer cần refresh/recompute được xác nhận riêng nếu có persistence hoặc cache; không đoán mọi consumer đã đọc R1 ngay khi source có R1.

Trong lab, việc tính lại cùng F0 là phép đọc mới. Không append F0×R1 vào output F0×R0 rồi cộng cả hai. Hai ảnh là hai kết quả có provenance khác nhau, không phải hai bộ giao dịch độc lập.

### 8.3 Khi không có xác nhận sửa

Nếu hai nguồn gửi ngày chuyển khác nhau, giữ bằng chứng và kết luận mâu thuẫn. Không lấy bản tải sau làm chân lý nếu hợp đồng chưa xác định thứ tự ưu tiên nguồn. `loadedAt` có thể phản ánh lịch truyền tải, không phải ngày hiệu lực hay thẩm quyền nghiệp vụ.

Nếu gap chỉ ảnh hưởng dòng bằng 0, vẫn giữ HOLD cho hợp đồng bắt buộc classification đầy đủ. Nếu chủ sản phẩm cho phép nhóm chưa xác định, cần rule version mới, tên nhóm có nghĩa rõ và điều kiện công bố; không âm thầm đổi GAP thành WEST hoặc NULL_ATTR thành LOCAL.

Nếu không có R0, nói rõ chỉ tính được kết quả theo R đang giữ. Có thể mô tả expected của báo cáo cũ theo tài liệu còn lại, nhưng không gắn nhãn “reproduced” khi không có snapshot/logic/audience để tái lập.

## 9. Sản phẩm mẫu: hồ sơ tái phân loại doanh thu TD03

### 9.1 Từ yêu cầu đến kết luận

Nhóm báo cáo cần giải thích vì sao cơ cấu vùng của cùng tập chứng từ F0 đổi sau xác nhận ngày chuyển C10. Đầu vào là F0, R0, R1 và các xác nhận giả định để tạo R2. Chủ sản phẩm chọn **ngày từng fact D**, yêu cầu không mất chứng từ và region bắt buộc có dữ liệu. Ngày K chung được giữ như một ca đối chứng khác nghĩa, không đưa vào output chính.

Các bước của hồ sơ là chốt hợp đồng → đọc dãy phiên bản trong một R → kiểm biên/khóa → lập bảng match count từng fact → đối chiếu expected → giải thích cầu nối vùng → ghi HOLD/PASS có giới hạn → giữ hồ sơ trước/sau. Đầu ra gồm bảng 12 dòng chẩn đoán, danh sách bốn ngoại lệ R0, cầu nối NORTH/SOUTH R0→R1, bảng nhóm R2 và điều kiện kiểm runtime còn mở.

| Quyết định thiết kế | Lý do cụ thể trong TD03 | Bằng chứng cần giữ |
|---|---|---|
| Giữ D khác K và R | F01 đổi nhóm tại K nhưng không đổi theo D; R1 sửa lịch sử khác với đổi ngày chạy | Tên sản phẩm, policy `PER_FACT_DATE`, manifest F0/R |
| Khóa member có company | C10 của VN20 có region OUTSIDE và cùng ngày với fact VN10 | Predicate đủ namespace, ca âm bỏ company |
| Dùng biên đóng đã khai báo và kiểm cả hai ngày cạnh chuyển | Sửa riêng A2 tạo hai match tại F02/F03 | 14/06, 15/06, 30/06, 01/07 và cặp khoảng cũ/mới |
| Giữ fact một dòng khi chẩn đoán | F07 có hai candidate nhưng không phải hai giao dịch | Match count, candidate IDs, khóa và amount gốc |
| Giữ R0/R1/R2 riêng | Tổng không đổi không chứng minh báo cáo cũ được tái lập bằng ảnh mới | Mã ảnh, knownAt, đối chiếu thay đổi, hồ sơ trước/sau |

**Ngoại lệ phải xử lý:** R0/R1 giữ HOLD enrichment vì GAP F05, AMBIGUOUS F07, NO_MEMBER F09 và NULL_ATTR F10. Người thực hiện không được tự đóng gap bằng forward fill, tự chọn candidate hoặc lấy region công ty khác. R2 chỉ được dùng trong ca tổng hợp đã có xác nhận giả định; không biến nó thành một đề nghị sửa dữ liệu sản xuất.

### 9.2 Biên bản có thể tự kiểm lại

```text
Artifact: TD03 / SYNTHETIC / IN_MEMORY
Fact manifest: SYN_TD03_FACT_F0
Temporal policy: PER_FACT_POSTING_DATE, inclusive [from,to]
Fact key: system/client/ledger/company/year/document/item
Member key: system/client/company/center
Dimension snapshots:
  R0: SYN_TD03_DIM_R0, knownAt 2026-12-10T03:00:00Z
  R1: SYN_TD03_DIM_R1, knownAt 2026-12-15T03:00:00Z
  R2: SYN_TD03_DIM_R2, knownAt 2026-12-16T03:00:00Z
Scope: F01..F12, VN10 and VN20, fiscal year 2026
Fact preservation: 12 rows / 12 keys, VND2850000 / USD16500 minor
R0 and R1:
  MATCHED=8, GAP=1, NO_MEMBER=1, NULL_ATTR=1, AMBIGUOUS=1
  Business completeness gate: HOLD
R0 -> R1:
  F02 and F03 change region, amounts unchanged
  NORTH/VND: 1100000 -> 1000000
  SOUTH/VND: 400000 -> 500000
  Currency-level overall change: 0
R2:
  MATCHED=12, all other diagnostic statuses=0
  Key and payload differences vs independent expected: 0/0/0
  Decision: PASS fixture R2 for this policy and fixed input only
Actual SAP model, association, story and readback: NOT_EXECUTED
Publication in real tenant: HOLD until authorized evidence exists
History: Keep R0/R1 decisions; do not relabel them as clean R2
```

Biên bản thật còn cần liên kết đúng model/version/runtime, vai trò đọc, đường consumer, tập source/target cùng cut và người chịu trách nhiệm quyết định. Không tự thêm một run ID hoặc ảnh màn hình giả để làm hồ sơ trông hoàn tất.

### 9.3 Một association đúng sơ đồ chưa đủ nghiệm thu

Association chuẩn bị quan hệ để consumer sử dụng; nó không đồng nghĩa đã vật lý hóa một join ngay lúc vẽ sơ đồ. Cần kiểm association thực sự được analytic model sử dụng và thuộc tính được người xem chọn. [SAP: Create an Association](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md)

Trong TD03, kế hoạch runtime phải có ca D và K tách biệt. Nếu native model chỉ được kiểm tại K=01/07, bằng chứng đó chưa đủ cho sản phẩm theo D. Nếu view đã enrich theo D, phải đọc lại version và region của từng fact ở output, không chỉ xem dimension preview ở ngày hiện tại.

### 9.4 Tiêu chí chấp nhận khép kín hồ sơ

Phiếu ở mục 9.2 cùng expected và các phép thử ở trên là sản phẩm đầu ra của TD03. Các tiêu chí dưới dùng đúng bộ F0/R0/R1/R2, không yêu cầu chạy hoặc triển khai SAP để làm bài.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| F0 và R0, policy D cùng biên đóng | Đếm candidate, giữ một chẩn đoán mỗi fact và so expected R0 | 12 khóa; MATCHED8/GAP1/NO_MEMBER1/NULL_ATTR1/AMBIGUOUS1; VND2850000/USD16500 minor; HOLD enrichment |
| R1 chỉ sửa cặp A1/A2 của VN10/C10 | So theo D cùng F0 và kiểm toàn bộ payload trước/sau | Chỉ F02/F03 đổi vùng; NORTH −100000, SOUTH +100000 VND; không đổi tiền, không tự đóng bốn ngoại lệ |
| R0 với K=01/07/2026, fact scope không đổi | So ca đối chứng K với sản phẩm chính tại D | F01 là SOUTH tại K nhưng NORTH tại D; không dùng PASS của K để nhận đã kiểm sản phẩm D hay hết overlap |
| Xác nhận giả định R2 đủ theo mục 4.4 | Kiểm khoảng, đủ 12 khóa, version/region và nhóm với expected độc lập | 12 MATCHED; mọi ngoại lệ 0; tổng VND2850000/USD16500 minor; PASS riêng logic fixture R2, giữ lịch sử HOLD R0/R1 |
| Output R2 mất F05 hoặc có hai payload tiền bù nhau | So hiện diện khóa và từng payload trước khi xem totals | Mất F05 báo thiếu1; ca P báo sai2; HOLD dù tổng tiền không đổi, không sửa expected để che lỗi |
| Chỉ có sơ đồ association và không còn ảnh báo cáo cũ | Kiểm nguồn bằng chứng consumer và điều kiện tái lập | Runtime UNKNOWN, công bố thực HOLD; nêu rõ chưa chứng minh D/K và lịch sử cũ, không dựng lại R0 từ R2 |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong TD03 hoặc ca biên | Cách sửa có thể kiểm chứng |
|---|---|---|
| Dùng ngày chạy cho mọi fact mà gọi là lịch sử tại ngày chứng từ | F01 bị gán SOUTH khi lẽ ra NORTH theo D | Chốt policy, tách K và D, so version từng khóa |
| Cho reference date tự lọc postingDate mà không ghi hợp đồng | Tập fact đổi nhưng báo cáo chỉ nói đổi cơ cấu | Kiểm tập khóa fact trước enrichment và mô tả riêng bộ lọc |
| Xem knownAt là validFrom | Bản sửa 15/12 bị hiểu là chuyển vùng 15/12 | Giữ hai mốc, manifest và phiếu xác nhận nghiệp vụ |
| Sửa một biên khi dịch ngày chuyển | A1/A2 overlap 15/06–30/06 | Kiểm toàn dãy phiên bản và các điểm cạnh trước/sau |
| Áp `< to` lên dữ liệu kết thúc bao gồm | F03 ở 30/06 mất match | Dùng đúng annotation/quy ước và ca thử ngày cuối |
| Nối bằng ngày fact=validFrom | Hầu hết ngày bên trong khoảng không match | Dùng predicate khoảng trong thiết kế theo D, không ép mapping equality |
| Quên company hoặc client | C10 bắt nhầm phiên bản của miền định danh khác | Giữ composite member key và ca âm namespace |
| `ROW_NUMBER` chọn một bản chồng lấn | Count đẹp nhưng F07 được đoán vùng | Báo AMBIGUOUS; chờ xác nhận khoảng, không tự ưu tiên |
| Inner join để bỏ lỗi | Mất F05/F09; tiền USD vẫn có thể nhân | Giữ fact và status riêng; nghiệm thu coverage độc lập |
| NULL region đồng nghĩa không có member | Không phân biệt F09 với F10 | Giữ matched key/version và kiểm thuộc tính sau match |
| Chỉ so tổng toàn công ty | R0/R1 cùng tổng nhưng NORTH/SOUTH khác | So payload, vùng, ngày và cầu nối từng currency |
| Lấy R0 UNION ALL R1 làm lịch sử hợp lệ | Các phiên bản của hai lần biết tin bị trộn | Chọn đúng một manifest, không cộng hai ảnh |
| Tự gọi snapshot mới là tái lập báo cáo cũ | Mất dấu hiểu biết cũ và logic cũ | Giữ R/report/audience; thiếu thì nói không tái lập được |
| Tự điền ngày trống hoặc region mặc định | Lỗi nguồn biến thành kết luận có vẻ chắc chắn | Giữ UNKNOWN/HOLD, reason và owner xử lý |

## Bài thực hành

Chỉ dùng bảng và oracle tổng hợp; không truy cập tenant. Mỗi bài là một ca riêng, không cộng dồn biến đổi của bài trước. Làm trên giấy trước khi mở đáp án.

### Bài 1. Đọc đúng điểm biên

**Đầu vào:** R0, R1, member VN10/C10 và các ngày 14/06, 15/06, 30/06, 01/07/2026. Quy ước [from,to].

**Yêu cầu đầu ra:** Bảng ngày–version–region cho từng R. Sau đó, chỉ đổi A2.from trong R0 thành 15/06, giữ A1.to=30/06; liệt kê ngày nào trong bốn ngày có hai match. Giải thích vì sao khóa phiên bản duy nhất vẫn không bảo đảm hết overlap.

### Bài 2. Đếm dòng và tiền khi join thô

**Đầu vào:** F0 và R0, ghép tại D. Một thiết kế left join trực tiếp mọi candidate; thiết kế khác inner join trực tiếp mọi candidate.

**Yêu cầu đầu ra:** Với mỗi thiết kế, số dòng, VND/USD minor, fact bị nhân và fact bị mất. Nêu một lỗi không thể phát hiện chỉ bằng tổng tiền. Không loại NULL_ATTR như thể fact không tồn tại.

### Bài 3. Giải thích sửa muộn không tạo giao dịch mới

**Đầu vào:** Cùng F0; so R0 và R1 theo D. Không áp các sửa lỗi khác của R2.

**Yêu cầu đầu ra:** Danh sách fact đổi region, delta NORTH/SOUTH VND, delta toàn tập theo currency và cổng enrichment R1. Viết một câu giải thích cho người đọc báo cáo: vì sao cùng số chứng từ và cùng tổng nhưng phân nhóm đổi. Chỉ rõ điều gì chưa thể tái lập nếu đã mất R0.

### Bài 4. Ngày tham chiếu chung khác ngày từng dòng

**Đầu vào:** F0/R0, K=01/07/2026, phạm vi fact không đổi. So với kết quả theo D.

**Yêu cầu đầu ra:** Region hoặc status của F01, F05, F07, F08, F09, F10. Kết luận có thể dùng kết quả tại K để chứng nhận không có overlap trong toàn R0 không. Nêu một test tối thiểu để tránh dùng K thay D trong sản phẩm chính.

### Bài 5. Hai cổng đều không thấy qua tổng tiền

**Đầu vào:** Output sạch R2. Ca Z chỉ bỏ F05. Ca P chỉ cộng 100 minor vào F01 và trừ 100 minor ở F04. Ca Q chỉ đổi region F01 từ NORTH thành SOUTH. Các ca độc lập.

**Yêu cầu đầu ra:** Mỗi ca: số dòng, totals VND/USD, số khóa thiếu và số payload sai so expected R2; loại kiểm soát phải báo lỗi. Không sửa expected theo output sai.

### Bài 6. Lập phiếu bàn giao có giới hạn

**Đầu vào:** R2 có đúng kết quả fixture; người kiểm mới có mô tả sơ đồ association, chưa có bằng chứng consumer dùng D hay K, chưa có readback tenant. Chủ báo cáo yêu cầu “đúng tại ngày từng chứng từ và có thể xem lại báo cáo trước bản sửa muộn”.

**Yêu cầu đầu ra:** Một phiếu ngắn tách PASS logic fixture, HOLD/UNKNOWN runtime và yêu cầu tái lập lịch sử. Liệt kê ít nhất bốn nhóm bằng chứng cần bổ sung, không đề nghị bỏ quyền hay chạy thử trên dữ liệu thật. Nêu cách giữ hồ sơ R0/R1/R2 mà không cộng ba ảnh thành giao dịch.

<details>
<summary>Đáp án để tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** R0: 14/06 A1/NORTH; 15/06 A1/NORTH; 30/06 A1/NORTH; 01/07 A2/SOUTH. R1: 14/06 A1/NORTH; ba ngày còn lại A2/SOUTH. Bản sửa nửa chừng có hai match tại 15/06 và 30/06; 14/06 chỉ A1, 01/07 chỉ A2. Hai from khác nhau nên version key vẫn khác, nhưng khoảng chứa cùng ngày; uniqueness không thay kiểm giao khoảng.

**Bài 2.** Left: 13 dòng; VND2850000, USD21500 minor. F07 nhân thành C1/C2; không mất fact. Inner: 11 dòng; VND2700000, USD21500; mất F05/F09, F07 vẫn nhân. F10 match E1 dù region NULL nên vẫn có mặt trong cả hai thiết kế. Riêng mất F05 bằng 0 không làm đổi tổng nhưng mất khóa; cần so hai phía theo fact key.

**Bài 3.** F02=-200000 và F03=300000 chuyển NORTH→SOUTH. NORTH giảm100000, SOUTH tăng100000; totals VND/USD không đổi. Enrichment R1 vẫn HOLD vì bốn ngoại lệ không thuộc sửa C10. Có thể nói: “Bản xác nhận mới dịch ngày chuyển vùng về 15/06, nên hai chứng từ giữ nguyên tiền được phân lại vùng, không phát sinh doanh thu mới.” Mất R0/logic/audience cũ thì không chứng minh đã tái tạo đúng bản báo cáo trước sửa, chỉ có thể tính theo ảnh còn giữ hoặc ghi giới hạn.

**Bài 4.** Tại K: F01 SOUTH; F05 WEST; F07 CENTRAL; F08 CENTRAL; F09 NO_MEMBER; F10 NULL_ATTR. Không chứng nhận hết overlap toàn R0 vì K không nằm trong vùng chồng C30. Test tối thiểu: so F01 theo D=14/06 phải NORTH và theo K=01/07 phải SOUTH; output được công bố phải cho kết quả đúng policy, kèm kiểm F07 theo D báo AMBIGUOUS. Hai phép đọc không được dùng thay nhau.

**Bài 5.** Z: 11 dòng, VND2850000/USD16500, thiếu1 khóa F05, payload sai0 trên khóa chung. P: 12 dòng, totals không đổi, thiếu0, payload sai2. Q: 12 dòng, totals không đổi, thiếu0, payload sai1; tổng nhóm NORTH giảm1000000, SOUTH tăng1000000. Z cần presence/multiplicity; P cần so amount theo khóa; Q cần so region/version/policy và nhóm. Không ca nào được PASS chỉ vì tổng toàn tập khớp.

**Bài 6.** Ghi PASS logic tổng hợp R2 tại D cho F0, 12 khóa và tổng đúng; runtime UNKNOWN và công bố tenant HOLD. Cần: hợp đồng D/K và ngày hiệu lực; snapshot F/R cùng cut và quyền/audience; định nghĩa được duyệt cùng bản triển khai/association thực được consumer dùng; readback từng khóa/version/region và totals; provenance/retention của báo cáo cũ và quyền đọc lịch sử. R0/R1/R2 lưu như các ảnh có manifest riêng, mỗi report liên kết đúng ảnh và logic; không UNION để SUM cả ba. Nếu không có bản cũ cần cho tái lập, nêu khoảng chưa chứng minh thay vì tự dựng lịch sử từ R2.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở gợi ý. Những câu này kiểm nghĩa và quyết định thiết kế, không thay sáu bài thực hành tính toán phía trên.

1. Vì sao một phiên bản có khóa duy nhất vẫn có thể làm một fact match hai dòng? Phép kiểm nào còn thiếu?
2. “Không có gap giữa các phiên bản đã thấy” có đủ để kết luận mọi ngày cần dùng đều được phủ không? Cần miền yêu cầu nào để kết luận?
3. Khi region NULL, vì sao `COUNT(region)` không thay được số candidate? Dấu vết nào phân biệt thiếu member với thiếu thuộc tính?
4. Trong lab, vì sao so chuỗi ISO có thể dùng cho khoảng ngày nhưng không được áp nguyên cách đó cho chuỗi `1/7/2026`? Ngày cuối sentinel cần lưu ý gì?
5. Một báo cáo sau sửa muộn vẫn có đủ 12 khóa và cùng tổng từng currency. Vì sao phải kiểm cả region, version và snapshot thay vì xem đây là bằng chứng “không thay đổi”?
6. Nếu một consumer chỉ mới được kiểm với reference date K, còn yêu cầu kinh doanh dùng D từng fact, cổng nào phải để mở và bằng chứng tiếp theo là gì?
7. R mới nhất có cho phép tái lập mọi báo cáo cũ không? Giải thích điều kiện về logic, audience và quyền xem lịch sử.

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Khóa phiên bản dùng member cùng validFrom. Hai from khác nhau vẫn có khoảng giao nhau; F07 ở R0 là ví dụ. Ngoài uniqueness cần kiểm giao khoảng theo đúng biên và số candidate tại ngày được hỏi, không lấy declared cardinality thay phép kiểm dữ liệu.

**Câu 2.** Không. Phép kiểm khoảng đã thấy chưa biết thành viên phải tồn tại từ ngày nào hoặc sau ngày cuối nào; cũng chưa tìm ra member hoàn toàn không có trong R. Cần miền ngày/member cam kết, các ngày D hoặc K và phạm vi fact cụ thể; kết luận coverage chỉ trong miền đã chứng minh.

**Câu 3.** Một version có thể match nhưng region chưa biết như E1/F10. Đếm region sẽ ra 0 và lẫn với F09 không có member. Đếm một cột khóa phiên bản đã xác nhận không NULL, giữ matched version/candidate và kiểm thuộc tính riêng; không dùng COUNT(*) trên Left Join để suy số match.

**Câu 4.** Ngày trong oracle đã qua kiểm định dạng cố định YYYY-MM-DD và ngày lịch hợp lệ, nên thứ tự chuỗi trùng thứ tự ngày. Chuỗi định dạng địa phương không có tính chất đó và phải được chuẩn hóa có hợp đồng. Với 9999-12-31, không cộng một ngày để tạo biên exclusive; oracle trả null cho nextDay nhằm tránh tràn, không diễn giải NULL nguồn là vô hạn.

**Câu 5.** Sửa lịch sử dimension có thể chuyển các fact sang vùng khác mà giữ nguyên chứng từ và tiền. R0→R1 đổi F02/F03, không sinh giao dịch mới; ca đổi region sai cũng giữ totals. Cần so payload theo khóa và giữ manifest để phân biệt tái phân loại đúng, sai assignment và thay thế lịch sử đã phát hành.

**Câu 6.** Chưa được PASS sản phẩm theo D; giữ UNKNOWN về hành vi consumer và HOLD công bố yêu cầu đó. Cần bằng chứng định nghĩa được duyệt, đường association/enrichment thực được dùng và readback theo từng khóa/ngày/version/region, với ca D và K cho kết quả khác nhau đúng dự kiến. Kết quả fixture không tự cung cấp các bằng chứng này.

**Câu 7.** Không. R mới phản ánh hiểu biết mới; muốn tái lập cần đúng ảnh fact/dimension, policy, phiên bản logic, tham số và audience của báo cáo cũ, cùng quyền/retention cho bằng chứng đó. Nếu thiếu, ghi phần chưa tái lập thay vì gọi kết quả tính theo R mới là bản cũ; có quyền đọc fact không mặc nhiên có quyền xem mọi ảnh lịch sử master.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng tách ngày từng fact D, ngày tham chiếu chung K, kỳ fact và snapshot hiểu biết R; không dùng AS_OF_DATE mơ hồ.
- [ ] Mỗi lần đối chiếu dùng đúng một manifest dimension cùng ảnh fact, policy và audience đã chốt.
- [ ] Member key đủ system/client/company/center; version key thêm ngày hiệu lực, mã và số 0 đầu được giữ.
- [ ] Ngày hợp lệ, cùng kiểu và quy ước biên rõ; khóa phiên bản không NULL/trùng, sentinel không bị cộng tràn.
- [ ] Overlap và gap được kiểm riêng; coverage có miền ngày/member cam kết và không bị suy từ uniqueness.
- [ ] Mỗi fact giữ một dòng chẩn đoán; phân biệt GAP, NO_MEMBER, NULL_ATTR và AMBIGUOUS, không chọn candidate tùy ý.
- [ ] F05 bằng 0 vẫn có mặt; 12 khóa, amount/currency/postingDate/center không bị đổi hoặc nhân khi enrichment.
- [ ] Expected độc lập được so theo khóa/version/region/candidates; tổng VND2850000/USD16500 minor và từng nhóm được kiểm riêng.
- [ ] R0→R1 chỉ tác động F02/F03; cầu nối NORTH −100000/SOUTH +100000 không bị ghi thành giao dịch mới.
- [ ] R2 có xác nhận giả định và manifest riêng; giữ HOLD R0/R1, không cộng các snapshot hay đổi nhãn thành kết quả cũ.
- [ ] Có ca D/K đối chứng và bằng chứng consumer dùng đúng đường; thiếu runtime/readback/quyền thì UNKNOWN/HOLD, không giả run ID.
- [ ] Hồ sơ nêu giới hạn oracle, lịch sử tái lập và audience; không có bí mật, dữ liệu thật, thao tác sửa/deploy hoặc khẳng định đã kiểm SAP.

## 10. Ghi nhớ trước khi áp dụng

Một dimension có thời gian hiệu lực chỉ hữu ích khi câu hỏi “đúng tại ngày nào, theo ảnh dữ liệu nào” đã rõ. Ngày nghiệp vụ, K chung và lúc biết tin là các trục khác nhau. Chọn một trục không tự cung cấp lịch sử cho trục còn lại.

Một phiên bản phải được chọn bằng đúng namespace, hợp đồng biên và ngày cần dùng. Số match lớn hơn một là mâu thuẫn cần xử lý; số match bằng không là lỗ hổng coverage hoặc thiếu member, không phải số tiền bằng 0. Một match có thuộc tính NULL lại là loại ngoại lệ khác.

Đối chiếu cuối cùng phải giữ nguyên fact và giải thích được phân nhóm: kiểm khóa, payload, version, region và currency. Nếu chỉ totals khớp, R0/R1 hoặc ca mất F05 vẫn có thể bị hiểu sai. Oracle hoàn tất chỉ là bằng chứng của fixture; khi chưa có dữ liệu quan sát đúng runtime và consumer, không ghi đã nghiệm thu SAP.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**. Khi áp dụng thật, đọc lại cho đúng release, semantic usage, cấu hình interval, đường association và consumer. Tên manifest, schema, dữ kiện, nhãn trạng thái và tiêu chí TD03 là thiết kế học tập, không phải tính năng tự động hoặc SLA do SAP bảo đảm.

1. [Enable Time-Dependency for a Dimension or Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md): semantics hiệu lực, mặc định biên và tùy chọn annotation; phân biệt ngày tham chiếu với cách ghép của fixture.
2. [Create a Dimension to Categorize Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md): semantic usage, identifier và ngày hiệu lực trong thiết kế dimension.
3. [Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md): khóa duy nhất/không NULL, compound và representative key.
4. [Create a Variable in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-variable-in-an-analytic-model-cdd8fa0.md): loại reference date variable cho phân tích theo ngày được chọn.
5. [Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md): quan hệ semantic, mapping và association được analytic model tiêu thụ.
6. [Validating View Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/validating-view-data-ed4063d.md): khung validation cùng điều kiện khả dụng; không thay toàn bộ phép kiểm temporal tự thiết kế.
