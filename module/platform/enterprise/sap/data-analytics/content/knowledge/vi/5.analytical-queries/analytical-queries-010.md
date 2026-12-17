# Ghi hợp đồng truy vấn cho bên xây dựng báo cáo

> **Trọng tâm bài học:** Bàn giao truy vấn SAP bằng một hợp đồng nối được định danh runtime, lựa chọn đầu vào, ngữ nghĩa từng ô và bằng chứng đối chiếu nguồn với đúng consumer báo cáo. **Nguyên tắc cốt lõi:** Chỉ công nhận kết quả khi đúng cả tập chứng từ, hạt dữ liệu, công thức tổng và phạm vi quyền; một ảnh grand total khớp số không đủ chứng minh truy vấn đã sẵn sàng sử dụng.

## Mục tiêu học tập

- **Lập** hồ sơ provider, query runtime, service và consumer để người nhận gọi lại đúng đối tượng trên đúng release.
- **Đặc tả** biến, bộ lọc và lựa chọn có hiệu lực, gồm biên thời gian, mặc định và giao với phạm vi quyền.
- **Thiết kế** từ điển measure có grain, sign, aggregation, công thức total, currency/unit và quy tắc zero/missing.
- **Tính toán và đối chiếu** kết quả actual/plan ở từng nhóm, subtotal và grand total bằng khóa nguồn cùng giá trị thô.
- **Kiểm chứng** quyền mở, quyền dữ liệu, trạng thái nguồn, đường xuất và giới hạn vận hành bằng ca nghiệm thu riêng.
- **Phân loại và quản lý** thay đổi hợp đồng để consumer không âm thầm dùng sai ngày, đơn vị hoặc công thức ở phiên bản mới.

Sau bài này, bạn có thể bàn giao một truy vấn phân tích SAP để người xây dựng báo cáo biết chính xác phải gọi đối tượng nào, truyền lựa chọn nào, hiểu từng ô số ra sao và chứng minh kết quả đúng bằng dữ liệu nguồn. Bạn cũng có thể phát hiện thay đổi làm báo cáo sai dù truy vấn vẫn chạy thành công, chẳng hạn đổi quy tắc dấu, đổi mặc định kỳ hay làm lộ tổng ngoài phạm vi người dùng.

Sản phẩm của bài học là **hợp đồng truy vấn có thể kiểm chứng**: tài liệu đi cùng định danh kỹ thuật, ngữ nghĩa dữ liệu, quyền truy cập, giới hạn sử dụng và bộ ca nghiệm thu. Đây không phải hợp đồng pháp lý, cũng không chỉ là danh sách tên cột.

## 1. Bàn giao cái gì khi nói “query đã xong”?

Giả sử đội SAP gửi tên một analytical query và ảnh preview có doanh thu 280 triệu VND. Đội báo cáo vẫn chưa biết:

- 280 triệu là doanh thu theo ngày chứng từ hay ngày hạch toán?
- Đã trừ chứng từ điều chỉnh chưa? Có gồm chứng từ chưa ghi sổ không?
- Đó là tổng của toàn bộ công ty hay chỉ các công ty tài khoản chạy thử được xem?
- Giá trị lấy về là `280000000`, `280` hay chuỗi đã định dạng `280,00`?
- Người dùng đổi chiều phân tích thì tỷ lệ hoàn thành kế hoạch được tính lại hay cộng các phần trăm?
- Báo cáo tháng trước chạy lại hôm nay có được phép khác không?

Hợp đồng phải trả lời các câu hỏi này trước khi đội báo cáo tự “điền chỗ trống” bằng công thức trên giao diện. Một ô tổng đúng không chứng minh đúng tập chứng từ, đúng từng nhóm hay đúng quyền.

### 1.1. Ba lớp phải khớp

| Lớp | Nội dung bàn giao | Ví dụ bằng chứng |
|---|---|---|
| Nghiệp vụ | Doanh thu ghi sổ, phạm vi kỳ, quy tắc dấu, cách dùng kế hoạch | Định nghĩa được người phụ trách tài chính chấp nhận |
| Truy vấn | Provider, query/service, biến, measures, dimensions, aggregation, quyền | Metadata và kết quả chạy với lựa chọn hiệu lực |
| Báo cáo | Connection/model/story hoặc ứng dụng, điều hướng, định dạng, xuất dữ liệu | Kết quả trên đúng consumer và đúng người dùng |

Đội truy vấn chịu trách nhiệm ngữ nghĩa được công bố. Đội báo cáo chịu trách nhiệm không làm sai ngữ nghĩa đó bằng bộ lọc ẩn, phép tính lại, lấy thiếu trang hay làm tròn quá sớm. Người sở hữu nghiệp vụ quyết định “số đúng” nghĩa là gì. Người phụ trách phân quyền xác nhận phạm vi từng vai trò. Cần ghi rõ người hoặc nhóm nhận trách nhiệm, không dùng duy nhất tên “đội dự án”.

### 1.2. Xác định đúng loại đối tượng SAP

Không dùng từ “CDS” như một định danh đủ để kết nối. Với analytical projection view hiện đại, truy vấn là transient entity được analytical engine xử lý; không có SQL view trên HANA và không truy cập bằng ABAP SQL như một bảng thông thường. DCL của projected entity được áp dụng; annotation `#NOT_ALLOWED` ở lớp analytical projection không có nghĩa là người dùng được đọc mọi dữ liệu. Vì vậy, hợp đồng phải nêu cả loại query và provider phía dưới. [SAP: CDS analytical projection view](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-define-transient-view-entity-as-projection-on-analytical-query?locale=en-US&state=PRODUCTION&version=latest).

Trong SAP S/4HANA Cloud Public Edition 2608, tài liệu mô tả ứng dụng **Custom Analytical Queries and Services** có khả năng thêm dimension/measure, restricted/calculated measure, filter và cung cấp OData hoặc InA service. Khả năng tồn tại trong công cụ không đồng nghĩa mọi consumer có cùng tính năng. Hợp đồng chỉ cam kết đường tiêu thụ đã chọn và đã thử, không tự xem OData, InA và SQL là ba cách gọi tương đương. [SAP: Custom Analytical Queries and Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html?locale=en-US&state=PRODUCTION&version=2608.500).

Nếu truy vấn thực tế thuộc BW/4HANA, hoặc consumer dùng analytic model của SAP Datasphere, phải ghi đúng đối tượng và cơ chế của nhánh đó. Không đổi nhãn một hợp đồng CDS thành BW query rồi giữ nguyên giả định biến, phân quyền và aggregation. Khi dữ liệu được đưa qua SAP Business Data Cloud, vẫn phải chỉ ra sản phẩm dữ liệu và lớp semantic thực sự mà báo cáo đang tiêu thụ; tên nền tảng không thay cho dòng dữ liệu nguồn.

### 1.3. Luồng kiểm chứng trước khi nhận bàn giao

```mermaid
flowchart TD
    A["Chốt câu hỏi nghiệp vụ và phạm vi chứng từ"] --> B["Ánh xạ provider, query runtime và service"]
    B --> C["Đặc tả selection, grain và công thức measure"]
    C --> D["Chạy bằng đúng user và trạng thái nguồn"]
    D --> E["Đối chiếu khóa nguồn, từng nhóm và total"]
    E --> F["Thử consumer, quyền xuất và giới hạn kết quả"]
    F --> G{"Đủ bằng chứng cho mọi ca bắt buộc?"}
    G -->|Không| H["Ghi lỗi, sửa đúng lớp và chạy lại ca ảnh hưởng"]
    H --> C
    G -->|Có| I["Chấp nhận phiên bản và bàn giao hồ sơ"]
    I --> J["Có thay đổi: đánh giá tác động và chạy hồi quy"]
    J --> B
```

Mũi tên quay lại không có nghĩa lỗi nào cũng sửa ở query. Sai khóa nguồn phải chuyển chủ provider, sai scope quyền phải chuyển người quản trị quyền, còn consumer tự trung bình phần trăm phải sửa ở lớp báo cáo. Chỉ ghi ca đạt sau khi có bằng chứng chạy thực tế; sơ đồ không biến fixture thiết kế thành kết quả đã nghiệm thu.

## 2. Hồ sơ nhận diện: đủ để người khác gọi lại đúng thứ

Một định danh tốt phải phân biệt được **đối tượng nghiệp vụ**, **đối tượng kỹ thuật** và **phiên bản hợp đồng**.

| Mục bắt buộc | Cách ghi có thể dùng được | Cách ghi chưa đủ |
|---|---|---|
| Mục đích | Đối chiếu doanh thu đã ghi sổ với kế hoạch tháng theo công ty và nhóm sản phẩm | Báo cáo doanh thu |
| Hệ thống/phạm vi | Môi trường kiểm thử, client hoặc tenant logic, release thực tế, nhánh triển khai | Hệ SAP |
| Provider | ID và loại cube/model/query nguồn; liên kết đến chủ sở hữu | Lấy từ CDS |
| Query | Tên kỹ thuật được xác nhận trên runtime, nhãn hiển thị riêng | Tên trong ảnh preview |
| Exposure | InA service hoặc cơ chế thực tế được hỗ trợ; trạng thái phát hành | Có API |
| Consumer | Connection logic, model/story/app và phiên bản đã kiểm thử | SAC |
| Hợp đồng | Mã hợp đồng, phiên bản, ngày hiệu lực, người chấp nhận | Bản mới nhất |
| Trách nhiệm | Chủ nghiệp vụ, chủ query/provider, chủ báo cáo, chủ quyền và kênh báo lỗi | Liên hệ IT |

Tên query runtime không nên được tự dựng bằng quy tắc đặt tên truyền miệng. Ghi định danh quan sát được trong môi trường đích và lưu bằng chứng discovery/metadata. Nhãn có thể được dịch, đổi vì dễ đọc hoặc trùng nhau; không dùng nhãn làm khóa liên kết.

Với SAP Analytics Cloud, tài liệu có các nhánh live connection tới SAP S/4HANA và các kịch bản Cloud Edition riêng. Hợp đồng cần chọn đúng nhánh theo hệ thống nguồn; việc kết nối thành công chưa xác nhận measure, biến và quyền đã đúng. [SAP: Live Data Connections to SAP S/4HANA](https://help.sap.com/doc/00f68c2e08b941f081002fd3691d86a7/2023.20/en-US/d2a1edf7cda74315a2c5052de8a3a4eb.html).

Không đưa mật khẩu, token, cookie hoặc thông tin xác thực dùng chung vào hợp đồng. Tên connection logic đủ để tham chiếu cấu hình được quản trị; thông tin hạ tầng chi tiết chỉ đặt trong tài liệu vận hành có quyền phù hợp.

## 3. Đầu vào: ghi lựa chọn có hiệu lực, không chỉ tên biến

Một request tái hiện được phải mô tả giá trị cuối cùng sau mặc định, suy dẫn và thao tác của người dùng. Hai lần chạy cùng màn hình bộ lọc vẫn có thể khác nếu mặc định “tháng hiện tại” thay đổi hoặc quyền tài khoản thay đổi.

### 3.1. Bảng biến và bộ lọc

| Thuộc tính | Điều cần ghi |
|---|---|
| Tên kỹ thuật và nhãn | Nhận diện trên query và cách hiển thị trong báo cáo |
| Loại | Parameter của provider, biến query, restricted measure hay filter của consumer |
| Miền giá trị | Kiểu dữ liệu, mã hợp lệ, value help và cách xử lý giá trị không tồn tại |
| Bắt buộc | Có được bỏ trống, đa giá trị, khoảng hay exclude không |
| Mặc định | Giá trị cố định hay suy dẫn; lấy theo ngày, người dùng hay ngữ cảnh nào |
| Thời gian | Posting date, document date, fiscal year/period, key date hoặc thời điểm tải |
| Hiệu lực | Giao của request, filter cố định, restriction trong measure và phạm vi quyền |
| Lỗi | Từ chối, không có dữ liệu hay rút hẹp phạm vi; thông báo không tiết lộ dữ liệu cấm |

Ví dụ, chọn fiscal period `012` mà thiếu fiscal year và fiscal year variant có thể không đủ để diễn đạt một tháng lịch. Không tự coi mọi fiscal year đều bắt đầu từ tháng 1. Trong ca thực hành của bài này, hợp đồng **chủ động chọn tháng lịch theo posting date**, không dùng fiscal period để suy ra ngày.

Phải phân biệt:

- **Filter cố định**: điều kiện không được phép mở rộng từ báo cáo.
- **Restricted measure**: chỉ giới hạn measure liên quan. Điều kiện actual đã ghi sổ không được vô tình loại cả bản ghi plan không có trạng thái chứng từ.
- **Biến nhập**: lựa chọn công ty, khoảng ngày, phiên bản kế hoạch theo khả năng được công bố.
- **Filter điều hướng**: thu hẹp phần đang xem sau khi query chạy; có thể làm thay đổi mẫu số nếu công thức phụ thuộc trạng thái điều hướng.
- **Phân quyền dữ liệu**: giới hạn truy cập, không phải một bộ lọc tiện ích có thể bỏ chọn.

### 3.2. Ghi lại request thực tế

Một manifest chạy thử nên chứa mã test, query/contract version, user hoặc bí danh kiểm thử, timestamp có múi giờ, selection đã giải quyết mặc định, chiều drilldown, bộ lọc điều hướng và trạng thái dữ liệu nguồn. Không ghi token đăng nhập. Ghi thêm ngôn ngữ phiên và locale khi kiểm thử text, số thập phân và xuất dữ liệu.

Nếu chỉ ghi `Date=CurrentMonth`, bằng chứng sẽ mất khả năng tái hiện vào tháng sau. Hãy ghi `PostingDate=[2026-12-01,2026-12-31]`, hai đầu bao gồm, cùng nguyên tắc đã dùng để suy ra khoảng đó.

## 4. Đầu ra: hạt dữ liệu và ngữ nghĩa từng ô

### 4.1. Hạt đầu ra khác hạt chứng từ

**Hạt dữ liệu** trả lời “một hàng đại diện cho cái gì?”. Một hàng theo công ty × nhóm sản phẩm × tháng × tiền tệ không phải một dòng chứng từ kế toán. Khi thêm chiều khách hàng, số hàng và cách phân bổ plan có thể thay đổi. Vì vậy hợp đồng phải công bố:

1. Hạt của nguồn actual và nguồn plan.
2. Hạt đầu ra mặc định.
3. Những chiều được phép drilldown hoặc gộp lại.
4. Trường hợp không hỗ trợ, đặc biệt chiều không tồn tại ở plan.
5. Khóa dùng nhận diện hàng và cách phân biệt hàng chi tiết, subtotal, grand total.

Không join plan tháng vào từng dòng actual rồi cộng plan sau join. Nếu một ô plan 80 triệu được lặp trên hai dòng actual, báo cáo có thể thành plan 160 triệu. Có thể thiết kế provider với actual/plan hợp nhất theo scenario và các measure thích hợp, hoặc một mô hình đã kiểm soát riêng từng hạt; hợp đồng yêu cầu kết quả không nhân bản nhưng không thay cho thiết kế provider.

### 4.2. Từ điển measure phải ghi công thức ở từng cấp

| Measure | Cần công bố | Sai lầm thường gặp |
|---|---|---|
| ActualRevenue | Nguồn, tài khoản/phạm vi nghiệp vụ, dấu, đơn vị, trạng thái, aggregation | Lấy trị tuyệt đối khiến điều chỉnh âm thành doanh thu dương |
| PlanRevenue | Phiên bản đã phát hành, hạt plan, tiền tệ, cách xử lý thiếu ô | Cộng kế hoạch lặp theo số chứng từ |
| Variance | Actual trừ Plan, thứ tự phép tính và làm tròn | Một báo cáo dùng Plan trừ Actual nhưng giữ cùng nhãn |
| Attainment | Tổng Actual chia tổng Plan ở ngữ cảnh hiện hành | Trung bình hoặc cộng phần trăm các hàng con |
| Count để đối chiếu | Đếm khóa chứng từ/dòng nào, trước hay sau aggregation | Đếm hàng query rồi gọi đó là số dòng nguồn |

Nếu measure có exception aggregation, phải ghi hàm và các chiều tham chiếu, không chỉ ghi “SUM”. Giá trị cuối kỳ không được cộng các kỳ như doanh thu phát sinh. Distinct count khách hàng cũng không tự cộng được giữa các nhóm có khách hàng trùng nhau.

Ở bài này, tỷ lệ hoàn thành là:

```text
Actual(g)     = tổng doanh thu có dấu của các dòng actual hợp lệ trong nhóm g
Plan(g)       = tổng các ô plan duy nhất hợp lệ trong nhóm g
Variance(g)   = Actual(g) - Plan(g)
Attainment(g) = 100 × Actual(g) / Plan(g), nếu Plan(g) khác 0 và dữ liệu plan đầy đủ
```

Khi g là toàn bộ phạm vi, phải tính lại từ hai tổng. Đây là định nghĩa nghiệp vụ của ví dụ, không phải lời khẳng định mọi query SAP tự chọn công thức này.

### 4.3. Tiền tệ, định dạng và giá trị đặc biệt

Phải mang currency/unit đi cùng measure. Không cộng VND và USD rồi gắn nhãn VND. Nếu chuyển đổi tiền tệ, hợp đồng phải có loại tỷ giá, ngày tỷ giá, đích chuyển đổi, bước chuyển đổi và xử lý thiếu tỷ giá. Ca chính dưới đây chỉ dùng VND và **không chuyển đổi tiền tệ**.

Giá trị thô dùng đối chiếu khác giá trị trình bày. Ví dụ `100000000 VND` có thể hiển thị `100,00 triệu VND`; hợp đồng phải nói scale chỉ ở lớp trình bày, không làm thay đổi raw amount. Tỷ lệ `87.5%` không được hiểu thành hệ số `87.5` để consumer lại nhân 100.

Phân biệt ít nhất bốn trạng thái:

- `0`: có cơ sở dữ liệu đầy đủ và kết quả bằng không.
- Không có hàng: không có nhóm trong tập kết quả hoặc đã bị suppression/filter loại.
- Thiếu plan: không thể kết luận plan bằng không; phải đánh dấu không đầy đủ.
- Plan có giá trị 0: mẫu số bằng 0; tỷ lệ “không áp dụng” theo quy ước ví dụ, không trình bày như đạt 0%.

Một hàm kỹ thuật trả 0 khi chia cho 0 không tự quyết định ý nghĩa kinh doanh. Tài liệu SAP về cấu hình field mô tả `NDIV0`, nhưng chỉ dùng khi kết quả 0 đúng với chính sách đã được duyệt; không dùng để che mất trường hợp mẫu số không hợp lệ. [SAP: Configuring Fields of the Query](https://help.sap.com/docs/ABAP_PLATFORM_2020/b5670aaaa2364a29935f40b16499972d/cc4f03e7e20a4542bd8c19e9b70ae039.html?locale=en-US&state=PRODUCTION&version=202110.latest).

### 4.4. Suppression, totals và dữ liệu xuất

Trong ứng dụng được mô tả cho Public Edition 2608, SAP phân biệt `Show`, `Hide` và `Hide if all`. `Hide` có thể ẩn nhóm có tổng 0 từ các giá trị trái dấu; `Hide if all` chỉ ẩn khi tất cả giá trị chi tiết bằng 0. Hợp đồng phải ghi cả chế độ và trục áp dụng. Hai lựa chọn không thể dùng thay nhau trong kiểm tra cặp điều chỉnh +5/-5. [SAP: Zero Suppression](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html?locale=en-US&state=PRODUCTION&version=2608.500).

Công bố rõ thứ tự ổn định, số hàng chi tiết mong đợi, cách nhận diện totals và giới hạn kết quả. Không cộng lại subtotal lẫn detail sau khi xuất. Nếu có phân trang/giới hạn hàng, kiểm thử lấy đủ kết quả bằng cơ chế consumer hỗ trợ; không tự áp dụng cú pháp phân trang của giao thức khác.

Preview cũng không đại diện mọi thao tác ở ứng dụng đích. Tài liệu Public Edition 2608 nêu giới hạn export trong các chế độ preview được liệt kê và hướng tới MDA app để export. Vì vậy ca nghiệm thu xuất dữ liệu phải chạy ở đúng đường xuất đã cam kết, không đánh dấu đạt chỉ vì ảnh preview đẹp. [SAP: How to Preview Multidimensional Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/3fa841667b624609834cf29f6a4ecdac.html).

## 5. Quyền, thời điểm dữ liệu và giới hạn vận hành

### 5.1. Tách quyền mở query khỏi quyền đọc dữ liệu

Trong kịch bản InA service cho review booklet được SAP mô tả, service liên quan quyền khởi chạy; DCL của CDS kiểm soát truy cập dữ liệu. Do đó một tài khoản mở được ứng dụng chưa chứng minh nó được đọc đúng công ty. [SAP: Adding Custom Queries Using an InA Service](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html?locale=en-US&state=PRODUCTION&version=2608.500).

Ma trận quyền của hợp đồng cần có các trường hợp độc lập:

| Người dùng kiểm thử | Quyền mở | Phạm vi dữ liệu | Điều phải quan sát |
|---|---|---|---|
| U_ALL | Có | Công ty 1000 và 2000 | Đúng chi tiết và tổng hai công ty |
| U_1000 | Có | Chỉ công ty 1000 | Không thấy chi tiết, total, value help hay dữ liệu xuất ngoài phạm vi được phép |
| U_DENY | Không | Không áp dụng | Không mở được đường tiêu thụ được bảo vệ; không trả dữ liệu |

Nếu người dùng được mở query nhưng không có bản ghi được phép, thống nhất cách thể hiện trạng thái rỗng phù hợp với runtime. Không biến trường hợp này thành dấu hiệu cho phép suy ra doanh thu công ty bị cấm. Tránh thông báo “có 4 dòng bị ẩn ở công ty 2000”.

Cần kiểm thử đường điều hướng chứng từ và xuất dữ liệu riêng nếu chúng nằm trong phạm vi bàn giao. Dữ liệu đối chiếu chi tiết chỉ cấp cho người được phép đọc nguồn. Tài khoản quản trị hoặc tài khoản dịch vụ có quyền rộng không thay thế ca test người dùng nghiệp vụ.

### 5.2. Ba mốc thời gian không được đánh đồng

1. **Thời gian nghiệp vụ**: ngày hạch toán, kỳ tài chính, ngày hiệu lực của master data/hierarchy.
2. **Thời gian dữ liệu sẵn sàng**: trạng thái nguồn hoặc lần tải/refresh được dùng; watermark nếu luồng có cung cấp.
3. **Thời gian thực thi**: lúc gửi request và nhận kết quả, kèm múi giờ.

Ngày hạch toán lớn nhất không chứng minh dữ liệu đã đầy đủ đến thời điểm đó. Một chứng từ ghi bổ sung hôm nay có thể mang posting date của tuần trước. Live connection không tự tạo lịch sử bất biến cho kết quả đã xem.

Hợp đồng phải quyết định báo cáo là số “hiện có khi chạy” hay một snapshot chốt sổ được quản lý riêng. Nếu runtime không hỗ trợ truy vấn as-of, không bịa biến `AsOfTimestamp` để hứa tái hiện lịch sử. Khi cần kiểm toán, lưu manifest cùng kết quả và bằng chứng nguồn được phép tại lần chạy; snapshot cần cơ chế riêng đã được thiết kế và nghiệm thu.

### 5.3. Cam kết hiệu năng có điều kiện đo

Đừng ghi “query nhanh”. Ví dụ mục tiêu học tập có thể là p95 không quá 3 giây cho 30 lần chạy tuần tự đã warm-up, một người dùng U_ALL, bốn hàng chi tiết, lựa chọn chuẩn và không chạy đồng thời tác vụ nặng. Đo từ thao tác chạy đến khi grid đã nhận đủ kết quả; tách lần cold đầu tiên và lỗi khỏi thống kê, nhưng vẫn báo riêng chúng. Với 30 mẫu, quy tắc nearest-rank lấy mẫu thứ 29 sau khi sắp tăng dần cho p95.

Đây là **mục tiêu giả định của bài thực hành**, không phải SLA hoặc mặc định SAP. Dữ liệu lớn, nhiều hierarchy, nhiều người dùng và mạng khác phải có kịch bản đo riêng. Độ trễ hiển thị và độ mới dữ liệu là hai chỉ tiêu độc lập: trả kết quả trong một giây vẫn có thể trả dữ liệu cũ.

## 6. Sản phẩm mẫu: hợp đồng doanh thu và kế hoạch tháng 12

Toàn bộ mã đối tượng, bí danh người dùng, chứng từ và số liệu trong phần này là **dữ liệu giả lập dùng thiết kế hợp đồng**, không phải query chuẩn SAP hay kết quả đã chạy trên tenant thật. Các tên `DEMO_REV_MONTHLY`, `DEMO_REV_PROVIDER`, `DEMO_REV_INA`, `SAC_DEMO_REV_LIVE` là nhãn minh họa; phải ánh xạ sang định danh runtime thực tế trước khi nghiệm thu kỹ thuật.

### 6.1. Phạm vi và trạng thái R0

- Tháng lịch: từ 2026-12-01 đến 2026-12-31, bao gồm hai đầu, theo posting date.
- Actual: chỉ phạm vi doanh thu đã xác định ở provider, ledger `0L`, trạng thái đã ghi sổ; dùng số có dấu. Chỉ các dòng được liệt kê dưới đây tồn tại trong fixture.
- Plan: phiên bản phát hành `PLAN_2026_12_R1`, đúng một ô cho mỗi công ty × nhóm sản phẩm × tháng × tiền tệ. Điều kiện trạng thái chứng từ và ledger của actual không áp vào plan.
- Tiền tệ duy nhất VND, không conversion. Các bảng nghiệp vụ trong phần này ghi **triệu VND để dễ đọc**; raw amount bằng số trong bảng nhân `1000000`.
- Quyền U_ALL bao gồm cả hai công ty; U_1000 chỉ công ty 1000, áp dụng nhất quán cho actual lẫn plan.
- R0 là trạng thái fixture kiểm thử trước thay đổi. Không phải tham số lịch sử của query live.

**Dòng nguồn actual và các dòng phải bị loại:**

| Khóa kiểm soát | Công ty | Nhóm SP | Posting date | Ledger | Trạng thái | Số có dấu, triệu VND | Trong R0 hợp lệ? |
|---|---|---|---|---|---|---:|---|
| D01/001 | 1000 | A | 2026-12-01 | 0L | Đã ghi sổ | 120 | Có |
| D02/001 | 1000 | A | 2026-12-03 | 0L | Đã ghi sổ | -20 | Có |
| D03/001 | 1000 | B | 2026-12-05 | 0L | Đã ghi sổ | 80 | Có |
| D04/001 | 2000 | A | 2026-12-07 | 0L | Đã ghi sổ | 150 | Có |
| D05/001 | 2000 | A | 2026-12-08 | 0L | Đã ghi sổ | -50 | Có |
| D06/001 | 2000 | B | 2026-12-10 | 0L | Đã ghi sổ | 5 | Có |
| D07/001 | 2000 | B | 2026-12-10 | 0L | Đã ghi sổ | -5 | Có |
| D08/001 | 1000 | A | 2026-12-11 | 0L | Chưa ghi sổ | 40 | Không: trạng thái |
| D09/001 | 1000 | A | 2027-01-01 | 0L | Đã ghi sổ | 70 | Không: ngoài kỳ |
| D10/001 | 1000 | A | 2026-12-12 | 2L | Đã ghi sổ | 90 | Không: ledger |

`Dxx/001` chỉ là khóa rút gọn duy nhất trong fixture. Khi đối chiếu chứng từ SAP thật, phải giữ đầy đủ khóa có ý nghĩa trong nguồn, chẳng hạn hệ thống/client, ledger, công ty, năm tài chính, số chứng từ và dòng theo loại nguồn; không mặc định số chứng từ duy nhất toàn hệ thống.

Để thử khác biệt ngày, quy ước document date của D01 là 2026-11-30 còn posting date là 2026-12-01. D01 vẫn thuộc tháng 12 của hợp đồng. Các dòng còn lại có document date trùng posting date.

**Các ô kế hoạch độc lập với dòng chứng từ:**

| Khóa ô plan | Công ty | Nhóm SP | Tháng | Phiên bản | Tiền tệ | Plan, triệu VND |
|---|---|---|---|---|---|---:|
| P01 | 1000 | A | 2026-12 | PLAN_2026_12_R1 | VND | 80 |
| P02 | 1000 | B | 2026-12 | PLAN_2026_12_R1 | VND | 120 |
| P03 | 2000 | A | 2026-12 | PLAN_2026_12_R1 | VND | 100 |
| P04 | 2000 | B | 2026-12 | PLAN_2026_12_R1 | VND | 20 |

### 6.2. Đầu ra chuẩn R0

| Công ty | Nhóm SP | Actual | Plan | Actual − Plan | Hoàn thành |
|---|---|---:|---:|---:|---:|
| 1000 | A | 100 | 80 | 20 | 125,00% |
| 1000 | B | 80 | 120 | -40 | 66,67% |
| 2000 | A | 100 | 100 | 0 | 100,00% |
| 2000 | B | 0 | 20 | -20 | 0,00% |
| **Tổng** | | **280** | **320** | **-40** | **87,50%** |

Các cột tiền vẫn tính theo triệu VND trong bảng trình bày; raw tổng actual là `280000000 VND`. Hoàn thành được tính bằng số chưa làm tròn và chỉ hiển thị hai chữ số thập phân. Dòng `2000/B` phải xuất hiện trong cấu hình `Show` của hợp đồng; nó có actual bằng 0 nhưng chứa hai dòng actual có dấu và một ô plan 20.

Ở drilldown chỉ theo công ty:

| Công ty | Actual | Plan | Chênh lệch | Hoàn thành |
|---|---:|---:|---:|---:|
| 1000 | 180 | 200 | -20 | 90,00% |
| 2000 | 100 | 120 | -20 | 83,33% |
| **Tổng** | **280** | **320** | **-40** | **87,50%** |

Trung bình bốn tỷ lệ chi tiết chưa làm tròn là khoảng `72,92%`, không phải `87,50%`. Trung bình hai tỷ lệ công ty chưa làm tròn là khoảng `86,67%`, cũng sai. Consumer phải dùng kết quả công thức đúng cấp, không lấy trung bình tỷ lệ nhìn thấy.

### 6.3. Bốn đối chiếu độc lập

1. **Tập nguồn:** có đúng 7 dòng actual hợp lệ, gồm D01 đến D07; có 4 ô plan. Xác minh từng khóa, không chỉ số lượng.
2. **Giá trị:** actual = `120 - 20 + 80 + 150 - 50 + 5 - 5 = 280`; plan = `80 + 120 + 100 + 20 = 320`.
3. **Phân bổ:** so sánh từng ô công ty/nhóm SP. Chuyển nhầm 20 từ `1000/A` sang `1000/B` vẫn giữ tổng 280 nhưng sai hai nhóm.
4. **Quyền:** U_1000 chỉ có 3 dòng actual thuộc D01–D03 và 2 ô plan; kết quả actual 180, plan 200, chênh lệch -20, hoàn thành 90%.

Nếu mất đồng thời D06 và D07, grand total và bốn ô tiền có thể vẫn giữ nguyên nhờ ô plan P04. Chỉ nhìn total hoặc đếm hàng báo cáo không phát hiện được lỗi. Bằng chứng nguồn phải xác minh cả hai khóa. Query tổng hợp không bắt buộc phơi bày số chứng từ cho mọi người dùng; có thể dùng đường đối chiếu nguồn riêng được phân quyền.

### 6.4. Trạng thái R1 và việc chạy lại

R1 chỉ thêm một dòng D11/001: công ty 1000, nhóm B, posting date 2026-12-12, ledger 0L, đã ghi sổ, +20 triệu VND. Dòng được bổ sung vào nguồn sau lần kiểm thử R0; plan không thay đổi. R1 có 8 dòng actual hợp lệ:

- `1000/B`: actual 100, plan 120, chênh lệch -20, hoàn thành 83,33%.
- Công ty 1000: actual 200, plan 200, chênh lệch 0, hoàn thành 100%.
- Toàn bộ: actual 300, plan 320, chênh lệch -20, hoàn thành 93,75%.

Chạy lại trên R0 không được làm phát sinh thêm actual: query là đường đọc, không phải thao tác ghi chứng từ. Chuyển nguồn sang R1 rồi chạy lại có thể đổi số đúng như trên. Lưu riêng kết quả/manifest R0; không ghi đè bằng chứng cũ và không gọi khác biệt R0/R1 là lỗi query chỉ vì khoảng posting date không đổi.

### 6.5. Vì sao chọn thiết kế này và bàn giao đầu-cuối ra sao?

| Quyết định thiết kế | Lý do và phép kiểm chứng |
|---|---|
| Tách hạt actual khỏi hạt plan | D01/D02 cùng thuộc 1000/A nhưng P01 chỉ được cộng một lần. Actual 100 và plan 80 ở ô này chứng minh không nhân bản kế hoạch theo số dòng chứng từ. |
| Giới hạn trạng thái/ledger ở nhánh actual | Plan không có vòng đời chứng từ actual; áp điều kiện “đã ghi sổ, 0L” chung cho cả hai nhánh có thể làm mất kế hoạch. Đối chiếu đủ bốn ô P01–P04 riêng với bảy khóa actual. |
| Tính tỷ lệ sau tổng hợp theo ngữ cảnh | Mẫu số giữa các nhóm khác nhau, nên trung bình tỷ lệ không đại diện kết quả toàn phạm vi. Kiểm tra total 87,50% từ 280/320 thay vì khoảng 72,92% từ bốn tỷ lệ con. |
| Giữ Show và kiểm tra khóa nguồn riêng | Nhóm 2000/B có cặp +5/-5; số ròng 0 không có nghĩa không có giao dịch. Giữ hàng báo cáo và xác minh cả D06/D07 để phát hiện mất cặp bù nhau. |
| Tách dữ liệu muộn khỏi phiên bản hợp đồng | R1 thêm D11 nhưng không đổi định nghĩa doanh thu; kết quả 93,75% có thể đúng với cùng contract 1.0.0. Lưu manifest/trạng thái nguồn để giải thích thay đổi thay vì sửa công thức cho khớp số cũ. |

Quy trình hoàn chỉnh cho người nhận gồm bốn bước: **(1)** lấy fixture và định nghĩa ở 6.1 làm chuẩn nghiệp vụ; **(2)** đối chiếu bốn hàng, hai subtotal và grand total ở 6.2–6.3; **(3)** ghi đầy đủ hợp đồng mẫu ở mục 7 rồi ánh xạ alias sang runtime thật; **(4)** chạy ma trận mục 8, lưu bằng chứng và chỉ ký nhận khi mọi ca bắt buộc đạt. Đầu ra thiết kế là toàn bộ hợp đồng, bảng expected và tiêu chí nghiệm thu, không chỉ một ảnh số 280 triệu.

Nhánh biên phải thử riêng: nếu P04 tồn tại nhưng bằng 0 thì chỉ tỷ lệ 2000/B không áp dụng, còn total hợp lệ là 280/300 × 100 ≈ 93,33%; nếu P04 bị thiếu thì completeness thất bại và không công bố tỷ lệ total như đủ dữ liệu. Hai ca độc lập, không áp thay đổi của ca này sang ca kia. Đây là expected để triển khai thử, chưa phải xác nhận runtime đã xử lý đúng.

## 7. Một hợp đồng mẫu đủ để giao việc

Mẫu sau là tài liệu thiết kế cho fixture trên. Nó không phải cú pháp khai báo query SAP và chưa chứng minh tenant thực đã đạt nghiệm thu. Trạng thái kỹ thuật chỉ được đổi sau khi ánh xạ định danh, chạy ca thử và thu bằng chứng trên môi trường đích. Tên vai trò là đầu mối trách nhiệm trong ca học tập, không phải người thật đã phê duyệt.

```yaml
contract:
  id: REV_MONTHLY_REPORTING
  version: 1.0.0
  state: PROPOSED_FOR_ACCEPTANCE
  business_question: Doanh thu đã ghi sổ so với kế hoạch tháng theo công ty và nhóm SP
  business_owner: Finance Reporting Owner
  query_owner: S4 Analytics Team
  consumer_owner: SAC Reporting Team
  authorization_owner: SAP Authorization Team

identity:
  environment: FIXTURE_DESIGN_NOT_A_TENANT_EXECUTION
  product_scope: SAP S/4HANA analytical query consumed by SAC live connection
  query_alias: DEMO_REV_MONTHLY
  provider_alias: DEMO_REV_PROVIDER
  exposure_alias: DEMO_REV_INA
  connection_alias: SAC_DEMO_REV_LIVE
  runtime_binding_gate: Record actual release, provider, runtime query ID and service before execution
  supported_consumer_gate: Record actual connection, model and story versions before acceptance

selection:
  month:
    meaning: Calendar month selected by PostingDate
    accepted_example: 2026-12
    resolved_range: [2026-12-01, 2026-12-31]
    boundaries: inclusive
    mandatory: true
    default: none
  companies:
    allowed_fixture_codes: ['1000', '2000']
    multiplicity: one_or_more_explicit_codes
    range_and_exclude: not_supported_in_this_contract
    effective_scope: requested_companies_intersect_authorized_companies
    empty_input: reject_before_execution
    unauthorized_request: never_expand_authorization_or_reveal_restricted_totals
  actual_restriction:
    ledger: 0L
    status: posted
    revenue_scope: only_the_actual_source_rows_defined_in_the_fixture
    amount: signed_revenue_amount_in_VND
  plan_restriction:
    release: PLAN_2026_12_R1
    actual_posting_status_and_ledger_filter: do_not_apply_to_plan
  currency: VND_only_no_conversion

shape:
  actual_source_grain: unique_source_document_line
  plan_source_grain: company_productgroup_month_currency_planrelease
  output_grain: company_productgroup_month_currency
  default_rows: [CompanyCode, ProductGroup]
  default_columns: [ActualRevenueVND, PlanRevenueVND, VarianceVND, AttainmentPct]
  allowed_rollups: [CompanyCode, GrandTotal]
  document_drill_in_same_query: not_supported
  evidence_document_access: separate_authorized_source_control_path
  dimension_identity: technical_code_not_translated_text
  sort: CompanyCode_ascending_then_ProductGroup_ascending
  hierarchy: not_used
  zero_suppression: Show
  expected_R0_detail_rows_U_ALL: 4
  totals: semantic_total_cells_distinct_from_detail_rows
  export_gate: test_supported_target_consumer_path_with_same_effective_selection
  result_completeness: no_silent_truncation_or_missing_pages

measures:
  ActualRevenueVND:
    raw_unit: VND
    aggregation: sum_signed_eligible_actual
  PlanRevenueVND:
    raw_unit: VND
    aggregation: sum_unique_eligible_plan_cells
    missing_cell: incomplete_plan_not_zero
  VarianceVND:
    raw_unit: VND
    formula: ActualRevenueVND_minus_PlanRevenueVND_at_current_group
  AttainmentPct:
    representation: percentage_points_87.5_means_87.5_percent
    formula: 100_times_total_actual_divided_by_total_plan_at_current_group
    total_rule: recompute_from_totals_never_sum_or_average_child_percentages
    zero_plan: not_applicable_with_explicit_status_no_numeric_zero_imputation
    incomplete_plan: not_applicable_with_incomplete_data_status
  display:
    money_scale: divide_by_1000000_only_for_display
    money_caption: triệu_VND
    percentage_decimals: 2
    rounding: presentation_only_use_unrounded_values_for_calculation

security:
  launch_and_data_authorization: separate_test_dimensions
  U_ALL: ['1000', '2000']
  U_1000: ['1000']
  U_DENY: no_launch_authorization
  enforcement: actual_and_plan_and_totals_must_respect_source_authorization
  evidence: no_shared_credentials_no_tokens_no_unnecessary_document_details

state_and_operations:
  data_states: [R0, R1]
  state_is_runtime_query_parameter: false
  source_change: R1_adds_D11_001_plus_20000000_VND_to_1000_B
  live_history: no_implicit_as_of_guarantee
  manifest: contract_query_consumer_versions_user_selection_state_timestamp_timezone
  replay: read_only_same_state_same_selection_same_rights_same_result
  freshness_evidence: source_state_or_supported_watermark_not_max_posting_date
  performance_target: assumed_p95_le_3_seconds_30_sequential_warm_runs_single_user
  performance_measurement: run_action_to_complete_grid_cold_run_reported_separately

acceptance:
  R0_U_ALL: {actual_VND: 280000000, plan_VND: 320000000, variance_VND: -40000000, attainment_pct: 87.5}
  R0_U_1000: {actual_VND: 180000000, plan_VND: 200000000, variance_VND: -20000000, attainment_pct: 90}
  R1_U_ALL: {actual_VND: 300000000, plan_VND: 320000000, variance_VND: -20000000, attainment_pct: 93.75}
  amount_tolerance_VND: 0
  percentage_raw_tolerance_points: 0.000001
  display_check: separately_verify_two_decimals_and_unit_label
  completeness_gate: exact_source_keys_and_plan_cells_plus_each_output_group
  release_gate: all_required_cases_pass_with_authorized_reviewer_evidence
```

Khi triển khai, phần ánh xạ kỹ thuật phải được điền bằng metadata thật trước lần chạy nghiệm thu, không để chữ “đã kiểm thử” dựa trên nhãn alias. Nếu runtime hoặc consumer không trả được giá trị phần trăm thô với dung sai nêu trên, phải thống nhất biểu diễn và dung sai mới trước khi ký nhận; không chỉ sửa bảng expected cho khớp kết quả sai.

Với trạng thái tỷ lệ không áp dụng, cần chứng minh cả cách biểu diễn từ query và cách consumer hiển thị. Có thể cần measure trạng thái/adapter được duyệt khi khả năng tiêu thụ không giữ nguyên trạng thái nguồn. Không tự giả định chuỗi `N/A` là một giá trị số hợp lệ của mọi engine.

## 8. Từ hợp đồng sang ma trận nghiệm thu

Mỗi ca phải chỉ ra đầu vào, danh tính chạy, trạng thái nguồn, kết quả mong đợi và bằng chứng. Các ca thay đổi dữ liệu dưới đây **độc lập**, luôn khôi phục R0 trước ca tiếp theo trừ ca ghi rõ R1. Các kiểm tra số học là expected thiết kế, không phải log xác nhận hệ thống đã chạy.

| Mã | Điều kiện và thao tác | Kết quả mong đợi | Bằng chứng tối thiểu |
|---|---|---|---|
| AT01 | R0, U_ALL, tháng 12, hai công ty, drill công ty/nhóm SP | Đúng 4 hàng chi tiết; total 280/320/-40 và 87,50% | Manifest, raw measures/unit, grid, 7 khóa actual và 4 ô plan |
| AT02 | Như AT01, gộp chỉ theo công ty rồi grand total | 1000: 180/200/90%; 2000: 100/120/83,33%; tổng 87,50% | Kết quả ở cả hai cấp, không trung bình phần trăm |
| AT03 | R0, U_1000, request cả hai công ty | Chỉ dữ liệu được phép; total 180/200/-20/90%; không rò phần 2000 | Kết quả người dùng giới hạn, kiểm tra value help và đường xuất nếu hỗ trợ |
| AT04 | U_DENY mở cùng đường tiêu thụ | Bị chặn quyền khởi chạy, không trả dữ liệu | Kết quả kiểm thử quyền, không dùng tài khoản admin thay thế |
| AT05 | R0, kiểm tra D01, D08, D09, D10 | D01 được tính theo posting date; ba dòng D08–D10 bị loại đúng lý do | Tập khóa nguồn hợp lệ và selection hiệu lực |
| AT06 | R0, soi nhóm 2000/B với Show | Hàng còn hiện, actual 0, plan 20, tỷ lệ 0%; D06 và D07 đều có ở bằng chứng nguồn | Grid cộng với kiểm soát khóa, không chỉ ảnh total |
| AT07 | R0, chạy cùng request hai lần không đổi nguồn/quyền | Hai kết quả bằng nhau, không tạo thêm fact | Hai manifest và kiểm tra nguồn không phát sinh bản sao |
| AT08 | Chuyển từ R0 sang R1, giữ lựa chọn và quyền U_ALL | 8 dòng actual hợp lệ; tổng 300/320/-20 và 93,75% | Hai trạng thái nguồn, hai manifest, kết quả R0 được lưu riêng |
| AT09 | R0, đổi riêng P04 từ 20 thành 0 | 2000/B: actual 0, plan 0, tỷ lệ không áp dụng; tổng 280/300 và 93,33% | Giá trị thô, trạng thái mẫu số 0 và hiển thị không phải 0% |
| AT10 | R0, bỏ riêng P04 | Cảnh báo thiếu plan ở 2000/B và total; không công bố tỷ lệ hoàn thành toàn bộ như đủ dữ liệu | Kiểm tra completeness và trạng thái không áp dụng |
| AT11 | R0, thêm bản sao P01 cùng khóa ô plan | Kiểm tra chất lượng phát hiện trùng, chặn chấp nhận; không coi plan 400 là hợp lệ | Kết quả kiểm tra uniqueness trước khi nhận số |
| AT12 | R0, cùng người/lựa chọn, xuất tại consumer được cam kết | Đúng 4 detail và total phân biệt; raw/scale/unit không đổi nghĩa; không mất hàng | File xuất được phép, mapping cột và đối chiếu với query |
| AT13 | R0, bỏ tháng hoặc danh sách công ty rỗng | Bị từ chối theo hợp đồng, không ngầm chạy toàn bộ lịch sử/công ty | Lỗi kiểm soát đầu vào và không có kết quả mở rộng |
| AT14 | R0, kịch bản hiệu năng đã mô tả | Đo và so p95 với mục tiêu giả định; cold run/lỗi báo riêng | 30 số đo, cấu hình và kết quả đầy đủ, không ghi đạt khi chưa đo |

AT03 không được triển khai chỉ bằng ẩn dòng 2000 sau khi consumer đã nhận đầy đủ dữ liệu. Quyền phải ngăn truy cập trái phép tại nguồn/đường tiêu thụ phù hợp; UI hiding không phải bằng chứng an toàn.

AT11 chọn **chặn chất lượng dữ liệu**, không tự “deduplicate” bằng cách lấy MAX tùy ý. Nếu hai ô cùng khóa nhưng giá trị khác nhau, việc giữ một ô có thể che sai phiên bản hoặc sai quy trình phát hành plan. Quy tắc uniqueness và người xử lý lỗi phải được chủ provider nhận trách nhiệm.

Trong AT10, tổng plan của các ô còn tồn tại là 300 triệu nhưng đó là **tổng quan sát chưa đầy đủ**, không phải kế hoạch hợp lệ toàn phạm vi. Nếu hiển thị nó để điều tra, phải gắn rõ trạng thái thiếu. Không dùng cùng nhãn total hợp lệ như AT09, nơi P04 tồn tại và thực sự bằng 0.

### 8.1. Gói bằng chứng để bàn giao

Một bộ hồ sơ gọn gồm:

1. Bản hợp đồng có version và nội dung đã chấp nhận.
2. Ánh xạ alias sang metadata/runtime thực tế cùng release.
3. Danh sách ca thử và người chịu trách nhiệm từng ca.
4. Manifest từng lần chạy, kết quả raw và kết quả hiển thị.
5. Đối chiếu nguồn: khóa, số dòng, số tiền, ô plan và ngoại lệ.
6. Ma trận quyền và bằng chứng chạy bằng tài khoản đúng vai trò.
7. Kết quả consumer/export/performance trong phạm vi được cam kết.
8. Các giới hạn còn lại và quyết định chấp nhận hoặc chặn phát hành.

Không lưu toàn bộ chứng từ nhạy cảm vào kho tài liệu ai cũng xem được. Tài liệu giao cho đội báo cáo có thể dùng số tổng và tham chiếu bằng chứng nguồn; hồ sơ chi tiết đặt ở nơi người kiểm tra có quyền tương ứng.

## 9. Thay đổi hợp đồng mà không âm thầm làm sai báo cáo

“Query chạy không lỗi” không đồng nghĩa thay đổi tương thích. Trước khi phát hành phiên bản mới, so sánh cả schema, selection, ngữ nghĩa, quyền và khả năng consumer.

| Thay đổi | Rủi ro với bên xây báo cáo | Cách xử lý |
|---|---|---|
| Chỉ sửa nhãn nhưng giữ ID/đơn vị/ngữ nghĩa | Người dùng hiểu khác; logic dựa nhãn có thể hỏng | Báo thay đổi, thử text/locale; consumer không nên khóa theo nhãn |
| Thêm measure tùy chọn | Có thể đổi metadata hoặc bố cục tự động | Xác nhận consumer bỏ qua an toàn và giữ kết quả cũ |
| Đổi default tháng | Cùng thao tác trả tập dữ liệu khác | Công bố thay đổi selection, chạy hồi quy, cân nhắc phiên bản không tương thích |
| Đổi posting date sang document date | Chứng từ chuyển kỳ dù tên cột không đổi | Xem là thay đổi ngữ nghĩa lớn, cần phê duyệt nghiệp vụ |
| Đổi đơn vị từ VND sang triệu VND ở raw | Báo cáo có thể tiếp tục chia scale, sai một triệu lần | Không đổi ngầm; đổi định danh/phiên bản và migration consumer |
| Đổi công thức tỷ lệ hoặc sign | Tổng và màu cảnh báo thay đổi | Chạy lại fixture nhiều cấp, chấp nhận lại nghiệp vụ |
| Đổi provider, service hoặc connection | Mất query discovery, quyền hoặc feature | Thử lại đường tiêu thụ thực và ma trận quyền |
| Mở thêm chiều drilldown | Plan có thể nhân bản hoặc bị phân bổ không có cơ sở | Chỉ công bố sau khi thiết kế grain và kiểm thử đầy đủ |

Có thể dùng quy ước phiên bản nội bộ `MAJOR.MINOR.PATCH`: tăng MAJOR khi phá ngữ nghĩa/giao diện đã cam kết, MINOR khi bổ sung tương thích đã chứng minh, PATCH cho sửa tài liệu không đổi kết quả. Đây là quy ước quản trị của nhóm, không phải cơ chế SAP tự áp đặt.

Mỗi yêu cầu thay đổi nên có: lý do, đối tượng ảnh hưởng, khác biệt trước/sau, ca hồi quy, người chấp nhận, thời điểm hiệu lực và cách quay lại phiên bản cũ được hỗ trợ. Nếu tạm duy trì hai phiên bản, ghi thời hạn ngừng phiên bản cũ và danh sách báo cáo phải chuyển; không chỉ đổi tên query rồi để bên tiêu thụ tự phát hiện.

Cả lỗi dữ liệu nguồn và lỗi query đều cần người xử lý, nhưng không gộp thành một loại. Ví dụ thiếu P04 là chất lượng plan; total bằng trung bình phần trăm là lỗi semantic/consumer. Người nhận lỗi cần manifest và ca tái hiện, không cần mật khẩu của người báo lỗi.

## 10. Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện | Vì sao dễ bỏ sót | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Chỉ giao ảnh tổng | Ảnh có 280 triệu như mong đợi | Sai phân bổ hoặc thiếu dòng vẫn được chấp nhận | Bổ sung selection/user, so khóa nguồn và từng ô công ty/nhóm SP trước khi so total. |
| Không ghi quy tắc dấu | Tập thử chưa có điều chỉnh nên tổng vẫn khớp | Credit/điều chỉnh âm bị đổi thành doanh thu dương | Ghi measure có dấu, dùng D01 +120 và D02 -20 để kiểm tra actual 100, không phải 140. |
| Cộng plan sau khi join dòng actual | Nhóm một chứng từ chưa lộ lỗi | P01 bị cộng lặp, kéo sai plan và tỷ lệ | Giữ hạt plan độc lập; thử nhóm 1000/A có hai dòng actual nhưng plan chỉ 80. |
| Dùng trung bình tỷ lệ | Mẫu số gần nhau khiến sai ít | Grand total phản ánh trọng số sai | Tính 100 × tổng actual / tổng plan ở mỗi cấp; R0 phải là 87,50%, không phải 72,92%. |
| Dùng document date thay posting date | Phần lớn chứng từ có hai ngày giống nhau | Doanh thu bị chuyển nhầm kỳ | Ghi rõ trường ngày và biên bao gồm; D01 document date 30/11 vẫn thuộc tháng 12 theo posting date 01/12. |
| Mất cặp +5/-5 | Tổng doanh thu không đổi | Báo cáo tiền đúng nhưng thiếu chứng từ | So tập bảy khóa hợp lệ, bắt buộc có D06 và D07; checksum tiền không thay kiểm tra tập khóa. |
| Lấy quyền admin làm chuẩn | Admin thấy đủ số | Chưa phát hiện quyền thiếu hoặc thừa của người nghiệp vụ | Chạy U_1000 và U_DENY độc lập; lưu danh tính thực thi, selection và kết quả được phép. |
| Chỉ ẩn công ty ở giao diện | Grid không hiện dòng cấm | Dữ liệu đã tới consumer và có thể lộ khi xuất | Chặn ở nguồn/đường tiêu thụ phù hợp; kiểm tra totals, value help và export bằng U_1000, không chỉ grid. |
| Bỏ currency hoặc nhầm scale | Biểu đồ vẫn có nhãn VND | Tổng lẫn tiền tệ hoặc sai một triệu lần | Giữ raw `280000000` cùng VND, chỉ chia một triệu ở trình bày; so file xuất và nhãn đơn vị riêng. |
| Quy thiếu plan thành 0 | Công thức không còn lỗi rỗng | Tỷ lệ thiếu dữ liệu trông như đầy đủ | Tách missing cell và zero denominator; thiếu P04 phải báo incomplete, không xuất 93,33% như total hợp lệ. |
| Gọi số live là snapshot chốt | Kỳ chọn không đổi | Không giải thích được số thay đổi khi có dữ liệu muộn | Ghi trạng thái nguồn/chính sách chạy lại; lưu bằng chứng R0 riêng, R1 thêm D11 phải lên actual 300. |
| Đánh dấu export đạt từ preview | Preview xem được dữ liệu | Cam kết chức năng chưa được thử hoặc không được hỗ trợ | Thử đúng ứng dụng/consumer, đường xuất và quyền đã cam kết; không dùng ảnh preview thay file xuất. |
| Bỏ qua result limit | Trang đầu có dữ liệu đẹp | Mất hàng trong file xuất hoặc cộng lại total sai | Kiểm tra số hàng và lấy đủ kết quả bằng cơ chế consumer hỗ trợ; phân biệt detail/subtotal/total trước đối chiếu. |
| Chỉ đổi status tài liệu khi nâng cấp | File contract vẫn mở được | Binding, biến hoặc quyền ở release mới có thể đã hỏng | Chạy lại discovery/binding runtime, service, biến, ma trận quyền và ca hồi quy trên đúng release trước ký nhận. |

## 11. Bài thực hành

Các bài tập độc lập, mỗi bài có dữ kiện cần dùng ngay trong đề; không cộng dồn thay đổi giữa các bài. Dùng triệu VND cho tính nhẩm; khi bàn giao expected raw amount phải đổi về VND. Không cần truy cập tenant để giải phần số học.

### Bài tập 1 — Bổ sung hợp đồng bị thiếu

**Đầu vào:** Bạn chỉ nhận ghi chú: “Query doanh thu tháng, có actual, plan và %; SAC dùng được; total 280”, kèm ảnh preview tổng; chưa có metadata, đơn vị, selection hay hồ sơ quyền.

**Đầu ra cần nộp:** Viết ít nhất tám mục hợp đồng phải bổ sung trước khi đội báo cáo xây story, nêu dữ kiện hoặc bằng chứng cần yêu cầu cho từng mục. Bắt buộc có danh tính kỹ thuật, hạt và quyền. Chỉ ra ít nhất ba kết luận ảnh preview không thể chứng minh; không tự điền query ID hoặc ghi rằng đã chạy tenant.

<details>
<summary>Tự đối chiếu bài tập 1</summary>

Một đáp án đạt có thể dùng mười mục sau; đây là yêu cầu bổ sung, không phải dữ kiện đã được xác minh từ ảnh:

| Mục cần bổ sung | Dữ kiện hoặc bằng chứng cần yêu cầu và lý do |
|---|---|
| 1. Môi trường và release | Tenant/client logic, môi trường kiểm thử và release thực tế, kèm metadata vận hành được phép; tránh dùng hướng dẫn khác nhánh sản phẩm. |
| 2. Danh tính kỹ thuật | Provider, query runtime ID, service và loại exposure từ discovery/metadata; không đoán ID từ nhãn trên ảnh. |
| 3. Consumer được hỗ trợ | Connection logic, model/story/app và phiên bản, kèm kết quả thử đường tiêu thụ; chữ “SAC dùng được” chưa chứng minh tương thích. |
| 4. Selection và phạm vi actual | Khoảng posting date với hai đầu bao gồm, ledger, trạng thái đã ghi sổ, sign, biến/filter và giá trị hiệu lực từ manifest; không tự suy total 280 thuộc kỳ nào. |
| 5. Hạt và plan | Khóa dòng actual, phiên bản/khóa ô plan, grain đầu ra và chiều rollup hỗ trợ, kèm kiểm tra uniqueness; ngăn plan lặp theo số chứng từ. |
| 6. Từ điển measure | Công thức actual/plan/chênh lệch/tỷ lệ ở từng cấp, unit/currency, raw/scale và làm tròn; cần expected nhiều cấp để không trung bình phần trăm. |
| 7. Zero và missing | Quy tắc hàng zero, ô plan thiếu, mẫu số 0 và suppression, kèm ca riêng; không dùng một số 0 che nhiều trạng thái. |
| 8. Quyền | Ma trận quyền mở và quyền dữ liệu cùng kết quả chạy bằng người giới hạn quyền/bị từ chối; ảnh tài khoản rộng quyền không chứng minh an toàn của totals hoặc export. |
| 9. Trạng thái nguồn | Thời điểm/lần tải, timestamp có múi giờ và chính sách dữ liệu muộn/chạy lại; cần đối chiếu đúng trạng thái, không gọi dữ liệu live là snapshot. |
| 10. Nghiệm thu và xuất dữ liệu | Bộ expected theo nhóm/tổng, tập khóa và số dòng nguồn, đường export, giới hạn hàng và bằng chứng lấy đủ kết quả; ảnh trang đầu không chứng minh tính đầy đủ. |

Ít nhất ba kết luận ảnh không chứng minh được là đúng tập khóa nguồn, không nhân bản plan và đúng quyền người giới hạn. Ảnh cũng không xác nhận đúng mẫu số, raw unit hay khả năng xuất dữ liệu. Không thể ký nhận chỉ vì số tổng trông hợp lý.

</details>

### Bài tập 2 — Tìm lỗi không lộ ở grand total

**Đầu vào:** Cùng kỳ, VND và người đủ quyền, tập actual hợp lệ gồm D01/1000/A=120, D02/1000/A=-20, D03/1000/B=80, D04/2000/A=150, D05/2000/A=-50, D06/2000/B=5 và D07/2000/B=-5 (triệu VND). Plan duy nhất theo ô là 1000/A=80, 1000/B=120, 2000/A=100, 2000/B=20. Chuẩn tỷ lệ là 100 × actual/plan ở ngữ cảnh hiện hành; giữ hàng zero, không làm tròn trước tính.

Bản X trả actual `1000/A=80`, `1000/B=100`, `2000/A=100`, `2000/B=0` và plan đúng. Bản Y trả actual đúng `100/80/100/0` theo thứ tự bốn ô đó nhưng hồ sơ nguồn chỉ có D01–D05.

**Đầu ra cần nộp:** Kết luận đạt/không đạt cho từng bản, bằng chứng phát hiện từng lỗi, tỷ lệ của hai ô sai trong X và total chuẩn. Giải thích vì sao chỉ so grand total không đủ; ghi raw total actual bằng VND.

<details>
<summary>Tự đối chiếu bài tập 2</summary>

Không bản nào đạt. X vẫn tổng actual 280 nhưng sai phân bổ: 1000/A thiếu 20, 1000/B thừa 20. Tỷ lệ sai ở hai ô là 100% và khoảng 83,33%, thay vì 125% và 66,67%. Đối chiếu theo công ty/nhóm SP phát hiện được. Y mất D06 và D07 có tổng ròng 0; so total hay bốn ô tiền không thấy lỗi. Kiểm tra tập khóa nguồn và 7 dòng actual hợp lệ phát hiện thiếu hai dòng, dù số hàng query vẫn có thể là 4 nhờ plan. Total chuẩn là actual 280, plan 320, chênh lệch -40 triệu VND và hoàn thành 87,50%; raw total actual là `280000000 VND`.

</details>

### Bài tập 3 — Phân biệt plan bằng 0 và thiếu plan

**Đầu vào:** Actual theo bốn ô 1000/A, 1000/B, 2000/A, 2000/B lần lượt là `100, 80, 100, 0` triệu VND. Plan có bốn ô bắt buộc P01–P04 tương ứng `80, 120, 100, 20`; mẫu số 0 cho tỷ lệ không áp dụng, thiếu ô plan làm trạng thái tổng không đầy đủ. Ca A chỉ đổi P04 thành 0. Ca B độc lập, chỉ xóa P04 khỏi bộ ban đầu. Actual không đổi, không có ô khác.

**Đầu ra cần nộp:** Với mỗi ca, nêu actual/plan quan sát toàn bộ, trạng thái tỷ lệ 2000/B, giá trị hoặc trạng thái tỷ lệ total và quyết định có được công bố nó như dữ liệu đủ hay không. Giải thích vì sao hai tổng plan quan sát bằng nhau không dẫn đến cùng kết luận.

<details>
<summary>Tự đối chiếu bài tập 3</summary>

Cả hai ca có actual 280 và tổng plan quan sát 300. Ca A có đầy đủ bốn ô plan: 2000/B mẫu số 0 nên tỷ lệ không áp dụng, nhưng total có mẫu số 300 hợp lệ và tỷ lệ 280/300 × 100 ≈ 93,33%. Ca B thiếu một ô bắt buộc: 2000/B và total mang trạng thái thiếu plan; không được công bố 93,33% như tỷ lệ toàn phạm vi đầy đủ. Không thể suy ra hai trạng thái là một chỉ từ tổng plan quan sát.

</details>

### Bài tập 4 — Quyền và thay đổi nguồn

**Đầu vào:** R0 có công ty 1000 actual 180/plan 200, công ty 2000 actual 100/plan 120 (triệu VND); plan đầy đủ, cùng VND và tháng hạch toán 12/2026. R1 chỉ bổ sung D11/001 hợp lệ vào công ty 1000/nhóm B, +20 triệu, không đổi plan hay dữ liệu công ty 2000. U_1000 được mở query nhưng chỉ được đọc công ty 1000; request vẫn chọn cả hai công ty và quyền phải áp cho grid, totals lẫn xuất dữ liệu. Định nghĩa chênh lệch là actual − plan, tỷ lệ là 100 × actual/plan.

**Đầu ra cần nộp:** Tính actual, plan, chênh lệch và tỷ lệ U_1000 được xem ở R1; lập quyết định nghiệm thu nếu file xuất cùng lần chạy có total actual 300 triệu. Nêu ít nhất hai bằng chứng cần giữ để phân biệt thay đổi nguồn hợp lệ với rò quyền, và viết một tiêu chí hồi quy kiểm tra sửa lỗi xuất.

<details>
<summary>Tự đối chiếu bài tập 4</summary>

U_1000 ở R1 chỉ thấy công ty 1000: actual 200, plan 200, chênh lệch 0 và tỷ lệ 100%. Total actual 300 trong file xuất không đúng phạm vi người dùng này; cần chặn nghiệm thu và điều tra đường xuất/danh tính thực thi/bộ lọc, không coi đó là khác biệt làm tròn. Giữ manifest R0/R1 cùng bằng chứng D11 được thêm hợp lệ, và manifest/ma trận quyền U_1000 cùng kết quả grid/export. Nguồn tăng 20 là hợp lệ; lộ phần công ty 2000 là lỗi riêng. Tiêu chí hồi quy: **Given** U_1000, nguồn R1 và request hai công ty, **When** xuất bằng đường consumer đã cam kết, **Then** chỉ có phạm vi 1000 với raw actual `200000000 VND`, plan `200000000 VND`, chênh lệch 0, tỷ lệ 100%; không có chi tiết hay tổng tiết lộ công ty 2000, và kết quả khớp grid.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao tên CDS view và screenshot chưa phải hợp đồng truy vấn?
2. Khi đổi drilldown từ nhóm sản phẩm sang công ty, tỷ lệ tổng phải tính thế nào?
3. Một người mở được InA query có mặc nhiên được đọc mọi công ty không?
4. Tại sao chạy cùng tháng hai lần có thể ra hai số đúng khác nhau?
5. Đổi raw measure từ VND sang triệu VND nhưng giữ nguyên tên kỹ thuật có phải chỉ là đổi định dạng không? Vì sao consumer cần được kiểm thử lại?

<details>
<summary>Gợi ý trả lời</summary>

1. Còn thiếu loại/runtime/provider, đường tiêu thụ, selection, grain, ngữ nghĩa, quyền, trạng thái nguồn và ca nghiệm thu. Screenshot chỉ phản ánh một ngữ cảnh chạy.
2. Tính lại từ tổng actual và tổng plan trong phạm vi công ty hoặc toàn bộ; không cộng/trung bình tỷ lệ con. R0 toàn bộ là 280/320 × 100 = 87,50%.
3. Không. Quyền khởi chạy và quyền dữ liệu phải được xác nhận riêng; actual, plan, totals và đường xuất đều phải tuân thủ phạm vi được phép.
4. Nguồn có thể nhận chứng từ muộn, plan được đổi phiên bản hoặc master data/quyền thay đổi. Phải so manifest và trạng thái nguồn. Live không tự bảo đảm snapshot lịch sử.
5. Không. Raw unit thay đổi là thay đổi giao diện/ngữ nghĩa đã cam kết: consumer đang chia một triệu để trình bày có thể chia lần nữa và làm số sai một triệu lần. Phải đánh giá thay đổi không tương thích, công bố phiên bản/ánh xạ mới và chạy hồi quy raw, scale, nhãn lẫn export; chỉ sửa định dạng không đủ bảo vệ báo cáo cũ.

</details>

## 13. Checklist nghiệm thu trước khi bàn giao

- [ ] Câu hỏi nghiệp vụ và phạm vi doanh thu có chủ sở hữu chịu trách nhiệm.
- [ ] Đã ghi môi trường, release, loại provider, query runtime và service thực tế.
- [ ] Đường connection/model/story hoặc ứng dụng đích được xác định, không dùng alias minh họa để ký nhận.
- [ ] Tất cả biến, filter cố định, restricted measure và giá trị hiệu lực có thể tái hiện.
- [ ] Thời gian nghiệp vụ, biên khoảng ngày và lịch/kỳ tài chính được phân biệt.
- [ ] Hạt actual, plan, đầu ra và các chiều drilldown hỗ trợ được ghi rõ.
- [ ] Measure có nguồn, sign, aggregation, công thức total, unit/currency và chính sách làm tròn.
- [ ] Zero, không có hàng, thiếu plan và chia cho 0 có cách xử lý riêng.
- [ ] Suppression, totals, sort, result limit và đường export được thỏa thuận.
- [ ] Quyền mở và quyền dữ liệu đã có ca thử cho người đủ quyền, giới hạn quyền và bị từ chối.
- [ ] Có đối chiếu khóa nguồn, số dòng, từng nhóm và tổng, không chỉ ảnh grand total.
- [ ] Có ca cặp bù nhau, nhiều dòng trên một ô plan và tỷ lệ ở nhiều cấp.
- [ ] Trạng thái nguồn/lần tải, timestamp và chính sách ghi bổ sung/chạy lại được ghi rõ.
- [ ] Hiệu năng có điều kiện đo, kết quả thực đo và giới hạn; không trộn với độ mới dữ liệu.
- [ ] Thay đổi hợp đồng có version, người chấp nhận, ca hồi quy và thông báo consumer.
- [ ] Bằng chứng không chứa credentials và được chia sẻ đúng phạm vi quyền.

## 14. Kết luận

Một hợp đồng tốt giúp người làm báo cáo xây đúng mà không cần đoán. Điều kiện bàn giao không phải “query có số”, mà là **cùng đối tượng, cùng lựa chọn, cùng ngữ nghĩa, cùng quyền và cùng trạng thái nguồn thì phải giải thích được từng kết quả**. Khi trạng thái nguồn hoặc hợp đồng thay đổi, phải chỉ ra điều gì đổi và ca nào chứng minh thay đổi đó được chấp nhận.

## 15. Tài liệu tham khảo

Nguồn SAP chính thức dùng để kiểm chứng các điểm kỹ thuật trong bài; ví dụ, số liệu và quy ước hợp đồng là thiết kế học tập riêng. Tài liệu theo release phải được đối chiếu với hệ thống thực tế, không áp dụng máy móc mô tả Public Edition 2608 cho mọi hệ SAP:

1. [Custom Analytical Queries and Services, SAP S/4HANA Cloud Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html?locale=en-US&state=PRODUCTION&version=2608.500): khả năng thiết kế query, exposure và zero suppression.
2. [CDS DDL — Analytical Query, ABAP Keyword Documentation](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-define-transient-view-entity-as-projection-on-analytical-query?locale=en-US&state=PRODUCTION&version=latest): transient entity, provider contract, projected entity và access control.
3. [Query Modeling, ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/query-modeling): phân biệt SQL query và analytical projection được ABAP Analytical Engine xử lý.
4. [Adding Custom Queries Using an InA Service, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html?locale=en-US&state=PRODUCTION&version=2608.500): phân biệt launch authorization và DCL trong kịch bản review booklet.
5. [Live Data Connections to SAP S/4HANA, SAP Analytics Cloud](https://help.sap.com/doc/00f68c2e08b941f081002fd3691d86a7/2023.20/en-US/d2a1edf7cda74315a2c5052de8a3a4eb.html): đường live connection và các nhánh hệ thống nguồn; bản liên kết 2023.20, cần kiểm tra lại khả năng ở release đích.
6. [How to Preview Multidimensional Analysis, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/3fa841667b624609834cf29f6a4ecdac.html): kênh preview và giới hạn export trong phạm vi được mô tả.
7. [Configuring Fields of the Query, ABAP Platform 2021](https://help.sap.com/docs/ABAP_PLATFORM_2020/b5670aaaa2364a29935f40b16499972d/cc4f03e7e20a4542bd8c19e9b70ae039.html?locale=en-US&state=PRODUCTION&version=202110.latest): restricted/calculated measures, biểu diễn field và hàm xử lý phép chia; không dùng làm cam kết tính năng cho mọi release.
