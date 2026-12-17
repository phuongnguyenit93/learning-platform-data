# Xác định cấp chi tiết của fact trước khi thêm các dimension

> **Trọng tâm bài học:** Cấp chi tiết phải nói rõ một dòng của fact đại diện cho quan sát nào, trong ảnh dữ liệu, phạm vi và vai trò số đo nào. **Nguyên tắc cốt lõi:** Chốt grain và expected trước khi thêm dimension; nghiệm thu riêng khóa, payload, đơn vị và tính cộng được, vì một tổng đúng không chứng minh mô hình đúng.

## Mục tiêu học tập

- Viết câu grain có phạm vi, ảnh dữ liệu và định danh đủ để phân biệt item, header, snapshot và attempt.
- Tính số dòng, khóa, header và các tổng kiểm soát riêng currency hoặc đơn vị từ fixture.
- Kiểm chứng namespace, dòng 0, replay và payload bù trừ mà không dùng DISTINCT để che lỗi.
- Phân loại số đo item, header, số dư, tỷ lệ và distinct count theo điều kiện tổng hợp.
- Thiết kế grain mới khi thêm currency role hoặc tổng hợp, kèm bridge đóng góp không nhân số đo.
- Lập hồ sơ PASS/HOLD có giới hạn và cổng kiểm trước khi đưa dimension vào mô hình.

Một báo cáo có thể đúng tổng tiền nhưng đã mất dòng chứng từ bằng 0. Một mô hình có thể có đủ số dòng nhưng cộng số tiền đầu chứng từ hai lần. Cả hai lỗi đều bắt đầu từ câu hỏi chưa được trả lời: **mỗi dòng của fact đại diện cho điều gì?**

Bài thuộc chương **Mô hình Datasphere** của module **SAP_DATA_ANALYTICS**. Mục tiêu là xây dựng một hợp đồng cấp chi tiết có thể kiểm chứng trước khi nối dữ liệu chủ, tạo association hoặc đưa dữ liệu vào analytic model. Nội dung đi từ chứng từ nguồn đến khóa, số đo, phép tổng hợp và biên bản nghiệm thu; không dạy lại toàn bộ trình thiết kế view hay mọi kỹ thuật kho dữ liệu.

**Ranh giới thực hành:** Tên nguồn, công ty, chứng từ, số tiền, ảnh dữ liệu và object trong bài đều là tổng hợp. SQL là bản thiết kế phép đọc; JavaScript chỉ tính trên hằng số trong bộ nhớ. Không có kết nối SAP, truy vấn tenant, triển khai, thay quyền, tải dữ liệu thật hoặc công bố model. Những kết luận PASS phía dưới chỉ áp dụng cho fixture đã nêu, không xác nhận SAP runtime.

## 1. Grain là một mệnh đề về ý nghĩa, không chỉ một danh sách cột

### 1.1 Viết câu “một dòng là…” trước khi chọn khóa

*Grain*, hay cấp chi tiết, nói chính xác một dòng biểu diễn một quan sát nào trong nghiệp vụ. Một câu có thể kiểm được cần nêu:

- Đối tượng hoặc sự kiện được quan sát.
- Phạm vi hệ thống và tổ chức.
- Thời điểm, kỳ hoặc ảnh dữ liệu mà quan sát có hiệu lực.
- Mức chi tiết nhỏ nhất được giữ.
- Các biến thể như ledger, phiên bản kế hoạch hoặc vai trò tiền tệ nếu chúng làm xuất hiện những quan sát khác nhau.

Ví dụ quá mơ hồ là “mỗi dòng là một giao dịch”. Nó không cho biết giao dịch là đầu chứng từ, dòng chứng từ, lần nhận lại cùng dòng hay tổng theo khách hàng trong ngày. Câu rõ hơn cho bài này là:

> Trong ảnh đầy đủ `SYN_GRAIN_S0`, một dòng của `F_REVENUE_ITEM_DOC` là một dòng doanh thu nguồn hiện hành của một chứng từ, phân biệt bởi hệ thống, client, ledger, công ty, năm tài chính, số chứng từ và số dòng; chỉ lấy ledger `0L`, chỉ giữ vai trò tiền tệ chứng từ `DOC`, giữ cả dòng âm và dòng bằng 0.

“Doanh thu nguồn” ở đây là tập dòng đã được chủ dữ liệu giả định chọn sẵn cho bài. Đây không phải toàn bộ bút toán cân đối của một chứng từ và không phải quy tắc chọn tài khoản doanh thu chuẩn SAP. Nếu chưa có hợp đồng trích xuất thật, không suy từ tên `F_REVENUE_ITEM_DOC` ra nội dung của ACDOCA, BSEG hay một CDS cụ thể.

### 1.2 Phân biệt năm thứ dễ bị gọi chung là khóa

| Khái niệm | Trả lời câu hỏi | Ví dụ trong bài |
|---|---|---|
| Grain nghiệp vụ | Một dòng có nghĩa gì? | Một dòng doanh thu chứng từ tại ảnh S0, ledger 0L và vai trò DOC |
| Khóa nhận dạng trong miền nguồn | Hai dòng nào là cùng một đối tượng? | Bộ bảy trường nguồn của dòng chứng từ |
| Khóa output | Một dòng của kết quả hiện tại được nhận dạng bằng gì? | Bộ nguồn ở fact chi tiết; bộ cột nhóm ở fact tổng hợp |
| Mã kỹ thuật của lần nhận | Bản sao này đến từ lần đọc hoặc attempt nào? | Mã run/receipt, không tự là giao dịch mới |
| Key khai báo trong công cụ | Model đang cam kết cột nào duy nhất? | Thuộc tính Key ở entity, phải đối chiếu với hợp đồng và dữ liệu |

Một UUID mới cho mỗi lần nhận có thể làm mọi dòng vật lý “duy nhất”, kể cả khi một dòng chứng từ bị nạp hai lần. Ngược lại, một bộ khóa đủ về nghiệp vụ vẫn có thể xuất hiện hai lần ở staging do replay. Vì vậy cần báo riêng số dòng vật lý, số khóa nghiệp vụ phân biệt và số bản sao dư.

SAP Datasphere cho phép đặt cột khóa để nhận dạng duy nhất và yêu cầu các giá trị khóa không null. Đặc biệt, tài liệu phân biệt rằng Fact có thể khai báo key attributes nhưng không bắt buộc phải có; điều đó **không miễn yêu cầu thiết kế grain và kiểm trùng** cho sản phẩm dữ liệu. Việc đánh dấu Key không phải một thao tác khử trùng hay bằng chứng mọi dữ liệu đã đúng. [SAP: Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md).

### 1.3 Grain của ảnh hiện tại khác grain của lịch sử

Fact hiện tại trong bài giữ một trạng thái cho mỗi khóa nguồn ở S0. Nếu lưu cả S0 và S1 làm lịch sử snapshot, mỗi khóa nguồn có thể có hai dòng hợp lệ, nhưng grain mới phải bao gồm định danh snapshot. Không được cộng hai snapshot như hai phát sinh doanh thu độc lập. Nếu lưu sự kiện thay đổi, event ID và kiểu I/U/D lại là một hợp đồng khác; một after-image không mặc nhiên là số gia để SUM.

Tương tự, `run_id` nên giúp tìm bằng chứng xử lý, không được âm thầm trở thành thành phần khiến một replay được tính như giao dịch mới. Câu “mỗi khóa chỉ một dòng” luôn phải đi kèm “trong ảnh, phiên bản và loại sản phẩm nào”.

## 2. Chốt hợp đồng trước khi thêm dimension

### 2.1 Hợp đồng của tình huống SYN_GRAIN_S0

| Mục | Giá trị cố định của lab |
|---|---|
| Câu hỏi nghiệp vụ | Phân tích các dòng doanh thu đã chọn theo sản phẩm, công ty và kỳ; có thể lần về dòng nguồn |
| Ảnh đối chiếu | `SYN_GRAIN_S0`, giả định đầy đủ và bất biến cho mọi ca độc lập |
| Phạm vi nguồn | Hai hệ thống giả lập S4A/S4B; client 100/200 theo đúng bảng fixture |
| Ledger | Chỉ `0L`; dòng `2L` giữ ở đầu vào để chứng minh cổng phạm vi |
| Năm/kỳ | Có 2025-11 và 2026-11; năm tài chính giữ trong định danh |
| Grain fact cơ sở | Một dòng doanh thu chứng từ hiện hành, vai trò tiền DOC |
| Khóa dòng | `system, client, ledger, company, fiscalYear, document, item` |
| Khóa đầu chứng từ | Cùng bộ trên nhưng không có `item` |
| Giá trị tiền | `signedMinor`: số nguyên có dấu, đơn vị nhỏ nhất theo từng currency trong fixture |
| Vai trò tiền | `DOC`, không trộn với bản quy đổi LOCAL |
| Dòng cần giữ | Mọi dòng trong scope, kể cả âm, 0 và tham chiếu chưa có tên |
| Không nằm trong grain | Nhãn R01, tên sản phẩm, tên khách, thời điểm mở preview hoặc attempt |
| Kết luận toàn vẹn | Không thiếu/thừa/lặp khóa và không sai payload so với expected độc lập |
| Kết luận dimension | Kiểm riêng domain, uniqueness, coverage và hiệu lực trước khi làm giàu |

Khóa này là **hợp đồng của lab**, không phải danh sách khóa áp dụng sẵn cho mọi CDS hoặc bảng SAP. Trên nguồn thật, cần xác minh metadata, quan hệ header–item, loại ledger, tiền tệ, năm tài chính và cả phần lọc ở extraction. Một trường hằng trong mẫu nhỏ vẫn có thể cần thiết để giữ namespace khi mở rộng phạm vi.

### 2.2 Ba phương án grain có thể đều hợp lệ nhưng phục vụ khác nhau

| Phương án | Một dòng là | Khóa output | Làm được | Không thể tự làm sau khi mất chi tiết |
|---|---|---|---|---|
| Fact dòng | Một item trong ảnh S0 | Bảy trường nguồn | Tìm dòng 0, kiểm đảo dấu, phân tích sản phẩm/khách theo item | Không tự suy được quy tắc kế toán chưa có trong nguồn |
| Fact đầu chứng từ | Một document trong ảnh S0 | Sáu trường header | Đếm chứng từ và tổng ở cấp header | Gắn một sản phẩm duy nhất nếu document có nhiều sản phẩm |
| Fact tổng hợp | Một tổ hợp namespace, kỳ, currency và product | Các cột nhóm được công bố | Báo cáo tháng theo product với dung lượng nhỏ hơn | Drill tới item nếu không giữ lớp chi tiết hoặc bridge đóng góp |

Không nên chọn fact dòng chỉ vì “chi tiết hơn luôn tốt”. Chi tiết tăng yêu cầu lưu trữ, bảo vệ dữ liệu và vận hành. Nhưng cũng không được tổng hợp trước rồi hứa đáp ứng mọi câu hỏi khách hàng hoặc chứng từ. Chọn mức nhỏ nhất đáp ứng yêu cầu đã được chấp thuận và nêu rõ khả năng bị loại bỏ.

Nếu cần cả báo cáo tháng lẫn điều tra từng chứng từ, thiết kế hai lớp có hợp đồng riêng thường dễ kiểm hơn một bảng trộn dòng chi tiết với dòng tổng. Hai lớp phải cùng snapshot, scope và rule; quan hệ giữa chúng được chứng minh bằng phép hồi tổng và đóng góp, không chỉ bằng tên object giống nhau.

### 2.3 Luồng quyết định từ yêu cầu đến cổng dimension

```mermaid
flowchart TD
    A["Chốt câu hỏi và nhu cầu drill-back"] --> B["Viết một dòng là gì cùng scope và ảnh"]
    B --> C["Chọn grain item, header hoặc nhóm có căn cứ"]
    C --> D["Giữ đủ namespace và định nghĩa khóa output"]
    D --> E{"Khóa, payload và hiện diện dòng đạt?"}
    E -- Chưa --> H["HOLD: điều tra scope, replay hoặc khóa bị cắt"]
    E -- Đạt --> F["Kiểm grain gốc, đơn vị và tính cộng của từng measure"]
    F --> G{"Có thêm snapshot hoặc currency role thành dòng?"}
    G -- Có --> I["Công bố grain và khóa mới; không cộng các cơ sở"]
    G -- Không --> J["Giữ hợp đồng fact cơ sở"]
    I --> K["So tổng nhóm và bridge với expected độc lập"]
    J --> K
    K --> L{"Đủ hợp đồng và bằng chứng cho dimension?"}
    L -- Chưa --> M["Giữ fact-only; ghi ngoại lệ và runtime chưa kiểm"]
    L -- Có --> N["Kiểm multiplicity, payload và measure sau từng quan hệ"]
    N --> O["Kết luận riêng fixture, dimension và runtime"]
    M --> O
```

Sơ đồ mô tả trình tự thiết kế và kiểm chứng trên fixture, không phát lệnh tạo model hay chạy SAP. Nhánh grain mới không cho phép đổi expected của S0 âm thầm; mỗi biến thể có hợp đồng và phép kiểm riêng.

## 3. Fixture: đọc dữ kiện trước khi xem oracle

### 3.1 Dữ liệu dòng nguồn

`row` chỉ là nhãn tiện đọc và không tham gia khóa nghiệp vụ. Các chuỗi `100`, `001` và `000001` phải được giữ nguyên; không cast sang số để làm khóa. Trong bảng, document được rút gọn D001…D005 nhưng vẫn là chuỗi. Tháng được ghi rõ thay vì suy từ năm tài chính.

| row | system | client | ledger | company | fiscalYear | document | item | period | product | customer | currency | signedMinor | qty | unit |
|---|---|---|---|---|---:|---|---|---|---|---|---|---:|---:|---|
| R01 | S4A | 100 | 0L | VN10 | 2026 | D001 | 001 | 2026-11 | P01 | C01 | VND | 1200000 | 2 | EA |
| R02 | S4A | 100 | 0L | VN10 | 2026 | D001 | 002 | 2026-11 | P02 | C01 | VND | 800000 | 4 | EA |
| R03 | S4A | 100 | 0L | VN10 | 2026 | D002 | 001 | 2026-11 | P01 | C02 | VND | -200000 | -1 | EA |
| R04 | S4A | 100 | 0L | VN10 | 2026 | D003 | 001 | 2026-11 | P03 | C03 | VND | 0 | 0 | EA |
| R05 | S4A | 100 | 0L | VN10 | 2026 | D004 | 001 | 2026-11 | P01 | C01 | USD | 12345 | 3 | EA |
| R06 | S4A | 100 | 0L | VN10 | 2026 | D004 | 002 | 2026-11 | P02 | C01 | USD | -345 | -1 | EA |
| R07 | S4A | 100 | 0L | VN10 | 2026 | D005 | 001 | 2026-11 | P02 | C04 | VND | 300000 | 1 | KG |
| R08 | S4A | 100 | 0L | VN20 | 2026 | D001 | 001 | 2026-11 | P01 | C01 | VND | 400000 | 2 | EA |
| R09 | S4B | 100 | 0L | VN10 | 2026 | D001 | 001 | 2026-11 | P01 | C01 | VND | 500000 | 5 | EA |
| R10 | S4A | 200 | 0L | VN10 | 2026 | D001 | 001 | 2026-11 | P01 | C01 | VND | 600000 | 6 | EA |
| R11 | S4A | 100 | 0L | VN10 | 2025 | D001 | 001 | 2025-11 | P01 | C01 | VND | 700000 | 7 | EA |
| R12 | S4A | 100 | 2L | VN10 | 2026 | D001 | 001 | 2026-11 | P01 | C01 | VND | 1200000 | 2 | EA |

Phạm vi ledger loại R12 chứ không gọi R12 là bản sao kỹ thuật của R01. Chúng thuộc hai ledger khác nhau. Đưa cả hai vào rồi cộng như doanh thu duy nhất là sai phạm vi chỉ tiêu; xóa R12 vì “trông giống” R01 cũng không phải quy tắc khử trùng được phép.

Dấu âm R03/R06 là giá trị đã chuẩn hóa theo hợp đồng. Không đổi dấu thêm vì nhãn credit hoặc vì muốn biểu đồ dương. `qty` thuộc hợp đồng lab, không suy rằng mọi nguồn kế toán đều có số lượng hoặc luôn cùng dấu với tiền.

### 3.2 Bài toán nhỏ cần giải trước

Trước khi đọc phần sau, viết ra:

1. Có bao nhiêu dòng trong ledger 0L và bao nhiêu khóa dòng?
2. Có bao nhiêu đầu chứng từ theo đầy đủ namespace?
3. Nếu chỉ đếm các giá trị `document`, kết quả thiếu những gì?
4. Tổng theo VND và USD là bao nhiêu? Dòng nào có thể mất mà tổng vẫn không đổi?
5. Nhóm nào đang có hai item và vì sao một header amount không được SUM trên từng item?
6. Khi bỏ từng thành phần `system`, `client`, `company`, `fiscalYear`, hoặc `item`, những nhãn nào va chạm?

### 3.3 Đường cơ sở để tự đối chiếu

Trong scope có **11 dòng và 11 khóa dòng**; có **9 đầu chứng từ**, nhưng chỉ **5 giá trị document khác nhau**. R01/R02 cùng một header; R05/R06 cùng một header. D001 ở hệ thống, client, công ty hoặc năm khác không phải cùng document nghiệp vụ.

| Kiểm soát | Kết quả đúng | Ý nghĩa |
|---|---:|---|
| Raw input | 12 | Trước lọc ledger |
| Ngoài scope | 1 | R12 thuộc 2L |
| Fact chi tiết | 11 | R01–R11 |
| Khóa dòng phân biệt | 11 | Không null, không có bản sao dư |
| Header đầy đủ namespace | 9 | Không phải COUNT riêng document |
| Dòng VND | 9 | Tổng 4300000 minor |
| Dòng USD | 2 | Tổng 12000 minor, tức 120 USD theo quy ước lab |
| Tổng số lượng EA | 27 | Không cộng chung với KG |
| Tổng số lượng KG | 1 | Chỉ R07 |
| Dòng 0 | 1 | R04 vẫn là một dòng có khóa |

Phép tính VND là `1200000 + 800000 - 200000 + 0 + 300000 + 400000 + 500000 + 600000 + 700000 = 4300000`. USD là `12345 - 345 = 12000`. Không có tổng hợp lệ mang đơn vị “4312000 tiền”; đó là cộng hai đơn vị khác nhau.

### 3.4 Cổng khóa phải kiểm trước số đo

Bỏ `item` tạo hai nhóm trùng tương ứng D001 và D004, không phải chứng minh chỉ cần một dòng mỗi document. Bỏ `system` làm R01/R09 va chạm; bỏ `client` làm R01/R10 va chạm; bỏ `company` làm R01/R08 va chạm; bỏ `fiscalYear` làm R01/R11 va chạm.

Trong scope 0L, bỏ `ledger` vẫn thấy 11 giá trị phân biệt vì ledger đang hằng. Ở raw input, R01/R12 sẽ va chạm khi thiếu ledger. Quan sát “mẫu hiện tại vẫn unique” không đủ cho phép cắt namespace. Hoặc giữ ledger trong khóa, hoặc chứng minh và quản lý ranh giới một ledger ở hợp đồng toàn vòng đời, kể cả khi đổi nguồn.

Không thay giá trị khóa null bằng chuỗi `UNKNOWN` chỉ để làm kiểm tra chạy được. Nhiều dòng lỗi có thể bị gộp thành một. Cần giữ bản lỗi và nguyên nhân, chặn công bố sản phẩm yêu cầu khóa đầy đủ, đồng thời báo rõ số dòng chưa xác định grain.

## 4. Mỗi số đo phải thuộc grain nào?

### 4.1 Số tiền item và số tiền header không cùng tính cộng

Giả sử ta có bảng header tổng hợp độc lập từ fixture như sau. Đây là tổng **các dòng doanh thu đã chọn trong bài**, không phải tổng thanh toán của hóa đơn hoặc giá trị cả chứng từ kế toán.

| Header theo nhãn nguồn | Số item trong fact | currency | headerSelectedMinor |
|---|---:|---|---:|
| S4A/100/0L/VN10/2026/D001 | 2 | VND | 2000000 |
| S4A/100/0L/VN10/2026/D002 | 1 | VND | -200000 |
| S4A/100/0L/VN10/2026/D003 | 1 | VND | 0 |
| S4A/100/0L/VN10/2026/D004 | 2 | USD | 12000 |
| S4A/100/0L/VN10/2026/D005 | 1 | VND | 300000 |
| S4A/100/0L/VN20/2026/D001 | 1 | VND | 400000 |
| S4B/100/0L/VN10/2026/D001 | 1 | VND | 500000 |
| S4A/200/0L/VN10/2026/D001 | 1 | VND | 600000 |
| S4A/100/0L/VN10/2025/D001 | 1 | VND | 700000 |

Nếu ghép header vào item, output vẫn có thể giữ đúng 11 khóa dòng. Nhưng `headerSelectedMinor` lặp hai lần ở D001 và D004. SUM cột này trên item thành **VND 6300000 và USD 24000**, trong khi SUM `signedMinor` vẫn là **VND 4300000 và USD 12000**. Unique của khóa output không làm một measure sai grain trở nên cộng được.

`MAX(headerSelectedMinor)` toàn mô hình cũng không giải quyết vấn đề: nó chỉ lấy header lớn nhất chứ không cộng đúng các header. `SUM(DISTINCT headerSelectedMinor)` có thể làm mất hai document khác nhau tình cờ cùng số tiền. Cách đúng là giữ số đo header ở grain header, hoặc thiết kế phép tính hai tầng theo khóa header đầy đủ và kiểm tra rõ khi phân tích theo chiều item. Nếu thực sự muốn phân bổ header xuống item, cần hợp đồng trọng số, xử lý số âm/0, làm tròn và phần dư; đó là một số đo mới, không phải kéo cột header rồi đặt SUM.

### 4.2 Đếm dòng, đếm chứng từ và đếm khách không thay thế nhau

- Tổng một cột `itemCount=1` trên fact sạch cho biết 11 dòng item, không cho biết 9 documents.
- Đếm document phải dùng đủ namespace header trong phạm vi cần hỏi.
- Khi chia theo product, một document có thể xuất hiện ở nhiều product. Số header phân biệt của P01 là 7, P02 là 3, P03 là 1; cộng 7+3+1 thành 11 không phải số header toàn bộ, vốn là 9.
- Tương tự, số khách hàng phân biệt theo tháng không tự cộng thành số khách hàng phân biệt cả năm. Cần tập thành viên hoặc phép distinct đúng phạm vi.

Đừng đặt tên measure chung chung là `Count`. Hãy dùng nhãn gắn ý nghĩa như `RevenueItemCount`, `RevenueDocumentCount` và ghi điều kiện tổng hợp. Trong tài liệu Datasphere, một số ngữ cảnh cấu hình `COUNT` của measure hoặc Aggregation node được mô tả là đếm giá trị phân biệt; không lấy nhãn UI đó làm bằng chứng nó tương đương `COUNT(*)` hay `SUM(itemCount)` trong SQL. Bản thiết kế phải nêu phép toán mong muốn và kiểm số ra ở query shape thực tế. [SAP: Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md).

### 4.3 Cộng được theo chiều này chưa chắc cộng được theo chiều khác

| Loại giá trị | Có thể làm trong hợp đồng này | Không được mặc nhiên làm |
|---|---|---|
| signedMinor của item | SUM các item không trùng, cùng currency, role và phạm vi | Cộng hai ledger thay thế hoặc hai snapshot của cùng doanh thu |
| qty | SUM cùng đơn vị, định nghĩa và phạm vi | Cộng 27 EA với 1 KG thành 28 đơn vị vật lý có nghĩa |
| Số dư cuối ngày | Tổng các tài khoản phù hợp tại cùng ngày, cùng tiền tệ nếu được phép | Cộng số dư của nhiều ngày để thành số dư cuối kỳ |
| Tỷ lệ biên lợi nhuận | Tính từ tổng doanh thu và tổng chi phí đúng mẫu số | Trung bình đơn giản các tỷ lệ dòng khi trọng số khác nhau |
| Số chứng từ phân biệt | Distinct theo đầy đủ namespace ở phạm vi được hỏi | Cộng distinct counts của các nhóm giao nhau |

Ví dụ độc lập về tỷ lệ: hai dòng có doanh thu 10000 và 90000, chi phí 5000 và 18000, cùng đơn vị. Tỷ lệ từng dòng là 50% và 80%. Trung bình 65% không bằng tỷ lệ tổng `(100000-23000)/100000 = 77%`. Không cộng ca ví dụ này vào fixture doanh thu R01–R12.

Ví dụ độc lập về snapshot: một mặt hàng có tồn cuối ngày 10 và 12 ở hai ngày liên tiếp. Cuối ngày sau là 12, không phải 22; biến động thuần giữa hai ảnh là 2 nếu hai ảnh cùng phạm vi và không có thay đổi định nghĩa. SAP có cơ chế exception aggregation cho những trường hợp như chọn mốc đầu/cuối, nhưng cơ chế đó cần cấu hình đúng chiều và ngữ nghĩa; nó không sửa việc đã trộn sai grain ở lớp đầu vào. [SAP: Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md).

## 5. Thêm vai trò tiền tệ có thể làm đổi grain

### 5.1 Hai cột amount và hai dòng amount là hai mô hình khác nhau

Ở fact cơ sở, mỗi item giữ một amount DOC cùng currency. Nếu thêm cột `localMinor` và `localCurrency` vào **cùng dòng**, số dòng vẫn 11; hai measure có đơn vị và vai trò riêng. Nhưng nếu chuẩn hóa sang dạng dài để mỗi vai trò tiền là một dòng, grain phải đổi thành **một item × một currencyRole**.

Ca tiền tệ của lab giả định một phép quy đổi cố định chỉ để tính: `1 USD = 25000 VND`, nên một USD minor tương ứng 250 VND minor. Đây không phải tỷ giá thật, không phải hướng dẫn chọn rate type và không mô phỏng làm tròn hay thư viện chuyển đổi SAP.

| Item | DOC | LOCAL |
|---|---|---|
| R01 | VND 1200000 | VND 1200000 |
| R05 | USD 12345 minor | VND 3086250 |
| R06 | USD -345 minor | VND -86250 |

Toàn bộ 11 item sinh **22 dòng vai trò**. DOC vẫn có VND 4300000 và USD 12000; LOCAL có VND 7300000. Không có tổng nghiệp vụ là cộng cả DOC và LOCAL. Nếu chỉ nhóm currency, VND sẽ thành **11600000** vì đã trộn hai cơ sở giá trị.

### 5.2 Vì sao currency code chưa thay được currency role

Với chín item VND, cả DOC lẫn LOCAL đều có currency VND nhưng là hai quan sát vai trò khác nhau. Khóa `source item + currency` chỉ tạo 13 tổ hợp, không đủ nhận dạng 22 dòng. Khóa `source item + currencyRole` cho 22 khóa duy nhất trong giả định mỗi role chỉ có một currency.

Nếu một role có nhiều valuation, rate version hoặc reporting basis, lại cần nêu thêm thành phần grain tương ứng. Không biến tên mô hình hoặc currency code thành nơi giấu giả định. Hai số bằng nhau không chứng minh cùng một số đo; hai số khác nhau cũng chưa đủ chứng minh là hai giao dịch độc lập.

SAP cung cấp semantic types cho amount/currency và quantity/unit để liên kết một measure với cột đơn vị. Đây là thông tin ngữ nghĩa quan trọng, nhưng không tự xác minh rate, sign, role hoặc grain của dữ liệu. [SAP: Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md).

## 6. Từ fact chi tiết sang fact tổng hợp

### 6.1 Hợp đồng nhóm và kết quả kỳ vọng

Định nghĩa fact tổng hợp của lab là một dòng cho tổ hợp:

`system, client, ledger, company, fiscalYear, period, currency, product`

ở ảnh S0 và role DOC. Không giữ `document` hoặc `item` làm key của output tổng hợp. Một document đại diện được chọn bằng MIN không thể đại diện cho tất cả dòng đóng góp.

| system/client/company/year/period | product | currency | sumMinor | sourceItemCount |
|---|---|---|---:|---:|
| S4A/100/VN10/2026/2026-11 | P01 | VND | 1000000 | 2 |
| S4A/100/VN10/2026/2026-11 | P02 | VND | 1100000 | 2 |
| S4A/100/VN10/2026/2026-11 | P03 | VND | 0 | 1 |
| S4A/100/VN10/2026/2026-11 | P01 | USD | 12345 | 1 |
| S4A/100/VN10/2026/2026-11 | P02 | USD | -345 | 1 |
| S4A/100/VN20/2026/2026-11 | P01 | VND | 400000 | 1 |
| S4B/100/VN10/2026/2026-11 | P01 | VND | 500000 | 1 |
| S4A/200/VN10/2026/2026-11 | P01 | VND | 600000 | 1 |
| S4A/100/VN10/2025/2025-11 | P01 | VND | 700000 | 1 |

Ledger 0L bị lược khỏi phần trình bày đầu bảng cho dễ đọc nhưng vẫn có trong khóa và cấu trúc oracle. Có 9 dòng nhóm, sourceItemCount cộng lại 11, các tổng VND/USD hồi về baseline. Nhóm P03=0 không bị bỏ chỉ vì số đo bằng 0.

### 6.2 Không gắn customer vào nhóm khi customer không phụ thuộc hàm

Trong nhóm P01/VND của S4A/100/VN10/2026-11 có R01/C01 và R03/C02. Nếu tổng hợp trước theo product rồi chọn `MIN(customer)`, output không trở thành doanh thu của C01; đó là một nhãn sai. Giữ customer trong GROUP BY sẽ tạo một grain khác, nhiều nhóm hơn. Muốn tiếp tục phân tích theo customer, cần giữ lớp chi tiết hoặc bổ sung customer vào hợp đồng tổng hợp ngay từ đầu.

Cần kiểm câu hỏi “trong mỗi khóa output có đúng một giá trị thuộc tính này không?”. Nếu câu trả lời là không, không kéo thuộc tính vào output như một mô tả duy nhất. Sự phụ thuộc phải đúng trong miền nghiệp vụ và thời điểm được chọn, không chỉ trong một preview nhỏ.

Tài liệu Aggregation node nêu rằng những cột không có hàm tổng hợp tham gia tổ hợp GROUP BY. Vì thế vô tình để lại document, item hoặc một mã kỹ thuật có thể làm grain chi tiết hơn dự định, còn bỏ cột phân biệt lại làm grain thô hơn. Phải đọc output sau từng node chứ không chỉ nhìn tên node `MONTHLY_SALES`. [SAP: Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md).

### 6.3 Bridge đóng góp không phải đường để nhân lại measure nhóm

Một bridge phục vụ drill-back có thể gồm `aggregate_key, source_item_key, snapshot, rule_version`. Ở lab, có 11 quan hệ đóng góp: hai nhóm có hai item, bảy nhóm còn lại mỗi nhóm một item. Kiểm bridge đủ tập khóa và source item không xuất hiện trong hai nhóm trái hợp đồng.

Khi nối nhóm 1000000 với hai item đóng góp, measure nhóm sẽ lặp hai lần. Nếu SUM nó sau drill-back sẽ thành 2000000. Để kiểm chi tiết, dùng amount của source items; để trình bày tổng nhóm, giữ đúng grain nhóm. Nếu cần phân bổ measure nhóm, đó lại là hợp đồng trọng số riêng, không tự suy từ số item.

## 7. Oracle tự chứa: kiểm bằng dữ liệu và số học độc lập

Mã dưới không tạo fact trên SAP. Nó mô hình hóa các hợp đồng vừa nêu để người học tự phát hiện thiết kế sai. `expected` và bảng nhóm được nhập thành hằng độc lập, không lấy output của hàm đang kiểm làm expected. Nhãn R01… phục vụ truy vết ví dụ, không phải phần khóa. Số tiền dùng số nguyên nằm trong giới hạn chính xác của JavaScript ở fixture này; môi trường thật phải chọn decimal/kiểu số và chính sách làm tròn theo yêu cầu, không bê cách biểu diễn này sang dữ liệu lớn một cách mù quáng.

Các ca biến thể là **độc lập**, mỗi ca bắt đầu từ cùng baseline. Không cộng dồn lỗi mất dòng, trùng master và đổi tiền trong một lần thử rồi gán kết quả cho từng lỗi riêng.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const KF = ['system','client','ledger','company','fiscalYear','document','item'];
const HF = KF.slice(0, -1);
const GF = ['system','client','ledger','company','fiscalYear','period','currency','product'];
const PF = ['period','product','customer','currency','signedMinor','qty','unit'];
const keyOf = (r, fields = KF) => JSON.stringify(fields.map(f => r[f]));
const copy = rows => rows.map(r => ({...r}));
const rawTuples = [
 ['R01','S4A','100','0L','VN10',2026,'D001','001','2026-11','P01','C01','VND',1200000,2,'EA'],
 ['R02','S4A','100','0L','VN10',2026,'D001','002','2026-11','P02','C01','VND',800000,4,'EA'],
 ['R03','S4A','100','0L','VN10',2026,'D002','001','2026-11','P01','C02','VND',-200000,-1,'EA'],
 ['R04','S4A','100','0L','VN10',2026,'D003','001','2026-11','P03','C03','VND',0,0,'EA'],
 ['R05','S4A','100','0L','VN10',2026,'D004','001','2026-11','P01','C01','USD',12345,3,'EA'],
 ['R06','S4A','100','0L','VN10',2026,'D004','002','2026-11','P02','C01','USD',-345,-1,'EA'],
 ['R07','S4A','100','0L','VN10',2026,'D005','001','2026-11','P02','C04','VND',300000,1,'KG'],
 ['R08','S4A','100','0L','VN20',2026,'D001','001','2026-11','P01','C01','VND',400000,2,'EA'],
 ['R09','S4B','100','0L','VN10',2026,'D001','001','2026-11','P01','C01','VND',500000,5,'EA'],
 ['R10','S4A','200','0L','VN10',2026,'D001','001','2026-11','P01','C01','VND',600000,6,'EA'],
 ['R11','S4A','100','0L','VN10',2025,'D001','001','2025-11','P01','C01','VND',700000,7,'EA'],
 ['R12','S4A','100','2L','VN10',2026,'D001','001','2026-11','P01','C01','VND',1200000,2,'EA']
];
const names = ['row',...KF,'period','product','customer','currency','signedMinor','qty','unit'];
const raw = rawTuples.map(t => Object.fromEntries(names.map((n,i) => [n,t[i]])));
const fact = raw.filter(r => r.ledger === '0L');
function validate(rows) {
 for (const r of rows) {
  for (const f of KF) {
   if (f === 'fiscalYear') assert(Number.isInteger(r[f]),'INVALID_YEAR');
   else assert(typeof r[f] === 'string' && r[f].length > 0 &&
               r[f].trim() === r[f], 'INVALID_KEY_' + f);
  }
  assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'INVALID_AMOUNT');
  assert(Number.isSafeInteger(r.qty),'INVALID_QTY');
  assert(['EA','KG'].includes(r.unit),'INVALID_UNIT');
 }
}
function buckets(rows, fields = KF) {
 const m = new Map();
 for (const r of rows) {
  const k = keyOf(r,fields);
  if (!m.has(k)) m.set(k,[]);
  m.get(k).push(r);
 }
 return m;
}
function profile(rows, fields = KF) {
 const b = buckets(rows,fields);
 return {rows:rows.length, keys:b.size,
         duplicateCopies:rows.length-b.size,
         duplicateGroups:[...b.values()].filter(a=>a.length>1).length};
}
function totals(rows, value='signedMinor', unit='currency') {
 const m = new Map();
 for (const r of rows) {
  assert(r[unit] !== null && r[unit] !== undefined,'MISSING_TOTAL_UNIT');
  assert(Number.isSafeInteger(r[value]),'INVALID_TOTAL_VALUE');
  m.set(r[unit],(m.get(r[unit])||0)+r[value]);
 }
 return Object.fromEntries([...m.entries()].sort(([a],[b])=>a.localeCompare(b)));
}
// Expected item payload is written independently of the candidate output.
const expected = [
 ['R01','P01','C01','VND',1200000,2,'EA'],
 ['R02','P02','C01','VND',800000,4,'EA'],
 ['R03','P01','C02','VND',-200000,-1,'EA'],
 ['R04','P03','C03','VND',0,0,'EA'],
 ['R05','P01','C01','USD',12345,3,'EA'],
 ['R06','P02','C01','USD',-345,-1,'EA'],
 ['R07','P02','C04','VND',300000,1,'KG'],
 ['R08','P01','C01','VND',400000,2,'EA'],
 ['R09','P01','C01','VND',500000,5,'EA'],
 ['R10','P01','C01','VND',600000,6,'EA'],
 ['R11','P01','C01','VND',700000,7,'EA']
];
// Explicit source identities keep expected independent of positional row lookup.
const id = [
 ['R01','S4A','100','0L','VN10',2026,'D001','001','2026-11'],
 ['R02','S4A','100','0L','VN10',2026,'D001','002','2026-11'],
 ['R03','S4A','100','0L','VN10',2026,'D002','001','2026-11'],
 ['R04','S4A','100','0L','VN10',2026,'D003','001','2026-11'],
 ['R05','S4A','100','0L','VN10',2026,'D004','001','2026-11'],
 ['R06','S4A','100','0L','VN10',2026,'D004','002','2026-11'],
 ['R07','S4A','100','0L','VN10',2026,'D005','001','2026-11'],
 ['R08','S4A','100','0L','VN20',2026,'D001','001','2026-11'],
 ['R09','S4B','100','0L','VN10',2026,'D001','001','2026-11'],
 ['R10','S4A','200','0L','VN10',2026,'D001','001','2026-11'],
 ['R11','S4A','100','0L','VN10',2025,'D001','001','2025-11']
];
const expectedRows = expected.map(e => {
 const i = id.find(x=>x[0]===e[0]);
 return {...Object.fromEntries(['row',...KF,'period'].map((n,j)=>[n,i[j]])),
         product:e[1],customer:e[2],currency:e[3],signedMinor:e[4],qty:e[5],unit:e[6]};
});
function compare(candidate) {
 validate(candidate);
 const a = buckets(expectedRows), b = buckets(candidate);
 const missing = [...a.keys()].filter(k=>!b.has(k)).length;
 const extra = [...b.keys()].filter(k=>!a.has(k)).length;
 const duplicateCopies = candidate.length-b.size;
 let wrongPayload = 0;
 for (const [k, wanted] of a) {
  if (!b.has(k)) continue;
  // Any conflicting copy is a failure, not an arbitrary last-row choice.
  const p = PF.map(f=>wanted[0][f]);
  if (b.get(k).some(r=>!same(PF.map(f=>r[f]),p))) wrongPayload++;
 }
 return {missing,extra,duplicateCopies,wrongPayload};
}
const PASS = {missing:0,extra:0,duplicateCopies:0,wrongPayload:0};
validate(raw);
assert(raw.length===12 && fact.length===11,'SCOPE_ROWS');
assert(same(profile(fact),{rows:11,keys:11,duplicateCopies:0,duplicateGroups:0}),'FACT_GRAIN');
assert(same(compare(fact),PASS),'BASELINE_PAYLOAD');
assert(same(totals(fact),{USD:12000,VND:4300000}),'BASELINE_AMOUNTS');
assert(same(totals(fact,'qty','unit'),{EA:27,KG:1}),'QTY_UNITS');
assert(buckets(fact,HF).size===9,'HEADER_COUNT');
assert(new Set(fact.map(r=>r.document)).size===5,'DOCUMENT_ONLY_UNSAFE');
assert(profile(fact,HF).duplicateGroups===2,'HEADER_NOT_ITEM_KEY');
for (const f of ['system','client','company','fiscalYear']) {
 const p = profile(fact,KF.filter(x=>x!==f));
 assert(p.keys===10 && p.duplicateCopies===1,'NAMESPACE_DROP_'+f);
}
assert(profile(fact,KF.filter(x=>x!=='ledger')).keys===11,'CONSTANT_LEDGER_SAMPLE');
assert(profile(raw,KF.filter(x=>x!=='ledger')).duplicateCopies===1,'LEDGER_DOMAIN');

// Header measures: explicit independent reference, not sums copied from candidates.
const headerTuples = [
 ['S4A','100','0L','VN10',2026,'D001','VND',2000000],
 ['S4A','100','0L','VN10',2026,'D002','VND',-200000],
 ['S4A','100','0L','VN10',2026,'D003','VND',0],
 ['S4A','100','0L','VN10',2026,'D004','USD',12000],
 ['S4A','100','0L','VN10',2026,'D005','VND',300000],
 ['S4A','100','0L','VN20',2026,'D001','VND',400000],
 ['S4B','100','0L','VN10',2026,'D001','VND',500000],
 ['S4A','200','0L','VN10',2026,'D001','VND',600000],
 ['S4A','100','0L','VN10',2025,'D001','VND',700000]
];
const headers = headerTuples.map(t=>Object.fromEntries([...HF,'currency','signedMinor'].map((n,i)=>[n,t[i]])));
assert(profile(headers,HF).keys===9,'HEADER_REFERENCE_UNIQUE');
assert(same(totals(headers),{USD:12000,VND:4300000}),'HEADER_REFERENCE_TOTAL');
const repeated = fact.map(r=>{
 const hs = headers.filter(h=>keyOf(h,HF)===keyOf(r,HF));
 assert(hs.length===1 && hs[0].currency===r.currency,'HEADER_MATCH');
 return {...r,headerMinor:hs[0].signedMinor};
});
assert(profile(repeated).keys===11,'KEY_UNIQUENESS_NOT_MEASURE_ADDITIVITY');
assert(same(totals(repeated,'headerMinor'),{USD:24000,VND:6300000}),'REPEATED_HEADER_WRONG');
const docByProduct = ['P01','P02','P03'].map(p=>buckets(fact.filter(r=>r.product===p),HF).size);
assert(same(docByProduct,[7,3,1]),'DISTINCT_DOCUMENTS_BY_PRODUCT');
assert(docByProduct.reduce((a,b)=>a+b,0)===11,'DISTINCT_COUNTS_NOT_ADDITIVE');

function aggregate(rows) {
 const m = new Map();
 for (const r of rows) {
  const key = keyOf(r,GF);
  if (!m.has(key)) m.set(key,{key,sumMinor:0,sourceItemCount:0});
  m.get(key).sumMinor+=r.signedMinor;
  m.get(key).sourceItemCount++;
 }
 return [...m.values()].sort((a,b)=>a.key.localeCompare(b.key));
}
const expectedGroupTuples = [
 ['S4A','100','0L','VN10',2026,'2026-11','VND','P01',1000000,2],
 ['S4A','100','0L','VN10',2026,'2026-11','VND','P02',1100000,2],
 ['S4A','100','0L','VN10',2026,'2026-11','VND','P03',0,1],
 ['S4A','100','0L','VN10',2026,'2026-11','USD','P01',12345,1],
 ['S4A','100','0L','VN10',2026,'2026-11','USD','P02',-345,1],
 ['S4A','100','0L','VN20',2026,'2026-11','VND','P01',400000,1],
 ['S4B','100','0L','VN10',2026,'2026-11','VND','P01',500000,1],
 ['S4A','200','0L','VN10',2026,'2026-11','VND','P01',600000,1],
 ['S4A','100','0L','VN10',2025,'2025-11','VND','P01',700000,1]
];
const expectedGroups = expectedGroupTuples.map(t=>({key:JSON.stringify(t.slice(0,8)),
 sumMinor:t[8],sourceItemCount:t[9]})).sort((a,b)=>a.key.localeCompare(b.key));
const groups = aggregate(fact);
assert(same(groups,expectedGroups),'AGGREGATE_INDEPENDENT_REFERENCE');
assert(groups.length===9 && groups.reduce((n,g)=>n+g.sourceItemCount,0)===11,'GROUP_COUNTS');
const customerAmbiguity = [...buckets(fact,GF).values()]
 .filter(rows=>new Set(rows.map(r=>r.customer)).size>1).length;
assert(customerAmbiguity===2,'CUSTOMER_NOT_DEPENDENT_ON_AGGREGATE_KEY');
const bridge = fact.map(r=>({group:keyOf(r,GF),source:keyOf(r),snapshot:'SYN_GRAIN_S0'}));
assert(bridge.length===11 && new Set(bridge.map(x=>x.source)).size===11,'BRIDGE_COVERAGE');
for (const g of groups) {
 const contributors = fact.filter(r=>keyOf(r,GF)===g.key);
 assert(contributors.length===g.sourceItemCount,'BRIDGE_GROUP_COUNT');
 assert(contributors.reduce((n,r)=>n+r.signedMinor,0)===g.sumMinor,'BRIDGE_GROUP_RECONCILE');
}

// Long currency-role variant; never add these two roles together.
const long = fact.flatMap(r=>[
 {...r,role:'DOC'},
 {...r,role:'LOCAL',currency:'VND',signedMinor:r.currency==='USD'?r.signedMinor*250:r.signedMinor}
]);
assert(long.length===22 && buckets(long,[...KF,'role']).size===22,'LONG_ROLE_GRAIN');
assert(buckets(long,[...KF,'currency']).size===13,'CURRENCY_NOT_ROLE_KEY');
assert(same(totals(long.filter(r=>r.role==='DOC')),{USD:12000,VND:4300000}),'DOC_ROLE');
assert(same(totals(long.filter(r=>r.role==='LOCAL')),{VND:7300000}),'LOCAL_ROLE');
assert(totals(long).VND===11600000,'MIXED_ROLES_INVALID_MEASURE');

// Independent negative candidates, each starting from the original baseline.
const duplicate = [...copy(fact),{...fact[0],row:'DELIVERY_R01_AGAIN'}];
assert(same(compare(duplicate),{missing:0,extra:0,duplicateCopies:1,wrongPayload:0}),'N1_REPLAY_COPY');
const lostZero = fact.filter(r=>r.row!=='R04');
assert(same(totals(lostZero),totals(fact)),'N2_ZERO_TOTAL_UNCHANGED');
assert(same(compare(lostZero),{missing:1,extra:0,duplicateCopies:0,wrongPayload:0}),'N2_ZERO_KEY_MISSING');
const compensate = copy(fact).map(r=>r.row==='R01'?{...r,signedMinor:r.signedMinor+100000}:
 r.row==='R02'?{...r,signedMinor:r.signedMinor-100000}:r);
assert(same(totals(compensate),totals(fact)),'N3_COMPENSATING_TOTAL');
assert(same(compare(compensate),{missing:0,extra:0,duplicateCopies:0,wrongPayload:2}),'N3_PAYLOAD_WRONG');
const masters = [{product:'P01',label:'A'},{product:'P01',label:'B'},
                 {product:'P02',label:'C'},{product:'P03',label:'D'}];
const fanout = fact.flatMap(r=>masters.filter(m=>m.product===r.product).map(m=>({...r,label:m.label})));
assert(fanout.length===18 && profile(fanout).duplicateCopies===7,'N4_DIMENSION_FANOUT');
assert(same(totals(fanout),{USD:24345,VND:7500000}),'N4_FANOUT_TOTALS');
const legitimate = [...copy(fact),{...fact.find(r=>r.row==='R07'),row:'R_NEW',document:'D006'}];
assert(profile(legitimate).keys===12 && totals(legitimate).VND===4600000,'N5_NEW_LEGITIMATE_ITEM');
assert(new Set(legitimate.map(r=>JSON.stringify([r.currency,r.signedMinor]))).size===11,
       'N5_PRESENTATION_DISTINCT_LOSES_ITEM');
function mustThrow(fn,label) {
 let thrown=false; try { fn(); } catch (_) { thrown=true; }
 assert(thrown,label);
}
mustThrow(()=>validate([{...fact[0],item:null}]),'N6_NULL_KEY');
mustThrow(()=>validate([{...fact[0],signedMinor:null}]),'N7_NULL_NOT_ZERO');
mustThrow(()=>validate([{...fact[0],currency:null}]),'N8_UNKNOWN_CURRENCY');
const marginRows=[{revenue:10000,cost:5000},{revenue:90000,cost:18000}];
const ratio=(marginRows.reduce((n,r)=>n+r.revenue-r.cost,0))/
            marginRows.reduce((n,r)=>n+r.revenue,0);
assert(ratio===0.77,'RATIO_OF_SUMS');
assert((0.5+0.8)/2===0.65 && ratio!==0.65,'AVERAGE_RATIO_WRONG');
const stock=[{day:'2026-11-01',closing:10},{day:'2026-11-02',closing:12}];
assert(stock.reduce((n,r)=>n+r.closing,0)===22 && stock[1].closing===12,'SNAPSHOT_NOT_MOVEMENT');
console.log('BASELINE rows=11 keys=11 headers=9 VND=4300000 USD=12000');
console.log('AGGREGATE rows=9 contributions=11 ambiguousCustomerGroups=2');
console.log('LONG roles=22 keys=22 LOCAL_VND=7300000');
console.log('ALL_SYNTHETIC_GRAIN_ASSERTIONS_PASSED');
```

### 7.1 Cách đọc kết quả mà không vượt quá bằng chứng

Dòng cuối `ALL_SYNTHETIC_GRAIN_ASSERTIONS_PASSED` nghĩa là các phép tính và assertions của mô hình trong bộ nhớ đạt với đúng hằng số trên. Nó không có nghĩa một entity trên Datasphere đã có 11 dòng, một association thực thi không fan-out, hay một analytic query đang dùng đúng aggregation. Những điều đó còn cần readback được cấp quyền trên đúng phiên bản triển khai và ảnh nguồn.

Oracle cố ý kiểm cả shape và payload. Một tổng VND/USD khớp không thay cổng missing/extra/duplicate/wrongPayload. Ngược lại, một bộ khóa unique nhưng cột header lặp vẫn có measure sai grain. Bốn cổng này cần xuất hiện như các câu hỏi riêng trong biên bản, không gộp thành nhãn “data OK”.

Hàm `validate` chỉ kiểm những miền lab đã nêu; nó không phải thư viện kiểm dữ liệu SAP đầy đủ. Chẳng hạn nó không chứng minh kỳ khớp với biến thể năm tài chính thật, không kiểm trạng thái hạch toán và không làm chuyển đổi tiền tệ. Muốn dùng dữ liệu khác phải định nghĩa lại hợp đồng và expected, không chỉ sửa nhãn PASS.

### 7.2 Bảng các ca độc lập và ý nghĩa

| Ca | Dữ kiện thay đổi | Kết quả cần thấy | Quyết định đúng phạm vi |
|---|---|---|---|
| Baseline | Lấy R01–R11 | 11 dòng, 11 khóa, 9 headers; VND4300000/USD12000 | PASS fixture grain/payload |
| N1 | Nhận lại R01 thành bản sao vật lý | 12 dòng, 11 khóa, dư 1 bản sao | HOLD trước công bố; nhãn delivery không tạo giao dịch mới |
| N2 | Bỏ R04 | 10 dòng; thiếu 1 khóa; tổng tiền không đổi | HOLD dữ liệu dù các tổng khớp |
| N3 | R01 tăng 100000, R02 giảm 100000 | 11 dòng/khóa; sai payload 2; tổng không đổi | HOLD; so payload từng khóa |
| N4 | P01 có hai bản master trong phép ghép minh họa | 18 dòng, dư 7 bản sao; VND7500000/USD24345 | HOLD enrichment; không sửa bằng DISTINCT |
| N5 | Thêm D006 hợp lệ giống số tiền R07 | 12 khóa; VND4600000/USD12000 | Giao dịch mới hợp lệ trong biến thể; phải lập expected mở rộng |
| N6–N8 | Khóa, amount hoặc currency null | Validator từ chối | Không biến null thành 0 hoặc khóa giả để chạy tiếp |

N5 không được so với expected cũ rồi gọi là “lỗi hệ thống vì có thừa khóa”. Trong oracle, nó dùng phép kiểm riêng cho một yêu cầu thay đổi hợp lệ, không dùng `compare` baseline. Trong vận hành, cần manifest/expected phiên bản mới được phê duyệt; không âm thầm thêm D006 vào cùng ảnh bất biến S0.

## 8. Chuyển grain thành phép kiểm Datasphere có thể nghiệm thu

### 8.1 Phân biệt thiết kế entity với chứng minh dữ liệu

SAP Datasphere dùng semantic usage Fact cho entity chứa số đo phân tích, và Fact cần ít nhất một measure. Việc chọn Fact diễn tả vai trò phân tích của entity, không tự quyết định rằng một dòng là header hay item. Bài chọn item grain vì cần lần về dòng nguồn và phân tích product ở cấp dòng, không phải vì editor bắt buộc như vậy. [SAP: Create a Fact to Contain Measurable Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-fact-to-contain-measurable-data-30089bd.md).

Trước khi người có quyền dựng model thật, chuẩn bị bốn hồ sơ ngắn:

1. **Hợp đồng grain:** câu một dòng, scope, snapshot/version, khóa và chính sách null/duplicate.
2. **Từ điển measure:** nguồn của giá trị, dấu, đơn vị, grain gốc và aggregation cho phép.
3. **Bảng chứng minh:** expected/readback, missing/extra/duplicate/payload và số học theo nhóm.
4. **Cổng mở rộng dimension:** đủ khóa target, quan hệ theo thời điểm, số match mong đợi và cách giữ ngoại lệ.

Không cần thêm hàng chục dimension để biết fact đang sai. Nếu raw item đã có hai dòng cho cùng bảy trường khóa ở cùng ảnh mà chưa giải thích được, hãy giải quyết grain hoặc replay trước. Thêm association vào một fact chưa rõ grain thường làm lỗi khó nhìn hơn vì tên chiều tạo cảm giác mô hình đã hoàn chỉnh.

### 8.2 SQL blueprint chỉ đọc để kiểm khóa

SQL dưới mô tả hai phép đọc trên một view giả lập đã được chuẩn bị ở đúng scope. Các tên `V_LAB_REVENUE_S0` và cột không phải object đang tồn tại. Không chạy lên tenant như một bước của bài này. Khi áp dụng thực tế, người có quyền phải xác minh tên/case, kiểu dữ liệu, phiên bản view, chính sách hàng và định nghĩa snapshot trước.

```sql
-- Blueprint A: khóa thiếu ở cấp dòng trong ảnh đã chốt.
SELECT
  "SOURCE_SYSTEM", "CLIENT", "LEDGER", "COMPANY_CODE",
  "FISCAL_YEAR", "DOCUMENT_ID", "ITEM_ID"
FROM "V_LAB_REVENUE_S0"
WHERE "SOURCE_SYSTEM" IS NULL OR "CLIENT" IS NULL
   OR "LEDGER" IS NULL OR "COMPANY_CODE" IS NULL
   OR "FISCAL_YEAR" IS NULL OR "DOCUMENT_ID" IS NULL
   OR "ITEM_ID" IS NULL;

-- Blueprint B: nhóm khóa không đúng một dòng.
-- Kiểm chuỗi rỗng/whitespace riêng theo hợp đồng kiểu dữ liệu.
SELECT
  "SOURCE_SYSTEM", "CLIENT", "LEDGER", "COMPANY_CODE",
  "FISCAL_YEAR", "DOCUMENT_ID", "ITEM_ID", COUNT(*) AS "N"
FROM "V_LAB_REVENUE_S0"
GROUP BY
  "SOURCE_SYSTEM", "CLIENT", "LEDGER", "COMPANY_CODE",
  "FISCAL_YEAR", "DOCUMENT_ID", "ITEM_ID"
HAVING COUNT(*) <> 1;
```

Kết quả rỗng của B chỉ chứng minh không thấy nhóm lặp trong tập được đọc; nếu người kiểm thiếu quyền với một phần dữ liệu, kết luận không được mở rộng sang toàn miền nguồn. A/B cũng không chứng minh đủ dữ liệu: một dòng bị mất hoàn toàn không xuất hiện để GROUP BY bắt được. Cần so hai phía với expected cùng ảnh và cùng quyền.

Nếu dùng một view lịch sử nhiều snapshot, phải lọc đúng snapshot hoặc đưa snapshot vào grain kiểm. Nếu không, B có thể gọi hai phiên bản hợp lệ là duplicate. Trái lại, nhét attempt vào GROUP BY của một current fact có thể làm bản sao replay biến mất khỏi kiểm trùng.

### 8.3 SQL blueprint cho nhóm đầu ra

```sql
-- Grain output: namespace + năm/kỳ + currency + product.
-- DOC và ledger 0L đã là điều kiện trong hợp đồng view đầu vào.
SELECT
  "SOURCE_SYSTEM", "CLIENT", "LEDGER", "COMPANY_CODE",
  "FISCAL_YEAR", "PERIOD_ID", "CURRENCY_CODE", "PRODUCT_ID",
  SUM("SIGNED_MINOR") AS "SUM_MINOR",
  COUNT(*) AS "SOURCE_ITEM_COUNT"
FROM "V_LAB_REVENUE_S0"
GROUP BY
  "SOURCE_SYSTEM", "CLIENT", "LEDGER", "COMPANY_CODE",
  "FISCAL_YEAR", "PERIOD_ID", "CURRENCY_CODE", "PRODUCT_ID";
```

Kiểm output dự kiến 9 nhóm với bảng ở mục 6.1, không chỉ đối chiếu grand total. Không thêm `CUSTOMER_ID` mà vẫn giữ nguyên lời mô tả grain; thêm nó sẽ tạo grain mới. Không thêm `MIN(DOCUMENT_ID)` như bằng chứng drill-back đầy đủ. Nếu consumer cần khách hàng hoặc chứng từ, hãy đưa nhu cầu đó vào hợp đồng lớp chi tiết hoặc lớp tổng hợp thích hợp.

Không đặt `HAVING SUM(SIGNED_MINOR) <> 0` để làm bảng “gọn” nếu hợp đồng cần hiện diện nhóm P03 bằng 0. Điều kiện này làm mất một nhóm hợp lệ. Nếu nghiệp vụ thực sự yêu cầu ẩn nhóm 0 ở phần trình bày, giữ kiểm chứng ở lớp dữ liệu trước khi ẩn và công bố rõ bộ lọc consumer.

### 8.4 Chuẩn bị dimension mà chưa thay đổi grain

Cho mỗi dimension dự kiến, trả lời các câu sau:

- Một member được nhận dạng bằng mã nào và namespace nào? Product P01 có chung nghĩa giữa S4A và S4B không, hay cần mapping đã duyệt?
- Có phiên bản theo ngày hiệu lực, ngôn ngữ, role hoặc tổ chức không?
- Với mỗi item, kỳ vọng tối đa một member hay có nhiều member hợp lệ?
- Khi chưa match, item phải được giữ với cờ ngoại lệ hay bị loại theo một quy tắc nghiệp vụ đã chấp thuận?
- Khi có hai member cùng thỏa điều kiện, có lỗi chất lượng hay grain thật sự là item × member?
- Measure nào có thể bị lặp nếu thêm chiều? Có cần phân bổ thay vì nhân bản không?

Đây là cổng thiết kế. Không đánh dấu MANY để hợp thức hóa một dimension lỗi, cũng không khai báo ONE/EXACT ONE chỉ để optimizer có thêm thông tin chưa được chứng minh. Nếu business cần quan hệ nhiều-nhiều, mô tả grain mới hoặc bridge và quy tắc cộng được trước khi mở nó cho báo cáo.

SAP tách việc khai báo semantic usage, measures/attributes, keys và associations. Sự tách biệt đó giúp tổ chức mô hình, nhưng người thiết kế vẫn phải chứng minh mối liên hệ nghiệp vụ giữa các phần. Một sơ đồ có fact ở giữa và dimension xung quanh chưa phải biên bản nghiệm thu grain. [SAP: Modeling Facts, Dimensions, Text Entities, and Hierarchies](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/modeling-facts-dimensions-text-entities-and-hierarchies-f8a1a25.md).

## 9. Sản phẩm mẫu: hồ sơ chốt grain trước vòng thêm dimension

### 9.1 Tình huống đầu-cuối

Nhóm phân tích nhận 12 dòng raw của lab và một yêu cầu: báo cáo theo product, công ty và kỳ, nhưng khi có chênh lệch phải lần về item. Một đề xuất ban đầu chọn khóa `document`, đưa header amount vào fact rồi đặt SUM, sau đó thêm product dimension để hoàn thiện sơ đồ sao.

Người rà soát không bắt đầu bằng kéo dimension. Trước tiên, họ đối chiếu yêu cầu drill-back với ba phương án grain. Header grain không giữ được product ở cấp item; aggregate grain không tự cho biết toàn bộ item đóng góp. Họ chọn `F_REVENUE_ITEM_DOC` làm fact cơ sở, giữ lớp tổng hợp riêng nếu consumer cần, và ghi rõ ledger 0L/role DOC/ảnh S0.

Họ giữ R12 ở bằng chứng raw nhưng loại nó khỏi fact theo cổng scope, thay vì coi đó là duplicate. Họ kiểm bộ bảy trường, 11 khóa và payload. Sau đó họ kiểm số đo item, phát hiện header amount bị lặp nếu SUM trên item, và ghi quyết định không đưa cột đó ra như một measure cộng được tùy ý. Cuối cùng, họ dựng bảng chín nhóm và bridge 11 đóng góp trong bộ nhớ để chứng minh lựa chọn không làm mất khả năng truy vết.

### 9.2 Vì sao chọn thiết kế này?

| Quyết định | Căn cứ | Kiểm chứng trong hồ sơ |
|---|---|---|
| Chọn item grain làm fact cơ sở | Cần kiểm dòng 0 và lần về item; một header có nhiều product | R04 tồn tại; R01/R02 và R05/R06 không bị gộp |
| Giữ bảy trường nguồn, scope ledger và role rõ | Số document tái dùng ở nhiều namespace | Các ca bỏ system/client/company/year có va chạm; raw R01/R12 khác ledger |
| Giữ header measure ở lớp thích hợp | Khóa item unique không làm header amount cộng được | SUM header lặp ra 6300000 VND và 24000 USD |
| Tách lớp tổng hợp với khóa nhóm riêng | Giảm chi tiết phục vụ tháng không được giả làm item | Chín khóa nhóm, mười một đóng góp, tổng hồi về baseline |
| Hoãn dimension chưa đủ bằng chứng | Dimension có thể nhân item hoặc gắn sai member | Ca P01 master trùng sinh 18 dòng và sai tiền |

Khi yêu cầu đổi sang “phân tích theo customer”, lớp chi tiết vẫn đủ dữ kiện của fixture. Nhưng lớp tổng hợp ở mục 6 không thể tự gắn customer duy nhất: có hai nhóm chứa nhiều customer. Cần phiên bản aggregate có customer trong grain hoặc consumer đọc fact chi tiết qua quan hệ đã kiểm; không tự điền một customer đại diện.

### 9.3 Phiếu kết luận có giới hạn

```text
Artifact: SYN-GRAIN-01 / DESIGN_AND_IN_MEMORY_ONLY
Input snapshot: SYN_GRAIN_S0
Source fixture: 12 raw rows
Selected fact: ledger=0L; currencyRole=DOC; rows R01-R11
Fact grain: one current selected revenue document item
Source key: system+client+ledger+company+fiscalYear+document+item
Expected/readback in memory: 11/11 rows and 11/11 unique item keys
Missing/extra/duplicateCopies/wrongPayload: 0/0/0/0
Control totals in minor units: VND=4300000; USD=12000
Quantities kept separate: EA=27; KG=1
Header business identities: 9; document text values alone: 5
Aggregate output: 9 groups; source contributions: 11
Header amount SUM at item grain: NOT APPROVED
Long currency-role variant: separate contract, 22 rows/keys
Dimension enrichment: NOT CERTIFIED by this fact-only test
Decision: PASS for stated fixture grain and arithmetic
SAP runtime: NOT EXECUTED
Operational publication: HOLD until authorized runtime evidence exists
```

PASS của fixture không phải giấy phép tạo, triển khai hoặc expose object. Nếu không đọc được một phần nguồn do quyền, kết luận độ đầy đủ phải giới hạn ở phần được phép hoặc giữ UNKNOWN cho yêu cầu toàn bộ. Không xin quyền rộng hơn chỉ để làm số khớp; chuyển danh sách bằng chứng cần thiết cho chủ dữ liệu theo quy trình.

Nếu phát hiện duplicate, không bấm DISTINCT để “trả lại” 11 dòng. Phải xác định đó là giao lại cùng item, hai revision cùng snapshot, sai metadata, hai business events bị cắt khóa hay quan hệ dimension làm nở. Mỗi nguyên nhân đòi hỏi hợp đồng khác; kết quả tổng hợp không đủ để tự chọn một bản thắng.

### 9.4 Điều kiện đủ để bước sang vòng dimension

Có thể tiếp tục thiết kế trên giấy khi đã có câu grain rõ, expected độc lập, khóa/payload đạt và từ điển measure không mâu thuẫn. Còn để kiểm runtime thật, cần nối được phiên bản thiết kế với phiên bản triển khai, cutoff nguồn và readback consumer thực sự dùng. Không lấy một ảnh preview draft của modeler làm bằng chứng cho report chạy qua một model khác hoặc quyền khác.

Ở vòng dimension, luôn giữ baseline fact-only. Sau mỗi quan hệ, so lại tập khóa, multiplicity và các measure item theo cùng scope. Nếu dimension chỉ làm giàu một-một, bộ 11 khóa phải được bảo toàn; nếu thiết kế có grain mở rộng hợp lệ, phải công bố grain mới và các measure không được cộng lặp. Một số tên hoặc nhãn đổi không đương nhiên là lỗi tiền, nhưng mapping sai member vẫn là lỗi payload cần báo riêng.

### 9.5 Tiêu chí chấp nhận để người khác kiểm lại hồ sơ

Bộ sản phẩm hoàn chỉnh nối hợp đồng mục 2 với fixture/expected mục 3–6, oracle mục 7, hai SQL blueprint mục 8 và phiếu kết luận mục 9.3. Chuỗi đầu-cuối là nhận raw → chốt scope/grain → đối chiếu detail → kiểm grain từng measure → dựng aggregate/bridge → ghi PASS fixture và giữ cổng dimension/runtime theo đúng bằng chứng.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận bắt buộc |
|---|---|---|
| Raw 12 dòng, ảnh S0 và ledger 0L/role DOC | Lọc scope rồi kiểm đủ bảy trường khóa, expected và payload | Giữ R01–R11; 11 khóa, 9 header; thiếu/thừa/lặp/sai bằng 0; VND4300000/USD12000 minor |
| Fact 11 khóa đúng nhưng header amount đã ghép xuống item | So grain gốc của measure và tổng với chín header độc lập | Không chấp thuận SUM header tại item: VND6300000/USD24000 là tổng lặp, không thay baseline |
| Ca N2 hoặc N3 độc lập với baseline | Kiểm hiện diện khóa và payload trước tổng | Giữ HOLD vì mất R04 hoặc sai hai payload dù tổng tiền vẫn khớp |
| Cần lớp tháng theo product, không theo customer | So chín khóa nhóm và 11 đóng góp với expected mục 6 | Hồi tổng đúng baseline; không đưa một customer đại diện vào nhóm hoặc SUM measure nhóm qua bridge |
| Chọn biến thể dạng dài DOC/LOCAL | Kiểm item × role và tổng riêng mỗi role | 22 dòng/22 khóa; LOCAL VND7300000; item+currency chỉ có 13 tổ hợp nên không đủ làm khóa |
| Oracle đạt nhưng chưa có deployed version, readback consumer hoặc master unique | Tách cổng fact fixture khỏi dimension và vận hành | PASS riêng fixture; dimension chưa chứng nhận, SAP runtime NOT EXECUTED và công bố thật HOLD |

**Ngoại lệ cần bàn giao:** Nếu consumer chỉ có quyền thấy một lát dữ liệu, phiếu phải ghi rõ lát đã kiểm và phần độ đầy đủ chưa chứng minh; không mở rộng kết luận thành toàn nguồn. Nếu phát sinh D006 hoặc thêm currency role/snapshot, tạo expected/hợp đồng biến thể riêng; không làm cho một ca thay đổi hợp lệ trông như đã thuộc ảnh bất biến S0.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Dấu hiệu trong tình huống | Vì sao chưa đạt | Cách xử lý ở mức thiết kế |
|---|---|---|---|
| Chỉ ghi “grain là transaction” | Không phân biệt header/item/replay | Không xây được expected hoặc khóa đúng | Viết câu một dòng kèm scope và ảnh |
| Dùng document làm key | Năm document text nhưng chín header thực | Mất namespace, chưa nói đến item | Giữ đầy đủ định danh theo nguồn |
| Cắt ledger vì mẫu đang hằng | Mẫu 0L vẫn unique khi bỏ ledger | Không bảo vệ khi scope mở | Giữ trường hoặc quản lý ràng buộc miền tường minh |
| Gắn run_id vào key current | Replay có UUID mới nên không thấy trùng | Lần xử lý bị đếm thành giao dịch | Tách nghiệp vụ, ảnh và attempt |
| SUM header amount ở item grain | VND6300000 thay vì 4300000 | Measure lặp dù item key unique | Giữ header layer hoặc phép tính đúng cấp được kiểm |
| Bỏ dòng 0 để giảm dung lượng | Thiếu R04 nhưng tổng vẫn khớp | Không bảo toàn item theo hợp đồng | So tập khóa hai chiều trước khi ẩn ở trình bày |
| Gộp hai ledger hoặc vai trò tiền | R12 bị cộng thêm; DOC trộn LOCAL | Cùng sự kiện có các cơ sở quan sát khác nhau | Lọc hoặc phân chia chỉ tiêu theo hợp đồng |
| Dùng DISTINCT trên cột trình bày | D006 hợp lệ cùng tiền R07 bị mất | Bằng giá trị không phải cùng danh tính | Giữ key đến lớp kiểm chứng |
| Đưa MIN(customer) vào aggregate | Hai nhóm chứa nhiều customer | Gán nhãn sai cho số đo tổng | Đổi grain hoặc giữ lớp chi tiết |
| Dùng SUM quantity không có unit | EA và KG thành một con số | Không có đơn vị hợp lệ | Nhóm/đổi đơn vị theo hợp đồng riêng |
| Cộng distinct document counts theo product | 7+3+1 thành 11 thay vì 9 | Nhóm giao nhau ở cấp document | Tính distinct ở đúng phạm vi cuối |
| Tin grain vì đã chọn Fact/Key | Không có readback | Metadata không thay kiểm dữ liệu | Đối chiếu key/payload và measure theo ảnh |

Bảng này là các ca của bài, không phải danh sách lỗi mặc định của Datasphere. Công cụ có thể thực thi đúng mô hình được khai báo nhưng mô hình vẫn trả lời sai câu hỏi nghiệp vụ nếu người thiết kế chọn grain hoặc aggregation không phù hợp.

## Bài thực hành

Làm trên giấy hoặc chạy oracle trong bộ nhớ. Không dùng credentials, dữ liệu thật hoặc tenant SAP. Mỗi bài là một ca riêng; những thay đổi giả định không sửa lại lịch sử của ảnh S0.

### Bài 1. Chốt câu grain và kiểm khóa

**Đầu vào:** Bảng 12 dòng ở mục 3.1; yêu cầu chọn ledger 0L, role DOC và phải tìm được item nguồn khi có lệch. Một người đề xuất key `document,item` vì “nó phân biệt mọi dòng trên màn hình của tôi”.

**Đầu ra:** Một câu grain hoàn chỉnh; bộ key đủ; số dòng raw, selected và outside scope; ba cặp nhãn chứng minh key rút gọn không đủ. Giải thích vì sao R01/R12 không là một giao dịch bị nhận lại, và vì sao không được tự bỏ ledger khỏi hợp đồng dù đã lọc 0L.

### Bài 2. Tổng khớp chưa chứng minh đủ và đúng

**Đầu vào:** Ca A bỏ R04 khỏi fact đúng. Ca B tăng R01 100000 và giảm R02 100000, không đổi trường nào khác. Hai ca không cộng dồn.

**Đầu ra:** Cho từng ca, báo số dòng, khóa, missing/extra/duplicateCopies/wrongPayload, tổng tiền theo currency và kết luận. Nêu phép kiểm nào bắt được lỗi nếu người kiểm chỉ đang nhìn grand total.

### Bài 3. Chọn header hay item cho số đo

**Đầu vào:** Fact 11 dòng và chín header ở mục 4.1. Header amount được ghép vào từng item. Một report chọn SUM(headerSelectedMinor) và COUNT riêng document; một report khác cộng distinct document counts theo product.

**Đầu ra:** Hai tổng tiền sai của report thứ nhất; số header đúng và số document text khác nhau; ba số document theo product và lý do không được cộng chúng thành tổng. Đề xuất cách phục vụ nhu cầu item và header mà không nhân measure hoặc tạo MIN/MAX tùy tiện.

### Bài 4. Đổi grain khi thêm vai trò tiền

**Đầu vào:** Dạng dài có DOC và LOCAL cho mỗi item; quy đổi lab cố định 1 USD=25000 VND. Chỉ dùng đúng fixture này, không lấy tỷ giá thị trường.

**Đầu ra:** Số dòng và số khóa với item+role; số tổ hợp item+currency; các tổng DOC/LOCAL; số VND sai khi bỏ role khỏi phép nhóm. Giải thích trường hợp hai role cùng currency, và vì sao không được SUM quantity qua cả hai role chỉ vì cột qty vẫn tồn tại.

### Bài 5. Aggregate còn trả lời được câu hỏi nào?

**Đầu vào:** Chỉ xét S4A/client100/0L/VN10/năm2026/kỳ2026-11 của fact. Nhóm theo product/currency trong phạm vi này rồi có yêu cầu thêm customer để phân tích doanh thu.

**Đầu ra:** Năm nhóm với số tiền và số item đóng góp; hai nhóm nào không có một customer duy nhất; tổng VND/USD trong lát này. Chọn giữa đổi grain aggregate hoặc đọc lớp chi tiết, đồng thời chỉ ra cách giữ drill-back mà không lặp measure nhóm.

### Bài 6. Viết kết luận khi chỉ có bằng chứng cục bộ

**Đầu vào:** Oracle của bài PASS; chưa có snapshot nguồn thật, chưa biết phiên bản deployed và chưa kiểm quyền consumer. Một master product dự kiến còn có hai hàng P01 mà chưa rõ khác biệt hiệu lực hoặc ngôn ngữ.

**Đầu ra:** Một biên bản tối đa tám dòng tách PASS fixture, trạng thái của dimension và trạng thái runtime. Nêu tối thiểu ba nhóm bằng chứng cần bổ sung và một điều kiện để giữ HOLD. Không viết như thể đã sửa dữ liệu, triển khai hoặc nghiệm thu tenant.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** Grain: một item doanh thu nguồn hiện hành trong ảnh S0, ledger 0L, role DOC, phân biệt theo system/client/ledger/company/fiscalYear/document/item. Raw 12, selected 11, outside scope 1 là R12. `document,item` làm R01/R08, R01/R09, R01/R10 và R01/R11 va chạm; có thể nêu bất kỳ ba cặp. R01/R12 khác ledger nên không được gọi là replay. Ledger hằng trong lát chọn không có nghĩa định danh đó vô nghĩa trong miền nguồn; scope và khóa phải được giữ hoặc quản lý ràng buộc rõ, không tự thu gọn vì một preview.

**Bài 2.** A: 10 dòng/10 khóa, missing1/extra0/duplicateCopies0/wrongPayload0; VND4300000/USD12000. B: 11 dòng/11 khóa, missing0/extra0/duplicateCopies0/wrongPayload2; tổng cũng không đổi. Cả hai HOLD so với hợp đồng S0. Anti-join/tập khóa hai phía bắt R04 mất; đối chiếu payload bắt R01/R02 sai. Uniqueness và tổng tiền cùng đạt vẫn chưa đủ.

**Bài 3.** SUM header lặp thành VND6300000/USD24000. Header đúng là 9, document text riêng là 5. Product P01/P02/P03 có distinct header 7/3/1, cộng 11 vì D001 và D004 có item ở hai product. Giữ header measure trong lớp header với key đủ; giữ amount item ở fact item. Nếu cần phân bổ header theo product, yêu cầu một hợp đồng phân bổ và kiểm hồi tổng, không tự đặt MAX, DISTINCT hoặc chia đều ngoài giả định.

**Bài 4.** 22 dòng, 22 khóa item+role. Item+currency chỉ có 13 tổ hợp vì chín item VND có hai role cùng currency. DOC: VND4300000 và USD12000 minor; LOCAL: VND7300000. Bỏ role làm VND11600000. Quantity được sao chép theo mỗi role trong mô hình dài của oracle; SUM qua cả hai role sẽ lặp cùng lượng vật lý, không tạo thêm hàng hóa. Cần lọc role hoặc tách mô hình số lượng theo grain riêng.

**Bài 5.** Các nhóm là P01/VND=1000000, 2 item; P02/VND=1100000, 2; P03/VND=0, 1; P01/USD=12345, 1; P02/USD=-345, 1. Tổng VND2100000/USD12000. P01/VND có C01/C02; P02/VND có C01/C04, nên không có customer duy nhất. Đưa customer vào group key sẽ đổi grain hoặc dùng lớp chi tiết đã giữ. Bridge giữ bảy đóng góp của lát này; khi drill-back dùng amount item để kiểm, không SUM lại sumMinor của nhóm trên từng quan hệ bridge.

**Bài 6.** Có thể viết: “SYN-GRAIN-01: PASS grain/khóa/payload và số học trong bộ nhớ ở S0. Dimension product chưa chứng nhận: cần phân biệt domain/hiệu lực/ngôn ngữ của hai P01 trước khi mapping. SAP runtime NOT EXECUTED; cổng sử dụng thật HOLD. Cần nguồn và metadata cùng snapshot, bản thiết kế gắn deployed version, readback bằng đúng consumer/quyền, cùng kiểm multiplicity/measure sau quan hệ. Thiếu một bằng chứng bắt buộc hoặc còn nhiều match trái hợp đồng thì tiếp tục HOLD.” Không gọi hai P01 là trùng lỗi chắc chắn khi chưa biết key dimension; cũng không mở MANY để né việc xác minh.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở đáp án; đây là câu hỏi phân biệt khái niệm, không yêu cầu thực hiện trên tenant.

1. Vì sao “mỗi dòng có UUID khác nhau” không chứng minh grain nghiệp vụ đúng? Trong current fact, attempt nên có vai trò gì?
2. Một trường key đang hằng trong preview có thể bỏ được chưa? Cần phân biệt uniqueness của mẫu với ranh giới namespace thế nào?
3. Hai fact có cùng 11 khóa và tổng tiền bằng nhau nhưng một fact mất product đúng của một item. Cổng nào còn phải kiểm, và tại sao count/tổng không đủ?
4. Vì sao KEY ở cấp item không làm header amount trở thành số đo cộng được trên mọi chiều? Có thể chữa bằng MAX toàn mô hình không?
5. Khi hai currency role của một item đều có mã VND, chúng có phải cùng quan sát không? Semantic type Amount with Currency giải quyết điều gì và không chứng minh điều gì?
6. Kết quả nhóm có 11 quan hệ bridge về nguồn. Có thể cộng measure nhóm sau khi nối bridge không? Khi nào việc thêm customer buộc đổi grain?
7. Nguồn S4A và S4B có key khác nhau nhưng có thể chứa bản sao của cùng một sự kiện kinh tế. Bài đã chứng minh được phép cộng chúng trong dữ liệu doanh nghiệp thật chưa?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** UUID có thể nhận dạng từng lần nhận vật lý, kể cả replay của cùng item. Nó không nói một dòng là sự kiện hay trạng thái nào; attempt dùng truy vết xử lý, không tự tạo giao dịch mới hoặc che bản sao ở current fact.

**Câu 2.** Chưa. Một mẫu chỉ gồm 0L có thể unique sau khi bỏ ledger nhưng raw R01/R12 chứng minh namespace rộng hơn còn cần trường đó. Chỉ thu gọn khi hợp đồng quản lý miền nguồn và thay đổi phạm vi một cách tường minh; không suy từ một màn preview.

**Câu 3.** Phải so payload theo từng key và đúng ảnh, gồm product/customer/period/unit theo hợp đồng. Sai gán chiều có thể chuyển tiền giữa các nhóm mà không đổi tổng, nên total và uniqueness cùng đạt vẫn không thay được kiểm ngữ nghĩa từng dòng.

**Câu 4.** Một header có nhiều item nên giá trị header lặp khi ghép xuống item; key item vẫn unique nhưng grain gốc của measure không đổi. MAX toàn mô hình chỉ lấy header lớn nhất, không phải tổng các header. Cần lớp header hoặc phép tính/phân bổ đúng cấp được thiết kế và kiểm riêng.

**Câu 5.** Không. DOC và LOCAL là hai cơ sở giá trị, dù currency hoặc số tiền trùng nhau; khóa của dạng dài phải phân biệt role. Semantic type giúp liên kết amount với cột currency và mô tả đơn vị, không xác minh tỷ giá, dấu, role, uniqueness hay sự cộng được.

**Câu 6.** Không mặc nhiên: mỗi group amount lặp theo số item đóng góp. Dùng amount item để đối chiếu drill-back hoặc giữ measure ở grain nhóm. Nếu trong một group key có nhiều customer và cần phân tích theo customer, phải đưa customer vào grain tổng hợp mới hoặc đọc lớp chi tiết, không chọn MIN để gắn nhãn.

**Câu 7.** Chưa. Lab giả định chúng độc lập để kiểm namespace và số học. Trên dữ liệu thật cần hợp đồng định danh/hợp nhất business event và phạm vi chỉ tiêu riêng; key nguồn unique không tự chứng minh không trùng kinh tế giữa hai hệ thống.

</details>

## Checklist nghiệm thu

- [ ] Câu grain nêu quan sát, scope, ảnh/phiên bản và role; item/header/aggregate được chọn theo yêu cầu có thể kiểm.
- [ ] Khóa nguồn giữ đủ namespace và dạng chuỗi; khóa output phản ánh đúng grain, không lấy UUID/attempt để che replay.
- [ ] Raw 12, selected 11 và R12 ngoài ledger được giải trình; không gọi hai ledger khác nhau là bản sao kỹ thuật.
- [ ] Cổng khóa null/trùng, thiếu/thừa và payload được kiểm riêng, giữ R04 bằng 0 và các amount âm.
- [ ] Baseline fact có 11 item/11 khóa và 9 header; VND4300000/USD12000 minor không bị gắn nhãn thành một kỳ/công ty duy nhất.
- [ ] Measure có grain gốc, dấu, currency/unit và aggregation cho phép; header lặp, tỷ lệ, số dư và distinct count có quy tắc riêng.
- [ ] EA/KG và DOC/LOCAL không bị trộn; dạng dài 22 dòng dùng item+role, không dùng item+currency như khóa đủ.
- [ ] Aggregate có chín khóa nhóm và 11 đóng góp, hồi tổng theo currency; không giữ document đại diện hoặc customer không phụ thuộc hàm.
- [ ] Bridge đủ nguồn và đúng nhóm; drill-back không SUM lại measure nhóm đã lặp.
- [ ] Biến thể hợp lệ như D006 hoặc snapshot/role mới có expected/hợp đồng riêng; không sửa lịch sử S0 cho khớp candidate.
- [ ] Mỗi dimension có domain/key/hiệu lực/ngôn ngữ/coverage và multiplicity được chứng minh; fact-only baseline được giữ để so sau quan hệ.
- [ ] Phiếu tách PASS fixture, dimension chưa chứng nhận và SAP runtime chưa chạy; chưa có đúng readback/quyền/phiên bản thì giữ HOLD vận hành.

## 10. Giới hạn và điều cần mang sang bài tiếp theo

Bài chọn một **current full snapshot** nhỏ và giả định các dòng từ S4A/S4B là các quan sát nghiệp vụ độc lập trong phạm vi fixture. Nếu thực tế cùng một business event được sao chép sang nhiều hệ thống, source key unique chưa chứng minh không trùng sự kiện kinh tế; cần hợp đồng định danh/hợp nhất riêng. Không tự xóa một dòng S4B vì có cùng document ở S4A, và cũng không tự kết luận được phép cộng cả hai chỉ từ namespace khác nhau.

Các tổng VND4300000/USD12000 là tổng kiểm soát của **toàn bộ fixture**, gồm hai năm và nhiều namespace. Chúng không được gắn nhãn thành doanh thu một công ty/tháng, số liệu hợp nhất tài chính hay kết quả được phê duyệt của doanh nghiệp. Khi người dùng hỏi một kỳ, phải lọc cùng kỳ ở nguồn, expected, fact và consumer. Phép cộng kiểm soát vẫn cần phân biệt với ý nghĩa báo cáo.

Oracle chưa mô hình hóa concurrency, delta, retention, schema evolution, fiscal-year variant, thời gian hiệu lực dimension hay quyền SAP ở runtime. Nó không kiểm object thật, execution plan hoặc tính nhất quán snapshot nhiều bảng. Vì vậy không gán kết quả local thành exactly-once, đầy đủ toàn nguồn, hoặc một chứng nhận về optimizer.

Trước vòng dimension, người học nên có thể tự giao một gói thiết kế gồm: câu grain, bộ khóa và phạm vi, từ điển measure/đơn vị, bảng fixture/expected, các ca âm bảo vệ dòng 0 và namespace, bảng tổng hợp nếu cần, cùng kết luận riêng cho fact, dimension và runtime. Nếu không giải thích được tại sao 11 item, 9 header và 9 group có thể cùng đúng, cần quay lại hợp đồng chứ chưa nên mở rộng sơ đồ.

## Tài liệu tham khảo

Các nguồn chính thức SAP dưới đây được mở và đối chiếu ngày **17/12/2026**. Chúng xác minh khái niệm và hành vi công cụ được dẫn trong bài; fixture, số học, tên object, khóa lab, oracle và ngưỡng kết luận do bài học thiết kế. Khi áp dụng thật, kiểm lại đúng release, loại space, entity và quyền. Không nguồn nào dưới đây thay thế việc xác minh hợp đồng dữ liệu của một CDS cụ thể.

1. [Create a Fact to Contain Measurable Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-fact-to-contain-measurable-data-30089bd.md): semantic usage Fact và vai trò measure/attribute.
2. [Set Key Columns to Uniquely Identify Records](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/set-key-columns-to-uniquely-identify-records-d9ef2c9.md): key không null, compound key, và sự khác biệt yêu cầu key giữa Fact/Dimension.
3. [Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md): định nghĩa measure, aggregation và cột đơn vị.
4. [Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md): amount/currency, quantity/unit và ý nghĩa semantic types.
5. [Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md): cột nhóm, hàm tổng hợp và HAVING tại Aggregation node.
6. [Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md): tổng hợp theo chiều và các trường hợp cần exception aggregation.
7. [Modeling Facts, Dimensions, Text Entities, and Hierarchies](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/modeling-facts-dimensions-text-entities-and-hierarchies-f8a1a25.md): tổ chức semantic usage, measures, attributes, keys và associations.
