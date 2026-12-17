# Thử truy cập analytical model bằng công cụ báo cáo được hỗ trợ

> **Trọng tâm bài học:** Một đường báo cáo chỉ được kiểm đúng khi người xem nhận đúng analytic model, hợp đồng truy vấn và tập dữ liệu được phép tại cùng mốc. **Nguyên tắc cốt lõi:** Chứng minh capability, identity, coverage và khóa nhóm/số đo bằng expected độc lập; hai client đồng ý hoặc connection test thành công không thay được các cổng đó.

## Mục tiêu học tập

- Phân loại đường SAC live, Excel SAP add-in, OData analytical, exposed view và tệp xuất theo đúng đối tượng cần kiểm.
- Thiết kế manifest gắn technical ID, runtime, cut, kỳ, biến, currency role và audience của mỗi lần quan sát.
- Tính expected riêng U_A/U_B/U_AB từ chứng từ và đối chiếu group key, NetMinor, SourceRows theo từng currency.
- Kiểm chứng mất dòng 0, thiếu nhóm, payload bù tổng và common-mode bằng các ca độc lập.
- Phân biệt expected denial, query hoàn tất rỗng, context chưa đủ và quan sát lỗi/cũ mà không mở rộng quyền.
- Viết hồ sơ PASS/HOLD/UNKNOWN có owner, điều kiện kiểm lại và giới hạn chưa kiểm SAP runtime.


Một analytic model mở được trong Data Builder chưa chứng minh rằng người dùng báo cáo có thể tìm, đọc và hiểu đúng số liệu của model đó. Ngược lại, một bảng trên công cụ báo cáo có số tổng giống bản xem trước cũng chưa chứng minh hai bên đang dùng cùng model, cùng kỳ, cùng người xem hay cùng mốc dữ liệu.

Bài này thuộc chương **Mô hình Datasphere** của module **SAP_DATA_ANALYTICS**. Mục đích là thiết kế và tự kiểm chứng một phép thử tiêu thụ dữ liệu: từ analytic model đã được chuẩn bị, qua đường truy cập được hỗ trợ, đến kết quả người xem thực sự nhận. Đầu ra cần có là hồ sơ kết luận có phạm vi, không phải một ảnh màn hình “connection successful”.

**Ranh giới thực hành:** Toàn bộ tên tenant, space, model, người xem, chứng từ và số tiền trong bài là tổng hợp. Không có tài khoản, token, mật khẩu hoặc địa chỉ hệ thống thật. Mã JavaScript chỉ xử lý mảng trong bộ nhớ; không gửi HTTP, không đăng nhập, không cấu hình quyền, không mở kết nối và không chạy hay triển khai đối tượng SAP. Các bước giao diện dưới đây là kế hoạch cho người đã được cấp quyền trong một môi trường thử nghiệm riêng, không phải chỉ thị thực hiện trên hệ thống đang vận hành.


Sơ đồ dưới là cổng quyết định của bài học. Nhánh đọc runtime chỉ là kế hoạch cho môi trường được cho phép; trong bài, mọi observation đều tổng hợp.

```mermaid
flowchart TD
    A["Chốt model, consumer và sản phẩm cần giao"] --> B["Lập manifest, persona và expected độc lập"]
    B --> C{"Capability và identity đủ bằng chứng?"}
    C -- Chưa --> U["UNKNOWN: giữ phần thiếu và owner"]
    C -- Có --> D["Nối đúng runtime, cut và biến hiệu lực"]
    D --> E{"Trạng thái đọc đúng hợp đồng?"}
    E -- Không --> H["HOLD: ghi sai khác, không đổi quyền"]
    E -- Có --> F["Kiểm coverage, schema và grain"]
    F --> G{"Đủ nhóm, payload và SourceRows?"}
    G -- Không --> H
    G -- Có --> I["So tổng riêng currency và scale"]
    I --> J["Ghi PASS riêng phạm vi đã chứng minh"]
    U --> K["Giữ lịch sử và điều kiện kiểm lại"]
    H --> K
    J --> L["Tách fixture khỏi cổng runtime và phát hành"]
    L --> K
```

## 1. Chọn đúng đối tượng và đúng đường tiêu thụ

### 1.1 “Công cụ kết nối được Datasphere” là phát biểu chưa đủ

Trước khi thử, viết một bộ ba rõ ràng:

- **Đối tượng:** analytic model nào, trong space nào, bản runtime nào.
- **Đường dùng:** SAP Analytics Cloud live, Excel qua đúng add-in, hay OData analytical.
- **Hợp đồng phân tích:** số đo, chiều, biến, ngôn ngữ, ngày tham chiếu và danh tính người xem cần hỗ trợ.

Một client có driver SQL không tự động trở thành client tiêu thụ ngữ nghĩa của analytic model. Một file Excel xuất từ preview không phải workbook đang truy vấn live. Một màn hình dùng view nguồn không chứng minh analytic model đã được kiểm. Phép thử phải giữ được cả ba thành phần trên từ đầu đến cuối.

Theo bảng công bố của SAP, analytic model được tiêu thụ bằng live connection trong SAP Analytics Cloud, bằng live connection qua SAP add-in trong Excel, và bằng OData ở các client phù hợp. ODBC/JDBC trong bảng đó là đường cho view được expose, không phải cơ sở để khẳng định có thể đọc trực tiếp cùng analytic model bằng SQL rồi giữ nguyên mọi ngữ nghĩa. Quy trình cũ dùng Analytical Dataset qua live connection đã được đánh dấu deprecated; bài chọn analytic model thay vì dựng ví dụ mới theo đường cũ. [SAP: Exposing Data For Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/exposing-data-for-consumption-40ec77e.md)

| Lựa chọn | Có thể là đường kiểm analytic model? | Phải xác minh thêm | Không được suy ra |
|---|---|---|---|
| SAP Analytics Cloud, live tới Datasphere | Có, theo tài liệu | Tenant/connection được duyệt, model, tính năng cần dùng và identity | Mọi tính năng của mọi nguồn live đều giống nhau |
| Excel với SAP Analytics Cloud, add-in for Microsoft Excel | Có, theo tài liệu | Đúng add-in, phiên bản/nền tảng, connection và capability | Excel bất kỳ hoặc Power Query mặc nhiên tương đương |
| Client có khả năng dùng OData analytical | Có điều kiện | OAuth phù hợp, metadata, biến, query options, coverage và ngữ nghĩa cần dùng | Hỗ trợ toàn bộ OData v4 hoặc mọi hành vi của SAC |
| Client ODBC/JDBC đọc exposed view | Đường dữ liệu khác | Phạm vi view, database user và hợp đồng đối chiếu riêng | Đã kiểm analytic model chỉ vì cùng đọc một bảng nguồn |
| CSV/XLSX xuất từ preview | Tệp bằng chứng tại một thời điểm | Phạm vi, audience, export policy và định dạng | Là live connection hoặc bằng chứng dữ liệu sẽ luôn mới |

Bảng trên dùng để **chọn và giới hạn phép thử**, không hướng dẫn tạo connection mới. Nếu chưa có đường được duyệt, kết luận là chưa đủ điều kiện thử runtime; không tự dựng đường khác để làm bài “đạt”.

### 1.2 Chọn một đường chính, một đường đối chứng có mục đích

Trong tình huống này, đường chính là **SAP Analytics Cloud live**. Đường đối chứng là **Excel qua SAP Analytics Cloud add-in** nếu môi trường học tập đã có đủ điều kiện. OData analytical là một phương án khảo sát capability riêng, không bắt buộc thêm vào chỉ để đủ số công cụ.

Hai client đồng ý với nhau vẫn có thể cùng sai vì cùng chọn nhầm kỳ hoặc cùng bỏ dòng bằng 0. Vì thế:

1. Có chuẩn độc lập từ dữ liệu tổng hợp đã chốt.
2. Mỗi client được so riêng với chuẩn.
3. Chỉ so hai client với nhau sau khi biết chúng dùng cùng hợp đồng.
4. Kết luận chỉ bao phủ số đo/chiều và đường thực sự đã kiểm.

Không lấy tên thương mại của client làm bằng chứng rằng một hierarchy, reference date, biến nhiều giá trị hoặc kiểu tổng hợp đã được hỗ trợ đúng. Danh sách khả năng cần dùng phải được kiểm theo tài liệu và môi trường phiên bản đang xét.

## 2. Cổng capability, phiên bản và quyền trước khi đọc số

### 2.1 Phiếu capability phải có ba trạng thái

“Supported” trong tài liệu sản phẩm và “đã được chứng minh trong cấu hình của tổ chức” là hai tầng khác nhau. Dùng ba trạng thái cho từng yêu cầu:

- **SUPPORTED / VERIFIED:** tài liệu phù hợp và bằng chứng môi trường đáp ứng hợp đồng.
- **UNSUPPORTED:** đường được chọn không đáp ứng một yêu cầu bắt buộc.
- **UNVERIFIED:** chưa có đủ bằng chứng; không đổi nhãn thành unsupported hoặc pass.

Mẫu ghi trên giấy:

| Yêu cầu | Bằng chứng tối thiểu | Chủ xác nhận | Cách xử lý nếu thiếu |
|---|---|---|---|
| Đúng loại đối tượng analytic model | Technical ID, space, loại đối tượng | Chủ model | Không dùng view trùng tên thay thế |
| Runtime khớp bản đã duyệt | Liên kết bản cấu hình với phiên bản runtime | Modeler được phép | UNKNOWN_VERSION |
| Đường SAC live phù hợp | Loại connection và tài liệu tương ứng | Chủ nền tảng | UNKNOWN_CAPABILITY |
| Biến kỳ và currency role được truyền đúng | Giá trị hiệu lực trong lần đọc | Người kiểm/owner model | Không tin mặc định chưa được ghi |
| Đúng scope người xem | Danh tính được xác nhận và quyền đã duyệt | Chủ quyền dữ liệu | Không thử tài khoản khác để né lỗi |
| Kết quả phủ đủ truy vấn | Không bị top-N, trang còn thiếu hoặc giới hạn chưa xử lý | Người kiểm client | UNKNOWN_COVERAGE |
| Cách hiển thị tiền giữ đúng nghĩa | Currency, scale và định dạng raw/display tách riêng | Chủ số đo | Không cộng các đồng tiền khác nhau |

Những nhãn quyết định này là quy ước hồ sơ của bài, không phải mã trạng thái chuẩn của SAP.

### 2.2 Bản thiết kế đang mở không nhất thiết là bản consumer dùng

SAP phân biệt save vào design-time repository với deploy sang runtime. Một bản đã lưu có thay đổi chưa triển khai không được dùng thay bằng chứng về định nghĩa consumer đang đọc. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Trong bài, `AM_CONSUME_10` và version `R7` chỉ là nhãn tổng hợp. Nếu một quan sát ghi `R6`, không gọi chênh lệch là lỗi SAC trước khi làm rõ phiên bản. Nếu không biết runtime version, ghi chưa biết. Không tự deploy bản draft để làm phép so trở nên hợp lệ.

Tương tự, `dataCut=C17` là mã ảnh dữ liệu do hồ sơ học tập quy định; nó không phải timestamp refresh được SAP tự động bảo đảm. Muốn dùng cùng khái niệm trên hệ thống thật, cần bằng chứng rằng nguồn và consumer đang đại diện cho cùng ảnh/cut hoặc một hợp đồng nhất quán khác đã được chấp thuận.

### 2.3 Quyền vào công cụ, quyền thấy model và quyền thấy dòng là ba cổng

Với đường SAC live, tài liệu yêu cầu scoped role cho space với quyền đọc Data Warehouse Consumption và Space Files; DW Consumer là mẫu vai trò phục vụ tiêu thụ. Nếu có data access control, tập dữ liệu nhận được phụ thuộc người dùng. [SAP: Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/r/43509d67b8b84e66a30851e832f66911/cloud/en-US/a2c5486c03174620be9de3c8c769ce54.html)

Không suy rộng quyền đó thành quyền chỉnh model, xem raw mọi nguồn, đọc bảng permissions, xuất dữ liệu hoặc quản trị connection. Người chỉ cần đọc báo cáo không nên được cấp thêm quyền xây mô hình chỉ để xử lý một lỗi hiển thị.

Data access control là lớp bảo vệ theo tiêu chí và đường sử dụng được tài liệu quy định. Phải kiểm đúng consumer boundary; không dùng việc modeler nhìn thấy một bảng trong space của mình để suy ra rằng người dùng ngoài space có cùng tập dòng. Bài chỉ đánh giá **quan sát tổng hợp giả định** của những persona đã được cho phép trong hợp đồng, không mô phỏng cách né hoặc thay đổi cơ chế bảo vệ. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Một yêu cầu đọc bị từ chối là một kết quả truy cập. Nó không tương đương với truy vấn thành công trả về tập rỗng. Cả hai cần có ca kỳ vọng riêng.

## 3. Hợp đồng kiểm chứng CONSUME_10

### 3.1 Sản phẩm và điểm đọc

Nhóm phân tích cần một bảng báo cáo số tiền thuần tháng 11/2026 theo company, currency và product. Bảng phải giữ các nhóm bằng 0 trong lượt kiểm soát. Người xem không cần raw document trên báo cáo này; việc kiểm chi tiết nằm ở fixture và chuẩn độc lập được phép dùng.

| Thành phần | Giá trị quy định trong lab |
|---|---|
| Nguồn logic | S4_SYN, client 100, ledger 0L |
| Grain nguồn | Một dòng chứng từ theo system/client/ledger/company/year/document/item |
| Space/model tổng hợp | SALES_LAB / AM_CONSUME_10 |
| Runtime definition | R7 |
| Mốc dữ liệu | C17 |
| Khoảng ngày | Từ 2026-11-01, gồm đầu; đến 2026-12-01, không gồm cuối |
| Currency role | DOC |
| Output grain | Company + Currency + Product |
| Số đo | NetMinor và SourceRows |
| NetMinor | Số nguyên đơn vị nhỏ theo currency; đã có dấu, không tự đảo lần nữa |
| SourceRows | Số dòng fact đóng góp vào nhóm trong fixture, không phải số dòng của bảng báo cáo |
| Kiểu kiểm | Không zero suppression, không top-N, không subtotal lẫn vào detail group |
| Ngôn ngữ trình bày | vi; ID vẫn là ID, nhãn dịch không thay khóa |
| Đích nhận hồ sơ | Owner báo cáo được phép xem từng phạm vi; không gửi ảnh toàn bộ cho persona hẹp |

`SourceRows` là số đo kiểm soát được định nghĩa riêng cho lab, không phải hứa rằng mọi analytic model sẵn có đều có cột này. Nếu model thực tế không công bố số đo kiểm soát phù hợp, người kiểm phải có một nguồn bằng chứng được phép khác; không lén thêm document key hoặc mở thêm dữ liệu cho consumer.

### 3.2 Persona là hợp đồng thử, không phải tài khoản thật

| Persona tổng hợp | Có quyền đọc model trong lab? | Company được phép | Kỳ vọng của ca |
|---|---|---|---|
| U_A | Có | VN10 | 5 fact, 4 nhóm; VND1000000/USD12000 minor |
| U_B | Có | VN20 | 5 fact, 4 nhóm; VND900000/USD2500 minor |
| U_AB | Có | VN10, VN20 | 10 fact, 8 nhóm; VND1900000/USD14500 minor |
| U_NONE | Không | Không áp dụng | Từ chối truy cập, không phải bảng 0 |
| U_A ở kỳ tháng 12 | Có | VN10 | 1 fact, 1 nhóm; VND900000 minor |
| U_A ở kỳ tháng 10 | Có | VN10 | Truy vấn thành công, 0 nhóm theo fixture |

Các nhãn U_A/U_B/U_AB là dữ kiện bài tập. Không dùng chúng như danh sách tài khoản để đăng nhập, không đặt user ID thật vào mã và không yêu cầu người học tự gán quyền. Trên môi trường thật, chỉ owner quyền được xác nhận persona, phạm vi và cách thu bằng chứng của lượt thử.

### 3.3 Dữ liệu chứng từ đầy đủ

Mỗi dòng dưới dùng system=S4_SYN, client=100 và year=2026. Document/item là chuỗi, giữ số 0 đầu. Các ID R01–R12 chỉ giúp đọc bảng, không nằm trong khóa nghiệp vụ.

| ID | Ledger | Company | Document | Item | PostingDate | Product | Currency | NetMinor |
|---|---|---|---|---|---|---|---|---:|
| R01 | 0L | VN10 | 000001 | 001 | 2026-11-01 | P01 | VND | 1200000 |
| R02 | 0L | VN10 | 000001 | 002 | 2026-11-01 | P02 | VND | -200000 |
| R03 | 0L | VN10 | 000002 | 001 | 2026-11-04 | P01 | VND | 0 |
| R04 | 0L | VN10 | 000003 | 001 | 2026-11-06 | P01 | USD | 12345 |
| R05 | 0L | VN10 | 000004 | 001 | 2026-11-07 | P02 | USD | -345 |
| R06 | 0L | VN20 | 000001 | 001 | 2026-11-02 | P01 | VND | 300000 |
| R07 | 0L | VN20 | 000005 | 001 | 2026-11-05 | P02 | VND | 700000 |
| R08 | 0L | VN20 | 000006 | 001 | 2026-11-08 | P01 | VND | -100000 |
| R09 | 0L | VN20 | 000007 | 001 | 2026-11-09 | P02 | USD | 2500 |
| R10 | 0L | VN20 | 000008 | 001 | 2026-11-10 | P03 | USD | 0 |
| R11 | 0L | VN10 | 000009 | 001 | 2026-12-01 | P01 | VND | 900000 |
| R12 | 2L | VN20 | 000010 | 001 | 2026-11-11 | P01 | VND | 400000 |

R11 không thuộc tháng 11 vì đầu tháng 12 là cận phải không được lấy. R12 cùng tháng nhưng khác ledger. Một query chỉ lọc ngày sẽ lấy nhầm R12; một query dùng điều kiện cuối kỳ không đúng có thể lấy nhầm R11.

R01 và R06 dùng cùng document/item nhưng khác company nên là hai dòng hợp lệ. R01 và R02 cùng header nhưng khác item. Không được DISTINCT theo document hoặc theo amount rồi gọi là khử trùng kỹ thuật.

### 3.4 Bảng nhóm chuẩn nhập độc lập

Bảng này được tính từ các dòng đủ scope và quyền. Đây là expected cho U_AB, **không phải kết quả lấy từ một client rồi coi như chuẩn**.

| Company | Currency | Product | NetMinor | SourceRows |
|---|---|---|---:|---:|
| VN10 | VND | P01 | 1200000 | 2 |
| VN10 | VND | P02 | -200000 | 1 |
| VN10 | USD | P01 | 12345 | 1 |
| VN10 | USD | P02 | -345 | 1 |
| VN20 | VND | P01 | 200000 | 2 |
| VN20 | VND | P02 | 700000 | 1 |
| VN20 | USD | P02 | 2500 | 1 |
| VN20 | USD | P03 | 0 | 1 |

Tổng VND=1200000−200000+200000+700000=1900000. Tổng USD=12345−345+2500+0=14500 minor, tức 145,00 USD theo scale lab là 2. Không cộng 1900000 với 14500 thành “tổng tiền chung”.

Tám nhóm đóng góp mười SourceRows. Mất R03 vẫn giữ tám nhóm và cả hai tổng tiền nhưng SourceRows của VN10/VND/P01 đổi từ 2 xuống 1. Mất R10 làm bảng còn bảy nhóm, tổng tiền vẫn giữ nguyên. Hai lỗi có cùng tác động lên tổng nhưng khác cách kiểm phát hiện.

## 4. Kế hoạch thao tác trên một môi trường đã được cho phép

### 4.1 Cổng trước khi mở client

Trước bất kỳ lượt đọc thật nào, owner và người kiểm cần chốt trên hồ sơ:

1. Môi trường sandbox và đường đọc nào đã được duyệt.
2. Technical ID, space và runtime definition được phép dùng.
3. Persona và phạm vi được phép kiểm, người chịu trách nhiệm xác nhận.
4. Truy vấn kiểm soát gồm chiều, số đo, biến, filter và ngày tham chiếu nào.
5. Bằng chứng nào được lưu, ở đâu, ai được đọc, có được export hay không.
6. Giới hạn số lượt đọc, thời gian chờ và điều kiện dừng khi có lỗi.
7. Cách tránh trộn cache/cut hoặc trạng thái của lần quan sát khác nhau.

Thiếu một mục bắt buộc thì giữ UNKNOWN tương ứng. Không cần quyền admin để ghi rằng capability chưa được chứng minh. Không phải lỗi nào cũng cần thử lại; nếu có dấu hiệu scope trả về rộng hơn dự kiến, dừng sử dụng kết quả và chuyển đúng owner thay vì tiếp tục chụp hoặc xuất thêm.

### 4.2 Đường SAP Analytics Cloud live

Với connection đã tồn tại và được phê duyệt, người có quyền tạo một bảng thử trong nội dung kiểm soát được phép, chọn đúng Datasphere connection, space và analytic model. Tên hiển thị chỉ giúp tìm kiếm; hồ sơ phải giữ technical ID để phân biệt các model trùng tên.

Đưa Company, Currency, Product vào grain bảng và NetMinor/SourceRows vào số đo. Ghi giá trị biến kỳ/currency role có hiệu lực, filter hiện dùng và việc tắt zero suppression/top-N cho ca kiểm. Sau khi có kết quả, so từng group key và từng số đo với expected của đúng persona. Đây là cách thiết kế phép kiểm, không phải xác nhận rằng các nút có cùng tên ở mọi release.

Tài liệu SAC mô tả live data connections tới Datasphere và nêu các điều kiện tích hợp; phần hạn chế của đường live cần được kiểm theo tài liệu và SAP Note được dẫn trong đó. Không suy từ connection thành công rằng mọi tính năng phân tích dự định dùng đều hợp lệ. Bài không yêu cầu đổi trusted origins, browser policy hoặc cơ chế xác thực. [SAP: Live Data Connections to SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ad4281e2875949f0b4d45d1072ff4c38.html?locale=en-US)

Với ca tạo story cho analytic model, chọn **Optimized Design Experience** theo tài liệu; Classic Design Experience không hỗ trợ analytic model. Đây là điều kiện lựa chọn client, không phải yêu cầu tạo story hoặc đổi cấu hình trong bài. [SAP: Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/a2c5486c03174620be9de3c8c769ce54.html?locale=en-US&state=PRODUCTION&version=cloud)

### 4.3 Excel phải là đúng add-in, đúng kiểu kết nối

Excel trong tình huống là Excel có **SAP Analytics Cloud, add-in for Microsoft Excel** và một đường live được hỗ trợ, không phải thao tác mở CSV vừa xuất từ SAC. Tài liệu Datasphere nêu đường tiêu thụ analytic model qua add-in này. [SAP: Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/r/43509d67b8b84e66a30851e832f66911/cloud/en-US/ef6e226fc32e48a5b3655fdb1102c0d5.html)

Người kiểm cần giữ cùng persona, cùng định nghĩa bảng, kỳ và cut; sau đó kiểm riêng:

- Có chọn đúng nguồn và model, không phải bảng lưu cũ trong workbook.
- Connection/nguồn dữ liệu được nhận diện được trong bằng chứng cho phép.
- Các filter workbook/sheet/table không làm hẹp hoặc mở rộng scope ngoài hợp đồng.
- Các giá trị raw có scale giống chuẩn; cell format không được coi là quy đổi.
- Refresh có kết quả hoàn tất hoặc lỗi được phân biệt rõ; không gọi số cũ còn trên sheet là kết quả lần đọc thất bại.
- Công thức Excel thêm sau dữ liệu không được lẫn vào số đo của analytic model.

Hỗ trợ có thể phụ thuộc nền tảng và phiên bản add-in. Tài liệu System Requirements and Technical Prerequisites là nơi kiểm điều kiện triển khai, không nên đoán chỉ từ việc có Microsoft 365. [SAP: System Requirements and Technical Prerequisites](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD_OFFICE/2b73edbc8f8f4189a36bc7a2e038185c/ddbdfe77a32c424ba4bc98704e9ba3f3.html)

### 4.4 OData analytical không phải bản sao của giao diện SAC

Nếu đã có client/OAuth được duyệt cho môi trường thử, cần xác minh đúng analytical service cho analytic model và các biến/query options được hỗ trợ. Tài liệu phân biệt analytical với relational; các lựa chọn trường có thể làm thay đổi grain tổng hợp, và pagination/annotation có giới hạn riêng. Không giả định mọi query option của OData v4 đều dùng được; đặc biệt không lấy count theo một đường relational rồi coi là count của cùng kết quả analytical. [SAP: Consuming Data via the OData API](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/7a453609c8694b029493e7d87e0de60a.html)

Bài không đưa tenant URL hay request xác thực để chạy thật. Ở mức thiết kế, ghi nhận:

- Asset và metadata thuộc đúng model được duyệt.
- Biến và bộ trường chọn xác định đúng grain Company/Currency/Product.
- Client không bỏ qua trang tiếp theo, lỗi trả về hoặc thông tin giới hạn.
- Trạng thái hoàn tất phạm vi được chứng minh, không chỉ một trang đầu có số.
- Identity có hiệu lực và quyền của OAuth client được owner xác nhận.
- Dữ liệu, metadata và tổng kiểm soát cùng một hợp đồng.

Đối với technical identity, không mặc nhiên lấy expected của người dùng tương tác U_A. Nếu cơ chế định danh hoặc audience khác, tạo một ca được phê duyệt với expected riêng. Không sao chép token của một người để làm hai client “giống nhau”.

### 4.5 Preview là đối chứng có giá trị nhưng không phải consumer runtime

Analytical preview hỗ trợ xem dữ liệu tổng hợp, filter, variable, totals và zero suppression; việc export có thể bị bảo vệ trong properties của model. Vì vậy, cần ghi cả cấu hình preview trước khi so với báo cáo. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

Không lấy preview của modeler toàn quyền làm expected cho U_A chỉ được VN10. Không bật export hoặc đổi protection chỉ để lấy file kiểm. Nếu chỉ được phép nhìn các nhóm tổng hợp, dùng đúng những nhóm đó và ghi phần chưa chứng minh. Một screenshot không chứa các hàng ngoài khung nhìn không tự chứng minh toàn bộ scope đã được kiểm.

## 5. Oracle tổng hợp trong bộ nhớ

### 5.1 Đọc quy tắc trước khi chạy

Mã dưới có ba lớp tách biệt:

1. Fixture raw và một bộ expected nhóm được nhập độc lập.
2. Hàm mô phỏng kết quả đọc theo scope/persona để tạo các quan sát học tập.
3. Hàm đánh giá một quan sát theo hợp đồng, cùng các ca âm độc lập.

Đây **không phải thư viện xác thực**. Mảng companies trong mã không cấp quyền trên hệ thống nào; nhãn capability chỉ là dữ liệu giả định để thử cổng quyết định. Hàm không chứng minh DAC, OAuth, network, cache, query engine, độ bền hay hiệu năng của SAP.

Các ca thử chỉ đổi dữ liệu trong bộ nhớ. Không có phép ghi database hoặc file. Có thể đọc và tính tay trước rồi mới dùng Node.js để tự kiểm. Không cần cài package.

```javascript
"use strict";

function assert(ok, label) {
  if (!ok) throw new Error(label);
}
const copy = x => JSON.parse(JSON.stringify(x));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const fields = ["Company", "Currency", "Product", "NetMinor", "SourceRows"];
const base = {
  model: "AM_CONSUME_10", space: "SALES_LAB", definition: "R7",
  dataCut: "C17", ledger: "0L", from: "2026-11-01", to: "2026-12-01",
  currencyRole: "DOC", language: "vi"
};
const people = {
  U_A: {modelAllowed: true, companies: ["VN10"]},
  U_B: {modelAllowed: true, companies: ["VN20"]},
  U_AB: {modelAllowed: true, companies: ["VN10", "VN20"]},
  U_NONE: {modelAllowed: false, companies: []}
};
const routes = ["SAC_LIVE", "EXCEL_SAC_ADDIN", "ODATA_ANALYTICAL"];
const raw = [
  ["R01","0L","VN10","000001","001","2026-11-01","P01","VND",1200000],
  ["R02","0L","VN10","000001","002","2026-11-01","P02","VND",-200000],
  ["R03","0L","VN10","000002","001","2026-11-04","P01","VND",0],
  ["R04","0L","VN10","000003","001","2026-11-06","P01","USD",12345],
  ["R05","0L","VN10","000004","001","2026-11-07","P02","USD",-345],
  ["R06","0L","VN20","000001","001","2026-11-02","P01","VND",300000],
  ["R07","0L","VN20","000005","001","2026-11-05","P02","VND",700000],
  ["R08","0L","VN20","000006","001","2026-11-08","P01","VND",-100000],
  ["R09","0L","VN20","000007","001","2026-11-09","P02","USD",2500],
  ["R10","0L","VN20","000008","001","2026-11-10","P03","USD",0],
  ["R11","0L","VN10","000009","001","2026-12-01","P01","VND",900000],
  ["R12","2L","VN20","000010","001","2026-11-11","P01","VND",400000]
].map(a => ({
  id:a[0], system:"S4_SYN", client:"100", year:"2026",
  ledger:a[1], company:a[2], document:a[3], item:a[4],
  day:a[5], product:a[6], currency:a[7], amount:a[8]
}));
function factKey(r) {
  return JSON.stringify([
    r.system,r.client,r.ledger,r.company,r.year,r.document,r.item
  ]);
}
function groupKey(r) {
  return JSON.stringify([r.Company,r.Currency,r.Product]);
}
function validFacts(rows) {
  const seen = new Set();
  for (const r of rows) {
    for (const f of ["system","client","ledger","company","year",
                     "document","item","day","product","currency"]) {
      assert(typeof r[f] === "string" && r[f].length > 0, "FACT_FIELD_" + f);
    }
    assert(["VND","USD"].includes(r.currency), "FACT_CURRENCY");
    assert(Number.isSafeInteger(r.amount), "FACT_AMOUNT");
    assert(!seen.has(factKey(r)), "FACT_DUPLICATE");
    seen.add(factKey(r));
  }
}
validFacts(raw);
function report(rows, who, ctx) {
  const p = people[who];
  assert(p && p.modelAllowed, "SIMULATION_NOT_ALLOWED");
  const groups = new Map();
  for (const r of rows) {
    if (r.system !== "S4_SYN" || r.client !== "100" || r.year !== "2026"
        || r.ledger !== ctx.ledger || r.day < ctx.from || r.day >= ctx.to
        || !p.companies.includes(r.company)) continue;
    const key = JSON.stringify([r.company,r.currency,r.product]);
    if (!groups.has(key)) groups.set(key, {
      Company:r.company, Currency:r.currency, Product:r.product,
      NetMinor:0, SourceRows:0
    });
    const g = groups.get(key);
    g.NetMinor += r.amount;
    g.SourceRows += 1;
    assert(Number.isSafeInteger(g.NetMinor), "GROUP_AMOUNT_OVERFLOW");
  }
  return [...groups.values()].sort((a,b) => groupKey(a).localeCompare(groupKey(b)));
}
const expectedAll = [
  ["VN10","VND","P01",1200000,2],
  ["VN10","VND","P02",-200000,1],
  ["VN10","USD","P01",12345,1],
  ["VN10","USD","P02",-345,1],
  ["VN20","VND","P01",200000,2],
  ["VN20","VND","P02",700000,1],
  ["VN20","USD","P02",2500,1],
  ["VN20","USD","P03",0,1]
].map(a => ({Company:a[0],Currency:a[1],Product:a[2],
             NetMinor:a[3],SourceRows:a[4]}));
const expectedDecA = [
  {Company:"VN10",Currency:"VND",Product:"P01",NetMinor:900000,SourceRows:1}
];
function expected(who, ctx) {
  if (ctx.from === base.from && ctx.to === base.to) {
    return expectedAll.filter(r => people[who].companies.includes(r.Company));
  }
  if (who === "U_A" && ctx.from === "2026-12-01" && ctx.to === "2027-01-01") {
    return expectedDecA;
  }
  if (who === "U_A" && ctx.from === "2026-10-01" && ctx.to === "2026-11-01") {
    return [];
  }
  throw new Error("NO_INDEPENDENT_EXPECTED_FOR_THIS_CASE");
}
function observation(who, route, ctx = base) {
  const allowed = people[who].modelAllowed;
  return {
    context:{...ctx,audience:who},
    route, capabilityVerified:true, identityVerified:true,
    status:allowed ? "OK" : "DENIED",
    complete:true, zeroSuppression:false, schema:[...fields],
    rows:allowed ? report(raw,who,ctx) : []
  };
}
function totals(rows) {
  const t = {};
  for (const r of rows) t[r.Currency] = (t[r.Currency] || 0) + r.NetMinor;
  return Object.fromEntries(Object.entries(t).sort(([a],[b]) => a.localeCompare(b)));
}
function assess(o, who, ctx = base) {
  const p = people[who];
  if (!p) return {decision:"UNKNOWN_PERSONA"};
  if (!routes.includes(o.route)) return {decision:"HOLD_ROUTE"};
  if (o.capabilityVerified !== true) return {decision:"UNKNOWN_CAPABILITY"};
  if (o.identityVerified !== true) return {decision:"UNKNOWN_IDENTITY"};
  const wantContext = {...ctx,audience:who};
  for (const k of Object.keys(wantContext)) {
    if (!o.context || o.context[k] !== wantContext[k]) {
      return {decision:"UNKNOWN_CONTEXT",field:k};
    }
  }
  if (!p.modelAllowed) {
    return {decision:o.status === "DENIED" && o.rows.length === 0
      ? "PASS_EXPECTED_DENIAL" : "HOLD_ACCESS"};
  }
  if (o.status !== "OK") return {decision:"HOLD_ACCESS"};
  if (o.complete !== true) return {decision:"UNKNOWN_COVERAGE"};
  if (o.zeroSuppression !== false) return {decision:"HOLD_PRESENTATION_SCOPE"};
  if (!same(o.schema,fields) || !Array.isArray(o.rows)) {
    return {decision:"HOLD_SCHEMA"};
  }
  const actual = new Map();
  for (const r of o.rows) {
    if (!p.companies.includes(r.Company)) return {decision:"HOLD_SCOPE"};
    if (!["VND","USD"].includes(r.Currency)
        || typeof r.Product !== "string" || r.Product.length === 0
        || !Number.isSafeInteger(r.NetMinor)
        || !Number.isSafeInteger(r.SourceRows) || r.SourceRows <= 0) {
      return {decision:"HOLD_VALUE"};
    }
    const k = groupKey(r);
    if (actual.has(k)) return {decision:"HOLD_DUPLICATE_GROUP"};
    actual.set(k,r);
  }
  const wanted = new Map(expected(who,ctx).map(r => [groupKey(r),r]));
  const missing = [...wanted.keys()].filter(k => !actual.has(k));
  const extra = [...actual.keys()].filter(k => !wanted.has(k));
  const changed = [...wanted.keys()].filter(k => actual.has(k) &&
    (wanted.get(k).NetMinor !== actual.get(k).NetMinor ||
     wanted.get(k).SourceRows !== actual.get(k).SourceRows));
  const sourceRows = o.rows.reduce((s,r) => s+r.SourceRows,0);
  return {
    decision:missing.length || extra.length || changed.length ? "HOLD_DATA" : "PASS_FIXTURE",
    groups:o.rows.length, sourceRows,
    missing:missing.length, extra:extra.length, changed:changed.length,
    totals:totals(o.rows)
  };
}
function setDecision(o, who, want, label, ctx = base) {
  const result = assess(o,who,ctx);
  assert(result.decision === want, label + ":" + JSON.stringify(result));
  return result;
}
for (const route of routes) {
  for (const who of ["U_A","U_B","U_AB"]) {
    setDecision(observation(who,route),who,"PASS_FIXTURE","POSITIVE_" + route + who);
  }
}
assert(same(totals(expected("U_A",base)),{USD:12000,VND:1000000}),"TOTAL_A");
assert(same(totals(expected("U_B",base)),{USD:2500,VND:900000}),"TOTAL_B");
assert(same(totals(expectedAll),{USD:14500,VND:1900000}),"TOTAL_AB");
assert(expectedAll.reduce((s,r) => s+r.SourceRows,0) === 10,"FACT_COUNT_AB");
setDecision(observation("U_NONE","SAC_LIVE"),"U_NONE",
            "PASS_EXPECTED_DENIAL","DENY_AS_EXPECTED");

const cases = {};
let o = observation("U_A","SAC_LIVE");
o.rows = observation("U_AB","SAC_LIVE").rows;
cases.N1 = setDecision(o,"U_A","HOLD_SCOPE","WRONG_AUDIENCE_ROWS");

o = observation("U_A","SAC_LIVE");
o.context.dataCut = "C16";
cases.N2 = setDecision(o,"U_A","UNKNOWN_CONTEXT","STALE_CUT");

o = observation("U_AB","ODATA_ANALYTICAL");
o.complete = false;
cases.N3 = setDecision(o,"U_AB","UNKNOWN_COVERAGE","PARTIAL_PAGE");

o = observation("U_B","EXCEL_SAC_ADDIN");
o.rows = o.rows.filter(r => r.NetMinor !== 0);
cases.N4 = setDecision(o,"U_B","HOLD_DATA","HIDDEN_ZERO_GROUP");
assert(cases.N4.missing === 1 && cases.N4.sourceRows === 4,"N4_COUNTS");
assert(same(cases.N4.totals,{USD:2500,VND:900000}),"N4_TOTALS_SAME");

o = observation("U_A","SAC_LIVE");
o.rows = report(raw.filter(r => r.id !== "R03"),"U_A",base);
cases.N5 = setDecision(o,"U_A","HOLD_DATA","LOST_ZERO_FACT");
assert(cases.N5.groups === 4 && cases.N5.sourceRows === 4 &&
       cases.N5.changed === 1,"N5_COUNTS");
assert(same(cases.N5.totals,{USD:12000,VND:1000000}),"N5_TOTALS_SAME");

o = observation("U_A","SAC_LIVE");
for (const r of o.rows) {
  if (r.Currency === "VND" && r.Product === "P01") r.NetMinor += 100;
  if (r.Currency === "VND" && r.Product === "P02") r.NetMinor -= 100;
}
cases.N6 = setDecision(o,"U_A","HOLD_DATA","COMPENSATING_PAYLOAD");
assert(cases.N6.changed === 2 &&
       same(cases.N6.totals,{USD:12000,VND:1000000}),"N6_SAME_TOTAL");

o = observation("U_B","SAC_LIVE");
o.rows.find(r => r.Product === "P03").Product = "P99";
cases.N7 = setDecision(o,"U_B","HOLD_DATA","WRONG_ZERO_GROUP_KEY");
assert(cases.N7.missing === 1 && cases.N7.extra === 1,"N7_KEYS");

o = observation("U_B","SAC_LIVE");
o.rows.push(copy(o.rows.find(r => r.Product === "P03")));
cases.N8 = setDecision(o,"U_B","HOLD_DUPLICATE_GROUP","DUPLICATE_ZERO_GROUP");

o = observation("U_A","EXCEL_SAC_ADDIN");
o.rows.find(r => r.Currency === "USD" && r.Product === "P01").NetMinor = 123.45;
cases.N9 = setDecision(o,"U_A","HOLD_VALUE","DISPLAY_NOT_MINOR");

o = observation("U_A","ODBC_VIEW");
cases.N10 = setDecision(o,"U_A","HOLD_ROUTE","WRONG_OBJECT_ROUTE");

o = observation("U_A","SAC_LIVE");
o.capabilityVerified = false;
cases.N11 = setDecision(o,"U_A","UNKNOWN_CAPABILITY","UNVERIFIED_FEATURE");

o = observation("U_A","SAC_LIVE");
o.identityVerified = false;
cases.N12 = setDecision(o,"U_A","UNKNOWN_IDENTITY","UNVERIFIED_IDENTITY");

o = observation("U_A","SAC_LIVE");
o.status = "DENIED"; o.rows = [];
cases.N13 = setDecision(o,"U_A","HOLD_ACCESS","UNEXPECTED_DENIAL");

o = observation("U_NONE","SAC_LIVE");
o.status = "OK"; o.rows = [];
cases.N14 = setDecision(o,"U_NONE","HOLD_ACCESS","EMPTY_NOT_DENIAL");

o = observation("U_A","SAC_LIVE");
o.context.model = "AM_SAME_LABEL_DIFFERENT_ID";
cases.N15 = setDecision(o,"U_A","UNKNOWN_CONTEXT","WRONG_MODEL");

o = observation("U_A","SAC_LIVE");
delete o.context.currencyRole;
cases.N16 = setDecision(o,"U_A","UNKNOWN_CONTEXT","MISSING_VARIABLE");

const dec = {...base,from:"2026-12-01",to:"2027-01-01"};
const oct = {...base,from:"2026-10-01",to:"2026-11-01"};
const passDec = setDecision(observation("U_A","SAC_LIVE",dec),"U_A",
                           "PASS_FIXTURE","DECEMBER_CASE",dec);
const passEmpty = setDecision(observation("U_A","SAC_LIVE",oct),"U_A",
                             "PASS_FIXTURE","SUCCESSFUL_EMPTY",oct);
assert(passDec.groups === 1 && passDec.sourceRows === 1 &&
       same(passDec.totals,{VND:900000}),"DEC_CONTROL");
assert(passEmpty.groups === 0 && passEmpty.sourceRows === 0,"EMPTY_CONTROL");

const sacBad = observation("U_A","SAC_LIVE");
sacBad.rows = report(raw.filter(r => r.id !== "R03"),"U_A",base);
const excelBad = copy(sacBad); excelBad.route = "EXCEL_SAC_ADDIN";
assert(same(sacBad.rows,excelBad.rows),"COMMON_MODE_AGREEMENT");
assert(assess(sacBad,"U_A").decision === "HOLD_DATA" &&
       assess(excelBad,"U_A").decision === "HOLD_DATA","INDEPENDENT_ORACLE_CATCHES");
const reordered = observation("U_AB","SAC_LIVE");
reordered.rows.reverse();
setDecision(reordered,"U_AB","PASS_FIXTURE","ORDER_INDEPENDENT");
console.log("A",JSON.stringify(assess(observation("U_A","SAC_LIVE"),"U_A")));
console.log("B",JSON.stringify(assess(observation("U_B","EXCEL_SAC_ADDIN"),"U_B")));
console.log("AB",JSON.stringify(assess(observation("U_AB","SAC_LIVE"),"U_AB")));
console.log("NEGATIVES",JSON.stringify(Object.fromEntries(
  Object.entries(cases).map(([k,v]) => [k,v.decision]))));
console.log("ALL_SYNTHETIC_CONSUMPTION_ASSERTIONS_PASSED");
```

### 5.2 Cách đọc đầu ra mà không vượt quá bằng chứng

Ca A hợp lệ có 4 nhóm, SourceRows=5, missing=extra=changed=0, USD12000/VND1000000 minor. Ca B hợp lệ có 4 nhóm, SourceRows=5, USD2500/VND900000. Ca U_AB hợp lệ có 8 nhóm, SourceRows=10, USD14500/VND1900000.

Đây là kết luận về **mô hình kiểm tra tổng hợp trong bộ nhớ**. Nó không có quan sát về khả năng đăng nhập thật, version client thật, authorization propagation, metadata SAP, refresh thành công hay latency. Các cờ capabilityVerified và identityVerified được nhập như giả định ca thử, không được dùng như bằng chứng runtime do chính hàm tự tạo.

Oracle chỉ nhận các observation theo schema lab đã nêu; nó chưa phải bộ phân tích JSON hoặc kiểm định mọi kiểu đầu vào bất kỳ. Ngày trong fixture là chuỗi ISO hợp lệ đã chốt, không phải dữ liệu ngày tự do cần được suy đoán.

Hàm nhận schema theo thứ tự đã chốt để ví dụ dễ kiểm; không hàm ý thứ tự cột là bắt buộc của mọi giao thức. Kết quả data được so theo group key nên đảo thứ tự dòng không gây sai. Nếu một adapter có thứ tự trường khác nhưng ngữ nghĩa tương đương, cần bước chuẩn hóa schema được định nghĩa rõ trước khi gọi phép kiểm, không thay expected tùy quan sát.

### 5.3 Bốn loại bằng chứng không được thay thế nhau

| Loại bằng chứng | Có thể chứng minh trong bài | Chưa chứng minh |
|---|---|---|
| Tra tài liệu SAP | Đường tiêu thụ được mô tả và điều kiện cần khảo sát | Tenant cụ thể đã đáp ứng |
| Oracle fixture | Số học và cổng phát hiện lỗi cho các ca đã nêu | Query engine, DAC hay network thực thi đúng |
| Quan sát client được phép, nếu có trong dự án thật | Kết quả của đúng lần đọc, người xem và cấu hình đã ghi | Mọi người dùng, mọi biến, mọi kỳ |
| Biên bản owner phê duyệt | Phạm vi đã được cho phép sử dụng theo bằng chứng | Những thuộc tính chưa kiểm hoặc chưa được cấp quyền |

Một model có kết quả số đúng nhưng scope người xem sai phải HOLD. Một kết nối chưa có bằng chứng identity không được PASS chỉ vì tổng trùng một expected nào đó. Cũng không suy diễn rằng oracle đã kiểm bảo mật production vì nó đã bắt ca N1.

## 6. Ma trận thử và chẩn đoán có giới hạn

### 6.1 Các ca phải tách độc lập

Mỗi ca dưới bắt đầu lại từ quan sát hợp lệ tương ứng, không cộng dồn lỗi. Điều này giúp biết cổng nào phát hiện sai khác.

| Ca | Biến đổi so với chuẩn | Tín hiệu nhìn qua tổng | Kết luận của oracle |
|---|---|---|---|
| P1 | U_A, SAC live, đúng hợp đồng | VND1000000/USD12000 | PASS_FIXTURE |
| P2 | U_B, Excel đúng add-in, đúng hợp đồng | VND900000/USD2500 | PASS_FIXTURE |
| P3 | U_AB, đường đúng và đủ scope | VND1900000/USD14500 | PASS_FIXTURE |
| D1 | U_NONE bị từ chối và không có payload | Không áp dụng | PASS_EXPECTED_DENIAL |
| N1 | Nhãn U_A nhưng payload chứa nhóm VN20 | Có thể khác tổng | HOLD_SCOPE |
| N2 | Mốc C16 thay C17 | Có thể vẫn trùng tiền | UNKNOWN_CONTEXT |
| N3 | OData chưa chứng minh hoàn tất phạm vi | Trang đầu có thể hợp lý | UNKNOWN_COVERAGE |
| N4 | U_B mất nhóm P03/USD bằng 0 | Hai tổng không đổi | HOLD_DATA: thiếu 1 nhóm |
| N5 | U_A mất R03 trước tổng hợp | Count nhóm và hai tổng không đổi | HOLD_DATA: sai SourceRows 1 nhóm |
| N6 | Hai nhóm VND của U_A lệch +100/−100 | Grand total không đổi | HOLD_DATA: sai 2 payload |
| N7 | Nhóm P03 đổi ID thành P99 | Tổng và số nhóm không đổi | HOLD_DATA: thiếu 1/thừa 1 khóa |
| N8 | Lặp nhóm P03 bằng 0 | Tổng không đổi | HOLD_DUPLICATE_GROUP |
| N9 | 123,45 USD hiển thị bị dùng thay 12345 minor | Sai scale | HOLD_VALUE |
| N10 | Khai đường ODBC_VIEW cho hợp đồng analytic model | Tiền có thể trùng | HOLD_ROUTE |
| N11 | Capability chưa được xác minh | Không thể kết luận từ số | UNKNOWN_CAPABILITY |
| N12 | Identity chưa được xác minh | Không thể gán expected | UNKNOWN_IDENTITY |
| N13 | U_A đáng lẽ được đọc nhưng bị từ chối | Không có số mới | HOLD_ACCESS |
| N14 | U_NONE trả OK rỗng thay vì từ chối | Có vẻ an toàn nếu chỉ nhìn 0 | HOLD_ACCESS |
| N15 | Cùng label nhưng technical model khác | Có thể trùng tiền | UNKNOWN_CONTEXT |
| N16 | Không ghi currency role hiệu lực | Có thể trùng ở mẫu này | UNKNOWN_CONTEXT |

PASS_EXPECTED_DENIAL chỉ xác nhận một ca âm theo hợp đồng lab; không phải PASS dữ liệu cho model. UNKNOWN là một kết luận hữu ích khi phần quan sát bắt buộc chưa đủ, không phải lý do tự điền dữ kiện.

### 6.2 Bảng rỗng có ít nhất bốn cách hiểu

**Trường hợp A: thành công và thực sự không có dữ liệu trong scope.** U_A, tháng 10/2026, model đúng, quyền đúng, query hoàn tất, không có fact thuộc kỳ theo expected độc lập. Có thể PASS cho tập rỗng của ca đó. Không kết luận model luôn rỗng.

**Trường hợp B: không có quyền truy cập model.** Hợp đồng U_NONE chờ từ chối. Nếu client chỉ hiện một bảng trắng mà không có trạng thái hoặc bằng chứng đủ, chưa thể gọi là expected denial.

**Trường hợp C: query lỗi nhưng dữ liệu cũ vẫn nằm trên sheet.** Số đang nhìn không thuộc lần refresh vừa thất bại. Ghi lỗi và thời điểm quan sát, không lấy chúng làm kết quả mới.

**Trường hợp D: filter/variable vô tình loại hết dòng.** Đó có thể là query hợp lệ nhưng khác yêu cầu. Nếu kỳ hoặc role không khớp manifest, kết luận context chưa đạt trước khi đánh giá số tiền.

Không sửa bằng cách bỏ filter quyền, thay identity, dùng account rộng hơn hay mở raw view. Cách đúng là giữ hồ sơ và nhờ owner xác minh đúng phần thiếu trong phạm vi đã được giao.

### 6.3 Phân loại lỗi để giao đúng người

| Hiện tượng | Phần đã biết | Chưa được phép suy ra | Bằng chứng cần bổ sung |
|---|---|---|---|
| Không thấy model trong danh sách | Một thao tác tìm chưa tìm được | Model không tồn tại hoặc không được hỗ trợ | Technical ID, space, version, quyền discover và loại connection |
| Đăng nhập được nhưng đọc lỗi | Phiên kết nối chưa đủ để đọc dữ liệu | Lỗi chắc chắn ở model hoặc chắc chắn ở mạng | Thời điểm, mã lỗi đã làm sạch, danh tính và request context được phép |
| U_A nhìn nhiều nhóm hơn dự kiến | Quan sát không phù hợp hợp đồng | Cơ chế nào gây lỗi gốc | Scope từng nhóm, model/connection/version, owner quyền xác minh |
| Tổng đúng, SourceRows sai | Tiền có thể đã che mất/lặp dòng | Có thể nghiệm thu vì tiền khớp | Kiểm đóng góp ở grain nguồn hoặc bằng chứng count phù hợp được phép |
| Excel khác SAC nhưng cùng persona | Hai kết quả đang khác | Excel tính sai hoặc SAC sai | Cut, biến/filter, định dạng, source binding và coverage hai phía |
| Chậm hoặc timeout | Lượt thử chưa hoàn tất đúng yêu cầu | Cần tăng quyền hoặc chạy thêm tải | Giới hạn đã duyệt, log correlation không nhạy cảm và owner vận hành |
| Nhãn khác, ID/số đo giống | Có khác biệt trình bày | Dữ liệu nghiệp vụ đã đổi | Ngôn ngữ, text mapping và raw ID được phép quan sát |

Lỗi phải được mô tả bằng điều quan sát được: “U_A nhận nhóm VN20 trong payload tổng hợp của ca giả định N1”, không tự khẳng định “DAC hỏng”. Trong dự án thật, nếu có dữ liệu ngoài scope được phép xuất hiện, không phát tán hoặc tiếp tục khai thác; giữ đúng lượng bằng chứng cần thiết theo quy trình và chuyển owner bảo mật/dữ liệu.

## 7. Sản phẩm mẫu: hồ sơ bàn giao CONSUME_10

### 7.1 Chuỗi từ đầu vào đến quyết định

Nhóm cần bàn giao bảng tháng 11. Đầu tiên, họ chốt fixture C17 và expected riêng cho U_A/U_B/U_AB. Họ chọn SAC live làm đường chính, Excel add-in làm đối chứng khi có điều kiện, đồng thời ghi rõ không thay bằng exposed view qua ODBC.

Ở vòng mô phỏng đầu, U_A có 4 nhóm đúng tiền nhưng SourceRows=4 vì R03 đã bị bỏ trước tổng hợp. Hai client nhận cùng bảng sai nên so client với client vẫn “khớp”. So mỗi bên với expected độc lập phát hiện SourceRows tại VN10/VND/P01 phải là 2 chứ không phải 1; hồ sơ giữ HOLD.

Ở vòng mô phỏng sau, dữ liệu mô phỏng được tái lập đúng fixture, 4 nhóm/5 SourceRows và từng payload khớp. Hồ sơ chỉ ghi PASS_FIXTURE cho bộ kiểm; không viết rằng đã chỉnh sửa hay chạy hệ thống SAP. Muốn bàn giao sử dụng runtime còn cần owner xác nhận connection, version, identity, coverage và kết quả quan sát thật của đúng persona.

### 7.2 Quyết định thiết kế có lý do

| Quyết định | Vì sao chọn | Sai sót tránh được |
|---|---|---|
| Chốt model technical ID và runtime definition | Label có thể trùng và draft có thể khác runtime | So nhầm model rồi điều chỉnh expected |
| Giữ Company/Currency/Product trong grain kiểm | Đây là khóa nhóm của sản phẩm, currency là đơn vị chứ không chỉ nhãn | Trộn tiền hoặc mất bucket dù grand total đúng |
| Có SourceRows kiểm soát và expected độc lập | Dòng 0 có thể không để lại dấu ở SUM | Hai client cùng bỏ R03 mà vẫn được PASS |
| Persona có expected riêng | Quyền là một phần của nghĩa kết quả | Lấy số toàn bộ U_AB làm chuẩn cho U_A |
| Tách PASS fixture khỏi PASS runtime | Oracle không tạo được bằng chứng SAP | Biên bản mô phỏng bị dùng như xác nhận đã tích hợp |

### 7.3 Phiếu kết luận mẫu

```text
Evidence ID: SYN_CONSUME_10_UA_C17
Evidence type: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Object: SALES_LAB / AM_CONSUME_10
Definition: R7 (nhãn lab, không phải version tenant đã quan sát)
Data cut: C17
Audience contract: U_A / VN10 only
Period: [2026-11-01, 2026-12-01)
Ledger / currency role: 0L / DOC
Output grain: Company + Currency + Product
Required controls: NetMinor + SourceRows
Expected: 4 groups; 5 source rows
Expected money: VND 1000000; USD 12000 minor
Comparison: missing 0; extra 0; changed 0; duplicate group 0
Scope: no VN20 group in candidate
Fixture decision: PASS_FIXTURE
Actual SAP connection / identity / refresh / coverage: NOT_EXECUTED
Operational release: HOLD until authorized runtime evidence exists
Owner to review: chủ model, chủ quyền dữ liệu, chủ báo cáo
```

Phiếu lỗi trước đó không bị ghi đè. Nếu có sửa lỗi, tạo hồ sơ mới liên kết tới mã cũ và ghi rõ đã thay đổi điều gì, expected có còn thuộc cùng manifest hay không. Không đổi nhãn C16 thành C17 hoặc sửa mốc thời gian để hợp thức hóa một số liệu đang cũ.

### 7.4 Những nhánh phải giữ HOLD hoặc UNKNOWN

- Chưa xác minh identity có hiệu lực: UNKNOWN_IDENTITY, không chọn expected theo tên người bấm.
- Client hoặc feature chưa được xác nhận: UNKNOWN_CAPABILITY, không chuyển sang đường đọc khác ngoài hợp đồng.
- Nguồn hoặc dữ liệu consumer đổi giữa hai lần đọc: lập cut/expected mới hoặc nêu chưa so được; không kết luận client sai.
- Thiếu một trang hoặc chưa biết top-N: UNKNOWN_COVERAGE dù tổng trang hiện tại trông hợp lý.
- Model chỉ có SUM, không có count/chi tiết kiểm soát được phép: chưa chứng minh hiện diện dòng 0; ghi giới hạn thay vì mở thêm dữ liệu trái quyền.
- Có dấu hiệu dữ liệu ngoài phạm vi persona: HOLD_SCOPE, ngừng dùng/phân phối bằng chứng vượt scope và chuyển owner.
- Chưa có môi trường runtime được cho phép: hoàn tất bài bằng fixture và thiết kế kiểm, không tự tạo connection hay deploy.

### 7.5 Tiêu chí nghiệm thu nối khép kín sản phẩm mẫu

Đầu vào là bảng 12 chứng từ, manifest C17/R7, ba expected theo persona và quan sát mô phỏng ở mục 5. Sản phẩm giao nhận gồm ma trận capability, bảng so nhóm, biên bản lỗi ban đầu và phiếu PASS_FIXTURE ở mục 7.3; không chỉ giao một ảnh tổng tiền. Bảng sau khóa kết luận vào dữ kiện có thể tính lại, không tự xác nhận tenant.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| U_A, tháng 11/0L/DOC, C17/R7 và đủ context giả định | So từng group key và hai measure với expected U_A | 4 nhóm, 5 SourceRows, VND1000000/USD12000 minor; PASS_FIXTURE, runtime chưa chạy |
| U_B và U_AB dùng cùng manifest nhưng quyền khác | Tính mỗi expected từ đúng company rồi so riêng | U_B có 4 nhóm/5 fact và VND900000/USD2500; U_AB có 8 nhóm/10 fact và VND1900000/USD14500, không dùng expected toàn bộ cho U_B |
| SAC và Excel cùng bỏ R03 trước tổng hợp | So từng client với expected, không chỉ so hai client | Cả hai có 4 nhóm/4 SourceRows và tiền đúng nhưng sai một payload count; HOLD_DATA cho mỗi bên |
| U_B thiếu nhóm P03/USD hoặc nhóm 0 đổi Product sang P99 | So khóa hai phía và multiplicity trước tổng | Thiếu 1 nhóm, hoặc thiếu 1/thừa 1 khóa; HOLD_DATA dù tiền không đổi, không đổi chuẩn để bỏ qua |
| U_NONE phải bị từ chối; U_A tháng 10 thật sự rỗng theo fixture | So status và context trước khi diễn giải payload | DENIED đúng ca là PASS_EXPECTED_DENIAL; U_A OK/0 nhóm đúng kỳ là PASS_FIXTURE rỗng, hai nghĩa không bị gộp |
| Capability/identity/cut hoặc coverage chưa có bằng chứng phù hợp | Áp cổng trước khi so số liệu và ghi người bổ sung | Giữ UNKNOWN tương ứng và HOLD sử dụng runtime; không đổi identity, quyền, đường dùng hay nhãn cut để ép đạt |

**Ngoại lệ và bàn giao:** Nếu biến/cut thay đổi trong lượt thử, giữ hồ sơ cũ và lập expected mới sau khi owner xác nhận; không trộn hai lần đọc thành một ca. Khi chỉ có bộ dữ liệu tổng hợp, bộ sản phẩm dừng ở PASS_FIXTURE/HOLD_DATA theo các ca trên. Quyền phát hành thực tế còn HOLD cho tới khi có bằng chứng được phép của đúng connection, người xem, cấu hình và tập kết quả; việc đóng cổng không phải một thao tác đổi quyền trong bài.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả | Cách sửa trong hồ sơ |
|---|---|---|
| Đánh dấu đạt khi connection test thành công | Chưa biết có đọc đúng model hay không | Chia cổng connection, discovery, query, data và audience |
| Dùng tên business để nhận diện model | Có thể chọn nhầm bản hoặc space | Giữ technical ID và phiên bản có bằng chứng |
| So preview của modeler với U_A | Phạm vi khác nhưng bị coi là lỗi số | Dùng expected U_A và kiểm đúng consumer boundary |
| Coi Excel mở CSV là thử live | Không kiểm đường kết nối hoặc refresh | Nêu đúng loại artifact và không gán nhãn live |
| Bỏ Currency khỏi bảng để có một grand total | Trộn đơn vị và làm số không còn nghĩa | So riêng từng currency/role trước mọi quy đổi được duyệt |
| Lấy số hiển thị đã làm tròn làm raw | USD12345 minor bị hiểu thành 123,45 hoặc ngược lại | Giữ scale và giá trị chuẩn độc lập với locale |
| Bật zero suppression trong ca bảo toàn | Mất nhóm R10 mà tổng không đổi | Ghi setting; chạy ca kiểm không suppression trong môi trường được phép |
| Chỉ so SUM, không kiểm SourceRows | Bỏ R03 vẫn cùng tổng và count nhóm | Dùng số đo kiểm soát hoặc bằng chứng grain nguồn được phép |
| Hai client bằng nhau nên nhận đúng | Hai bên cùng sai filter/common-mode | So từng bên với expected độc lập |
| Đọc trang đầu rồi dừng | Thiếu nhóm nhưng chưa biết coverage | Ghi incomplete và xử lý theo capability/documentation |
| Tự mở thêm quyền khi đọc lỗi | Thay đổi phạm vi và che nguyên nhân | Chuyển owner, không bỏ kiểm soát để vượt cổng |
| Biên bản ghi PASS không nói giới hạn | Người sau hiểu là đã chạy SAP thật | Ghi fixture/runtime/đường/persona/cut riêng |

Một bài học kiểm chứng tốt không cần biến mọi lỗi thành thao tác khắc phục trực tiếp. Việc biết dừng ở đúng cổng, chỉ ra phần chưa biết và giao đúng người chịu trách nhiệm là một kết quả hoàn chỉnh.

## Bài thực hành

Các bài độc lập. Chỉ tính trên fixture hoặc dùng JavaScript trong bộ nhớ. Không đăng nhập, không gửi request, không thay vai trò, không tạo client OAuth và không xuất dữ liệu thật.

### Bài 1. Chọn đúng đường cho đúng đối tượng

**Đầu vào:** Nhóm có AM_CONSUME_10, một exposed view nguồn có tên gần giống, một workbook CSV và một connection SAC live đã được owner phê duyệt. Một người đề xuất đọc view qua ODBC để nhận rằng analytic model đã được kiểm.

**Yêu cầu đầu ra:** Chọn đường kiểm chính và ghi lý do. Phân loại phần bằng chứng của ODBC/CSV thành phép kiểm nào khác; liệt kê ba thông tin phải có trước khi so kết quả với preview.

### Bài 2. Tính expected riêng theo persona

**Đầu vào:** Bảng 12 dòng, phạm vi tháng 11/0L/DOC và U_A/U_B/U_AB. Không dùng kết quả log có sẵn của oracle.

**Yêu cầu đầu ra:** Với mỗi persona, tính số fact, số nhóm và tổng riêng VND/USD minor. Chỉ ra hai dòng ngoài scope và giải thích vì sao R01/R06 không phải bản sao.

### Bài 3. Hai lỗi bằng 0 và một lỗi bù tổng

**Đầu vào:** Ba ca độc lập. Z1 bỏ R03 trước tổng hợp của U_A. Z2 bỏ nhóm P03/USD khỏi bảng U_B. X tăng nhóm U_A/VND/P01 thêm 100 và giảm nhóm U_A/VND/P02 đi 100.

**Yêu cầu đầu ra:** Với mỗi ca, báo số nhóm, SourceRows, các tổng tiền và loại sai khác. Nêu cổng nào phát hiện được khi tổng tiền không đổi, không cộng dồn ba lỗi.

### Bài 4. Đọc bảng rỗng đúng nghĩa

**Đầu vào:** A là U_NONE nhận DENIED, không payload; B là U_NONE nhận OK với bảng rỗng; C là U_A, tháng 10, đúng model/identity và query hoàn tất, bảng rỗng; D là U_A bị DENIED ở tháng 11.

**Yêu cầu đầu ra:** Viết kết luận riêng cho A–D. Nêu vì sao không thể dùng một số “0” để đại diện cả bốn; không đề nghị đổi tài khoản hay bỏ filter quyền.

### Bài 5. Lập hồ sơ capability và coverage

**Đầu vào:** Một client OData hiển thị 4 nhóm đầu nhưng chưa có bằng chứng phạm vi đã hoàn tất. Người kiểm chưa xác minh currency role hiệu lực. Một người khác nói rằng vì có OAuth và HTTP thành công thì đủ để nghiệm thu.

**Yêu cầu đầu ra:** Nêu các cổng chưa đạt, thứ tự làm rõ và dữ kiện tối thiểu owner cần xác nhận. Không viết request thật, không tạo endpoint hay đưa token vào hồ sơ.

### Bài 6. Hai client cùng một lỗi

**Đầu vào:** SAC và Excel đều có 4 nhóm, VND1000000/USD12000 cho U_A. SourceRows đều là 4; cả hai cùng bỏ R03. Metadata tổng hợp giả định đều khớp C17/R7. Không có kết quả chạy SAP thật.

**Yêu cầu đầu ra:** Viết một biên bản không quá tám dòng, tách agreement, data correctness, capability/identity giả định và runtime. Nêu điều kiện đánh giá lại, không tuyên bố đã sửa hoặc chạy tenant.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** Chọn SAC live đã được phê duyệt, xác minh đúng space/technical model/runtime và hợp đồng query. ODBC view là phép đọc relational/nguồn với hợp đồng riêng, không thay kiểm semantic model. CSV là bằng chứng tĩnh tại thời điểm xuất, không là live refresh. Ba thông tin bắt buộc có thể chọn: đúng technical ID/runtime; cùng data cut và filter/biến; cùng audience và scope. Capability và quyền vẫn phải có bằng chứng phù hợp.

**Bài 2.** U_A: 5 fact, 4 nhóm, VND1000000/USD12000. U_B: 5 fact, 4 nhóm, VND900000/USD2500. U_AB: 10 fact, 8 nhóm, VND1900000/USD14500 minor. R11 ngoài tháng 11; R12 ngoài ledger 0L. R01/R06 khác company trong khóa đầy đủ, vì vậy cùng document/item không khiến chúng trùng.

**Bài 3.** Z1: 4 nhóm, SourceRows4, VND1000000/USD12000; một payload SourceRows sai ở VN10/VND/P01, tiền vẫn đúng. Z2: 3 nhóm, SourceRows4, VND900000/USD2500; thiếu khóa VN20/USD/P03. X: 4 nhóm, SourceRows5, hai tổng của U_A không đổi; hai payload NetMinor sai. Cả ba HOLD_DATA. So group key và từng measure bắt lỗi; chỉ SUM không đủ.

**Bài 4.** A: PASS_EXPECTED_DENIAL theo ca âm của lab, không phải PASS dữ liệu. B: HOLD_ACCESS vì OK rỗng không đáp ứng hợp đồng từ chối. C: PASS_FIXTURE cho tập rỗng tháng 10 nếu các tiền điều kiện đúng; không suy ra tháng khác rỗng. D: HOLD_ACCESS vì người được phép chưa nhận được kết quả bắt buộc. Một số 0 không biểu đạt trạng thái truy vấn, quyền hoặc kỳ.

**Bài 5.** Chưa đạt context do thiếu role và chưa đủ coverage. HTTP/OAuth thành công không chứng minh đúng asset, grain, biến hoặc toàn bộ phạm vi. Làm rõ đúng object/model/identity và capability hợp đồng trước; xác nhận role/kỳ/cut; sau đó xác minh hoàn tất kết quả theo cơ chế client được hỗ trợ. Cho tới lúc đó giữ UNKNOWN, không tính bốn nhóm đầu là tổng sản phẩm. Owner cần technical ID/runtime, identity/audience đã được phép, bộ biến/filter/bộ trường, bằng chứng hoàn tất và expected cùng phạm vi. Không cần ghi bí mật.

**Bài 6.** Ví dụ: “CONSUME_10, U_A/C17/R7, dữ liệu tổng hợp. SAC và Excel đồng ý với nhau. Cả hai sai SourceRows: 4 thay vì 5, VN10/VND/P01 là 1 thay vì 2. VND1000000/USD12000 khớp nhưng chưa bảo toàn đóng góp. Data correctness: HOLD_DATA. Capability/identity chỉ là giả định fixture. SAP runtime: NOT_EXECUTED. Kiểm lại từng client với expected độc lập sau khi R03 được giữ đúng trong bộ dữ liệu mô phỏng; không đổi lịch sử ca lỗi.”

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở gợi ý; đây là kiểm khái niệm, không yêu cầu chạy client hoặc đăng nhập.

1. Vì sao capability được SAP mô tả là supported chưa đủ để ghi VERIFIED cho một observation cụ thể?
2. Khi cùng currency và tiền khớp, bỏ dimension Product khỏi truy vấn có còn đang so cùng sản phẩm không? Phân biệt grain kết quả với format trình bày.
3. Nhãn business model không đổi và draft vừa được lưu. Có thể khẳng định consumer đã dùng logic mới không; cần nối bằng chứng nào?
4. Một workbook vẫn hiện số sau refresh bị lỗi. Các ô đó chứng minh điều gì và không chứng minh điều gì về lần thử vừa xảy ra?
5. Có thể đọc được model nhưng không có bằng chứng identity hiệu lực. Vì sao không được chọn expected bằng cách tìm persona có tổng trùng kết quả?
6. PASS_EXPECTED_DENIAL có chứng nhận tính đúng của NetMinor hay DAC production không? Điều gì khiến nhãn này chỉ có nghĩa trong ca đã định?
7. Nếu SourceRows không được công bố và không được phép xem grain nguồn, có được thêm document key hoặc nới quyền để hoàn tất phép kiểm dòng 0 không? Hồ sơ phải kết luận thế nào?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Supported mô tả khả năng theo tài liệu và điều kiện sản phẩm; VERIFIED cần bằng chứng của đúng release, đường dùng, tính năng, cấu hình và lần quan sát. Cờ nhập trong oracle chỉ là giả định để kiểm logic, không phải chứng nhận môi trường.

**Câu 2.** Không nếu hợp đồng vẫn là Company/Currency/Product. Bỏ Product có thể gom các bucket hợp lệ thành grain khác, dù tổng currency giữ nguyên. Cell format chỉ thay cách hiển thị một giá trị; thay bộ dimension có thể đổi tập khóa và nghĩa số đo. Muốn so grain mới phải có hợp đồng/expected mới.

**Câu 3.** Không. Cần technical ID/space, định nghĩa đã duyệt, runtime tương ứng và lần đọc consumer được gắn với cấu hình có hiệu lực. Save design-time không tự tạo bằng chứng logic đó đã được deploy; cũng không tự deploy chỉ để làm phép kiểm đạt.

**Câu 4.** Chúng có thể là kết quả cũ còn lưu trên sheet. Nếu không có bằng chứng hoàn tất của refresh vừa xảy ra, không gán số đó cho cut hoặc attempt mới. Hồ sơ giữ trạng thái lỗi và phạm vi quan sát, chuyển owner xác minh theo quy trình, không suy từ số còn hiển thị thành PASS.

**Câu 5.** Expected phải được quyết định từ identity/scope đã xác nhận trước so số. Chọn persona theo tổng là suy ngược từ chính candidate và có thể hợp thức hóa sai audience, nhất là khi hai phạm vi tình cờ cùng tiền. Giữ UNKNOWN_IDENTITY cho tới khi owner cung cấp bằng chứng phù hợp; không thử tài khoản khác.

**Câu 6.** Không. Nó chỉ nói quan sát DENIED không payload khớp một hợp đồng ca âm đã ghi, sau các cổng context/capability/identity giả định của lab. Không có kết quả số để nghiệm thu, không có truy cập SAP thật và không chứng minh mọi người dùng hay cơ chế DAC production.

**Câu 7.** Không. Dùng nguồn bằng chứng kiểm soát khác chỉ khi đã được phép; nếu không có, ghi rõ hiện diện từng đóng góp/dòng 0 chưa được chứng minh và giữ HOLD cho điều kiện bắt buộc đó. Tính đủ bài không cho phép mở thêm dữ liệu hoặc lách protection.

</details>

## Checklist nghiệm thu

- [ ] Đã phân biệt analytic model, view nguồn và tệp xuất; không đổi đối tượng giữa chừng.
- [ ] Đường tiêu thụ và tính năng cần dùng có tài liệu, phiên bản và bằng chứng phù hợp.
- [ ] Technical ID, space, runtime definition và data cut được liên kết với đúng lần quan sát.
- [ ] Persona, quyền đọc model và phạm vi dòng được owner xác nhận, không dùng account khác để né lỗi.
- [ ] Filter, biến, currency role, ngôn ngữ và ngày tham chiếu có giá trị hiệu lực rõ.
- [ ] Grain Company/Currency/Product và nghĩa NetMinor/SourceRows được giữ nhất quán.
- [ ] Expected được tính độc lập; không lấy kết quả client A làm chuẩn duy nhất cho B.
- [ ] Có kiểm khóa nhóm, multiplicity, payload, dòng bằng 0, dấu và từng currency.
- [ ] Coverage không bị trang đầu, top-N, zero suppression hay lỗi refresh cũ che lấp.
- [ ] Phân biệt expected denial, truy vấn thành công rỗng và lỗi truy cập ngoài dự kiến.
- [ ] Bằng chứng chỉ chứa dữ liệu được phép, đúng audience và chính sách export/lưu giữ.
- [ ] Kết luận nêu rõ fixture hay runtime, scope đã kiểm và phần còn HOLD/UNKNOWN.

## Giới hạn và điều cần nhớ

Bài này hoàn tất khi người học có thể chọn đúng đường tiêu thụ, tự lập expected theo persona và viết một kết luận không vượt bằng chứng. Một bảng đúng số không tự chứng minh quyền đúng; một quyền đúng không chứng minh số đúng; hai client đồng ý không thay được chuẩn độc lập.

Trong bài đã thực hiện các phép tính và kiểm thử trên dữ liệu tổng hợp trong bộ nhớ. **Chưa thực hiện bất kỳ đăng nhập, kết nối, query, cấu hình, deploy hay kiểm tra phân quyền nào trên SAP thật.** Các phần mô tả runtime là kế hoạch cần được xác nhận và cho phép riêng trước khi áp dụng vào môi trường cụ thể.

## Tài liệu tham khảo

Nguồn SAP chính thức được mở hoặc đối chiếu qua kết quả tìm kiếm chính thức ngày **17/12/2026**. Tài liệu cloud, add-in và capability có thể thay đổi; khi áp dụng, kiểm lại release, nền tảng client, loại connection, đối tượng và quyền của môi trường đang dùng. CONSUME_10, schema, persona, số liệu, oracle và nhãn quyết định là thiết kế của bài, không phải dữ liệu hay API do SAP cung cấp.

1. [Exposing Data For Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/exposing-data-for-consumption-40ec77e.md): ma trận đối tượng/đường dùng và trạng thái deprecated của Analytical Dataset.
2. [Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/r/43509d67b8b84e66a30851e832f66911/cloud/en-US/a2c5486c03174620be9de3c8c769ce54.html): vai trò tiêu thụ và phạm vi đọc.
3. [Live Data Connections to SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ad4281e2875949f0b4d45d1072ff4c38.html?locale=en-US): cấu hình kết nối và tham chiếu hạn chế live; bài không thực hiện cấu hình.
4. [Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/r/43509d67b8b84e66a30851e832f66911/cloud/en-US/ef6e226fc32e48a5b3655fdb1102c0d5.html): tiêu thụ analytic model bằng đúng SAP add-in.
5. [System Requirements and Technical Prerequisites](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD_OFFICE/2b73edbc8f8f4189a36bc7a2e038185c/ddbdfe77a32c424ba4bc98704e9ba3f3.html): điều kiện nền tảng/client cần kiểm.
6. [Consuming Data via the OData API](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/7a453609c8694b029493e7d87e0de60a.html): analytical/relational, biến, query options và coverage.
7. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách design-time khỏi runtime.
8. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): filter/variable, totals, zero suppression và export protection.
9. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): giới hạn và đường áp dụng bảo vệ theo dòng.
