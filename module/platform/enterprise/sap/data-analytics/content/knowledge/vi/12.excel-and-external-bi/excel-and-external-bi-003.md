# Thiết lập kết nối thử với tài khoản người xem báo cáo

> **Trọng tâm bài học:** Kết nối thử phải chứng minh người xem đọc đúng đối tượng, đúng tập chứng từ được phép và đúng số liệu, chứ không chỉ hiện thông báo kết nối thành công. **Nguyên tắc cốt lõi:** Chốt danh tính thực thi, phạm vi và kỳ vọng độc lập cho từng lượt; một báo cáo chạy được bằng tài khoản người thiết kế chưa phải bằng chứng cho tài khoản người xem.

## Mục tiêu học tập

Sau bài này, bạn có thể chuẩn bị một lượt kết nối thử có phạm vi nhỏ, thực hiện theo cấu hình đã được cấp và ghi bằng chứng đủ để người khác đối chiếu:

- Chốt nguồn, đối tượng, chế độ kết nối, danh tính và mốc dữ liệu trước khi mở công cụ BI.
- Thiết lập thử trên máy cá nhân được phép mà không dùng tài khoản quản trị hoặc ghi thông tin bí mật vào tài liệu.
- So tập khóa dòng, số chứng từ và số tiền theo tiền tệ dưới hai phạm vi người xem đã được phê duyệt.
- Phân biệt lỗi kết nối, xác thực, quyền đối tượng, giới hạn dòng và lỗi số liệu.
- Nêu rõ phần đã kiểm tại Desktop, phần chưa kiểm tại dịch vụ và điều kiện cần có trước khi bàn giao.

## 1. Phạm vi bài học và điều kiện an toàn

Trong chuỗi SAP Data Analytics, kết quả cuối cùng có thể được tiêu thụ qua Excel hoặc công cụ BI ngoài SAP. Trước khi thiết kế nhiều trang báo cáo, cần xác minh một câu hỏi hẹp: **tài khoản sẽ xem báo cáo có đọc được đúng phần dữ liệu của mình qua đường kết nối được hỗ trợ hay không?**

Bài này chọn một đường minh họa cụ thể: Power BI Desktop trên Windows, connector SAP HANA database, DirectQuery và một calculation view học tập đã được người phụ trách chuẩn bị. Việc chọn đường này giúp tách rõ truy vấn đang gửi tới HANA với dữ liệu đã nhập vào tệp. Đây không phải khuyến nghị thay giao diện nghiệp vụ SAP bằng truy vấn cơ sở dữ liệu trong mọi dự án.

Excel được dùng làm nhánh so sánh về bản sao dữ liệu và refresh, không coi Excel Power Query là DirectQuery. Phạm vi xác minh hiện tại là một máy thử và một nguồn sandbox được cấp sẵn. Không tạo gateway, không chỉnh SSO, không tạo role, không deploy view, không publish hoặc chia sẻ báo cáo trong bài thực hành này.

**Toàn bộ tên đối tượng, bí danh người dùng, chứng từ và số tiền bên dưới là giả lập.** Chúng không xác định tenant, máy chủ hoặc tài khoản thật. Khi không có sandbox được phê duyệt, chỉ làm phần thiết kế lượt thử và tính số kỳ vọng từ fixture. Không thay các giá trị giả bằng địa chỉ hệ thống sản xuất để tự thử kết nối.

Không thực hiện các thao tác sau:

- Xin hoặc dùng mật khẩu của đồng nghiệp, đưa mật khẩu vào chat, mã M, ảnh chụp hoặc phiếu kết quả.
- Tự cấp thêm quyền, đổi thiết lập bảo vệ calculation view, dùng người quản trị để làm cho kết quả hết lỗi.
- Thử nhiều tên đối tượng, tên tài khoản hoặc cổng để tìm đường truy cập ngoài phạm vi được cấp.
- Tắt mã hóa hoặc bỏ qua kiểm tra chứng chỉ chỉ để vượt qua lỗi kết nối.
- Xuất thêm dữ liệu ngoài bộ thử tối thiểu, kể cả khi tài khoản đang nhìn thấy nhiều hơn dự kiến.

Một phép kiểm đọc vẫn có thể đưa dữ liệu về máy người chạy. Vì vậy quyền đọc ở nguồn, quyền lưu tệp thử và quyền chia sẻ tệp là ba điều phải được xác nhận riêng.

## 2. Chốt hợp đồng kết nối trước khi thao tác

### 2.1. Bốn lớp danh tính và quyền khác nhau

Tên hiển thị trên cửa sổ Power BI không đủ xác định người mà HANA đang áp dụng quyền. Với lượt thử, lập bảng sau trước, rồi điền bằng chứng quan sát sau khi chạy:

| Lớp | Câu hỏi cần trả lời | Bằng chứng phù hợp với lượt thử |
|---|---|---|
| Người đang sử dụng máy | Ai thực hiện thao tác và được phép thử phạm vi nào? | Bí danh người kiểm thử và mã phê duyệt của lượt thử |
| Danh tính kết nối tại Desktop | Connector dùng tài khoản cơ sở dữ liệu hay cơ chế Windows đã được cấu hình? | Loại xác thực, bí danh đã được xác nhận và cấu hình nguồn được chọn; không lưu secret |
| Danh tính thực thi tại nguồn | Phiên đọc dữ liệu được HANA nhận là ai? | Xác nhận hoặc bản ghi đã lược bỏ dữ liệu nhạy cảm do người quản trị nguồn cung cấp, liên hệ được với lượt thử |
| Danh tính khi xem trên dịch vụ | Người xem có được chuyển tiếp danh tính tới nguồn hay truy vấn dùng credential cố định? | Thiết kế đường dịch vụ và bằng chứng kiểm thử riêng; chưa có thì ghi chưa xác minh |

Bảng này là mẫu kiểm thử do bài học quy định. Không yêu cầu viewer có quyền đọc bảng quản trị hay toàn bộ nhật ký HANA. Nếu cần bằng chứng phía nguồn, người được phân công quản trị cung cấp phần cần thiết qua kênh đã được duyệt.

SAP phân biệt quyền ở cấp đối tượng với giới hạn dòng bằng analytic privileges. Có quyền đọc một view không có nghĩa mọi người đọc cùng tập dòng. Bài học chỉ **kiểm chứng** cấu hình đã có, không hướng dẫn tạo hoặc thay quyền. Xem [SAP Help: Authorizations for Calculation Views](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/authorizations-for-calculation-views) và [SAP Learning: Defining Analytic Privileges](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/defining-analytic-privileges_a481fe68-1d01-4eec-bcb9-27e2c1c48724).

### 2.2. Không lấy bộ lọc báo cáo làm ma trận quyền

Trong fixture, VIEW_N chỉ được xem công ty C100, VIEW_S chỉ được xem C200. Đây là ma trận đã được chủ dữ liệu phê duyệt cho sandbox, không phải công thức suy ra từ tên người dùng.

Ngày, trạng thái và tiền tệ là điều kiện của câu hỏi báo cáo. Công ty được phép đọc là điều kiện của phạm vi truy cập. Hai lớp có thể cùng ảnh hưởng kết quả nhưng phải ghi riêng:

- VIEW_N chọn tháng 11 vẫn không được nhìn thấy C200.
- VIEW_N chọn một khoảng không có giao dịch có thể nhận kết quả không có dòng; điều đó chưa chứng minh mất quyền.
- Xóa bộ lọc công ty trong báo cáo không được làm xuất hiện công ty ngoài phạm vi người xem.
- Không nhìn thấy C200 trên một trang có filter C100 chưa chứng minh giới hạn dòng ở nguồn đã được thực thi.

Ca kiểm cuối chỉ được làm trên trang thử đã duyệt, đối tượng và hai phạm vi giả lập đã ghi trong kế hoạch. Không dùng nó để dò các công ty thật hoặc đối tượng không được cấp.

### 2.3. Một mục tiêu nghiệm thu nhỏ và rõ

Mục tiêu của lượt T01 là: dưới VIEW_N, đọc tháng ghi sổ 11/2026 của fixture S1 trên view học tập, chỉ lấy POSTED, giữ đủ năm khóa dòng C100, và trả hai tổng 1.150 EUR cùng 80 USD. Không thực hiện chuyển đổi tiền tệ.

Mục tiêu không bao gồm:

- Chứng minh toàn bộ mô hình doanh thu đúng.
- Chứng minh tính đúng của một extractor CDS, quy trình BW hoặc mô hình Datasphere chưa được đưa vào lượt thử.
- Chứng minh lịch refresh hay đường SSO của Power BI service.
- Chứng minh dữ liệu thật đủ hoặc sạch chỉ từ fixture nhỏ.

Giới hạn này giúp báo cáo kết quả vừa đủ mạnh cho quyết định tiếp theo: có thể bắt đầu thiết kế báo cáo thử trên đúng đường Desktop, hay phải dừng để xử lý cấu hình/dữ liệu.

## 3. Phiếu chuẩn bị và điểm dừng trước kết nối

### 3.1. Phiếu kết nối không chứa secret

Các giá trị tên giả dưới đây chỉ là nhãn thiết kế. Người học không thể dùng chúng để kết nối. Khi thực hành trên sandbox có thật, người phụ trách thay bằng cấu hình được cấp trong công cụ bảo mật phù hợp, không ghi mật khẩu vào phiếu.

```text
RUN_ID: T01-DESKTOP-VIEW_N
DATA_SNAPSHOT: S1, bộ fixture cố định trong bài
SOURCE_PRODUCT: HANA sandbox đã được xác nhận tương thích
SOURCE_ENDPOINT_REF: hồ sơ endpoint do IT cấp, không chép credential
SOURCE_OBJECT_ALIAS: CV_VIEWER_TRIAL
SOURCE_OBJECT_VERSION: LAB_V1
CONSUMER: Power BI Desktop, ghi build thực tế khi chạy
CONNECTOR: SAP HANA database
STORAGE_MODE: DirectQuery
HANA_SOURCE_INTERPRETATION: multidimensional, đã chốt trước khi tạo kết nối
AUTHENTICATION: Database, theo cấu hình được cấp cho lượt Desktop này
EXPECTED_SOURCE_IDENTITY: VIEW_N
EXPECTED_COMPANY_SCOPE: C100
DATE_FROM: 2026-11-01, bao gồm
DATE_TO_EXCLUSIVE: 2026-12-01, không bao gồm
DOCUMENT_STATE: POSTED
CURRENCY_POLICY: giữ EUR và USD riêng; không quy đổi
PERMITTED_ACTIONS: đọc view thử, lưu hồ sơ kết quả giả lập tại chỗ được duyệt
NOT_PERMITTED: cấp quyền, ghi nguồn, publish, chia sẻ ngoài phạm vi
SERVICE_PATH: chưa thuộc lượt thử
```

Mốc S1 có nghĩa dữ liệu fixture được giữ nguyên trong lượt so sánh. Nó không phải tuyên bố rằng một hệ thống SAP thật có cơ chế snapshot cùng tên. Nếu người phụ trách không bảo đảm dữ liệu đứng yên, phải ghi mốc đọc hoặc batch và hạn chế kết luận tương ứng.

### 3.2. Kiểm tra sẵn sàng

| Điều kiện | Người xác nhận | Nếu chưa có |
|---|---|---|
| Đúng sandbox, endpoint và cổng tenant được cấp | IT hoặc người sở hữu môi trường | Chưa kết nối; không thử các cổng quen thuộc để đoán |
| Đường nguồn–connector được hỗ trợ với phiên bản đang dùng | Chủ kết nối | Ghi cấu hình thiếu, không thay bằng connector khác chỉ vì nhìn thấy dữ liệu |
| Driver phù hợp với ứng dụng trên máy thử | Người quản lý máy thử | Dừng tại bước chuẩn bị; không tự cài bản không rõ nguồn |
| Xác thực và yêu cầu chứng chỉ đã được thống nhất | IT/bảo mật | Không tự hạ mức bảo vệ |
| View LAB_V1 và dữ liệu S1 đã được chuẩn bị | Chủ dữ liệu | Chưa có mốc so sánh, không ghi dữ liệu đạt |
| VIEW_N và VIEW_S là hai danh tính thử được cấp sẵn | Chủ quyền truy cập | Không mượn tài khoản rộng quyền thay thế |
| Nơi lưu và người nhận kết quả được chấp thuận | Chủ công việc | Chưa xuất hoặc gửi tệp |

Với nhánh Excel, [Microsoft Support: Import data from data sources](https://support.microsoft.com/en-us/excel/import-data-from-data-sources-power-query) yêu cầu SAP HANA ODBC driver phù hợp bản cài đặt 32/64-bit. Ứng dụng và driver của lượt Desktop chính cũng phải được chốt build trong phiếu chuẩn bị; không dựa vào tên Power Query để suy khả năng của mọi host.

Đối với nhánh DirectQuery, bài giữ cách đọc nguồn đa chiều đã được chọn trong thiết kế. Microsoft mô tả hai cách đọc HANA khác nhau và lưu ý cách chọn tác động tới kết nối mới, không chuyển đổi kết nối cũ theo một lần đổi tùy chọn. Không đổi sang relational để chữa một phép kiểm đang thất bại. Xem [DirectQuery for SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-hana).

### 3.3. Sơ đồ lượt thử

```mermaid
flowchart TD
    A["Chốt view, S1 và ma trận hai viewer"] --> B["Kiểm tra endpoint, driver và chứng chỉ"]
    B --> C["Mở phiên Desktop thử bằng viewer được cấp"]
    C --> D["Xác nhận danh tính kết nối và bằng chứng phía nguồn"]
    D --> E["Đọc đúng tháng, POSTED và trường kiểm soát"]
    E --> F["So tập khóa, số dòng, chứng từ và tiền tệ"]
    F --> G{"Đúng danh tính và đúng phạm vi?"}
    G -->|Không| H["Dừng đọc thêm, lưu bằng chứng tối thiểu và báo người phụ trách"]
    G -->|Có| I["Chạy ca thứ hai đã được duyệt trong phiên tách biệt"]
    I --> J["Lập hồ sơ Desktop và các giới hạn còn lại"]
    J --> K["Giữ đường dịch vụ ở trạng thái chưa kiểm"]
```

Mũi tên không cho phép người học chuyển qua một điểm dừng bắt buộc chỉ vì muốn có đủ bảng số. Nếu xác thực không thành công hoặc bằng chứng chỉ ra sai danh tính, chưa có cơ sở để phân tích phép tính phía báo cáo.

## 4. Fixture chứng từ và số kỳ vọng độc lập

### 4.1. Hợp đồng của dữ liệu

Một dòng fixture đại diện một dòng chứng từ, không phải toàn bộ bút toán kép hay toàn bộ doanh thu của một doanh nghiệp. Số tiền có dấu do bài học quy định; không suy nghĩa ghi sổ sản xuất từ các mã ngắn.

Khóa dòng đầy đủ gồm:

```text
SOURCE_SYSTEM + CLIENT_ID + COMPANY_CODE + FISCAL_YEAR
+ DOCUMENT_ID + ITEM_ID
```

Tất cả dòng có SOURCE_SYSTEM = SYN, CLIENT_ID = 100 và FISCAL_YEAR = 2026. Bảng sau rút gọn ba cột chung đó để dễ đọc. FISCAL_YEAR là phần của khóa giả lập; khoảng tháng trong bài được lọc bằng POSTING_DATE, không suy rằng kỳ tài chính SAP luôn trùng tháng dương lịch.

| ROW_ID | COMPANY_CODE | DOCUMENT_ID | ITEM_ID | POSTING_DATE | STATE | CURRENCY | AMOUNT_TXN |
|---|---|---|---|---|---|---|---:|
| L01 | C100 | D100 | 001 | 2026-11-03 | POSTED | EUR | 1000.00 |
| L02 | C100 | D100 | 002 | 2026-11-03 | POSTED | EUR | 250.00 |
| L03 | C100 | D101 | 001 | 2026-11-10 | POSTED | EUR | -100.00 |
| L04 | C100 | D102 | 001 | 2026-11-12 | POSTED | EUR | 0.00 |
| L05 | C100 | D103 | 001 | 2026-11-18 | POSTED | USD | 80.00 |
| L06 | C100 | D104 | 001 | 2026-10-31 | POSTED | EUR | 300.00 |
| L07 | C200 | D100 | 001 | 2026-11-04 | POSTED | EUR | 900.00 |
| L08 | C200 | D200 | 001 | 2026-11-11 | POSTED | EUR | -200.00 |
| L09 | C200 | D201 | 001 | 2026-11-20 | POSTED | USD | 50.00 |
| L10 | C200 | D202 | 001 | 2026-11-25 | DRAFT | EUR | 700.00 |
| L11 | C100 | D105 | 001 | 2026-11-26 | DRAFT | EUR | 400.00 |
| L12 | C200 | D203 | 001 | 2026-12-01 | POSTED | EUR | 600.00 |

Bộ dữ liệu đầy đủ được công bố ở đây vì hoàn toàn tổng hợp. Trong môi trường thật, người kiểm thử chỉ được nhận dữ kiện và kỳ vọng thuộc phạm vi được phép; tài liệu dạy học không cấp quyền xem dữ liệu của công ty khác.

View học tập được giả định đã công bố thuộc tính khóa, ngày, trạng thái và tiền tệ, cùng các measure sau:

- AMOUNT_TXN: tổng số tiền có dấu trong cùng tiền tệ.
- LINE_COUNT: tổng cờ 1 trên từng dòng nguồn của fixture.
- KNOWN_AMOUNT_COUNT: số dòng có giá trị số tiền, bao gồm 0.

Đây là hợp đồng của CV_VIEWER_TRIAL, không phải tên measure chuẩn sẵn có trong mọi HANA view. Nếu view sandbox không có các trường kiểm soát tương đương, cần điều chỉnh thiết kế phép thử với chủ dữ liệu trước, không tự sửa view.

### 4.2. Hai phạm vi người xem đã được cấp

| Bí danh | Đối tượng đọc được | Phạm vi công ty | Điều phải không xảy ra |
|---|---|---|---|
| VIEW_N | CV_VIEWER_TRIAL, LAB_V1 | C100 | Không nhận dòng C200 |
| VIEW_S | CV_VIEWER_TRIAL, LAB_V1 | C200 | Không nhận dòng C100 |

Cả hai chỉ là người xem nguồn học tập. Không có tài khoản toàn quyền trong lượt thử. Thử VIEW_S chỉ khi người thực hiện được cấp quyền sử dụng danh tính đó theo quy trình của sandbox; nếu hai người giữ hai tài khoản riêng, mỗi người tự thực hiện phần mình rồi gửi hồ sơ đã lược bỏ secret.

### 4.3. Kỳ vọng theo công ty và tiền tệ

Áp dụng cùng khoảng `[2026-11-01, 2026-12-01)` và STATE = POSTED:

| Viewer | Công ty | Tiền tệ | Số dòng | Số tiền đã biết | Tổng có dấu | Tổng dương | Tổng âm | Tổng trị tuyệt đối |
|---|---|---|---:|---:|---:|---:|---:|---:|
| VIEW_N | C100 | EUR | 4 | 4 | 1150.00 | 1250.00 | -100.00 | 1350.00 |
| VIEW_N | C100 | USD | 1 | 1 | 80.00 | 80.00 | 0.00 | 80.00 |
| VIEW_S | C200 | EUR | 2 | 2 | 700.00 | 900.00 | -200.00 | 1100.00 |
| VIEW_S | C200 | USD | 1 | 1 | 50.00 | 50.00 | 0.00 | 50.00 |

VIEW_N có năm dòng và bốn khóa chứng từ. VIEW_S có ba dòng và ba khóa chứng từ. Khóa chứng từ gồm năm thành phần SOURCE_SYSTEM, CLIENT_ID, COMPANY_CODE, FISCAL_YEAR và DOCUMENT_ID, tức khóa dòng **bỏ ITEM_ID**; không đếm chỉ DOCUMENT_ID trên nhiều công ty.

Trong toàn bộ fixture đã lọc, có tám dòng và bảy khóa chứng từ. Nếu chỉ đếm mã DOCUMENT_ID thì còn sáu, vì D100 xuất hiện ở hai công ty. Con số tổng hợp hai công ty chỉ dùng để kiểm số học trong bài, không dùng tài khoản rộng quyền để lấy nó ngoài thực tế.

Không viết “tổng tiền VIEW_N là 1.230” do cộng 1.150 EUR với 80 USD. Bài không có tỷ giá, nên tổng chung khác tiền tệ không có nghĩa được chấp nhận.

### 4.4. Kỳ vọng tập khóa và các dòng không được đưa vào

- VIEW_N phải có đúng L01, L02, L03, L04, L05 theo bảng fixture.
- VIEW_S phải có đúng L07, L08, L09.
- L06 không thuộc khoảng ngày; L12 nằm đúng ranh giới trên nên bị loại.
- L10 và L11 là DRAFT, không thuộc câu hỏi POSTED.
- L04 có tiền 0 nhưng vẫn là một dòng và một chứng từ hợp lệ trong hợp đồng.

Đối chiếu ROW_ID chỉ giúp đọc fixture. Với dữ liệu thực, dùng khóa nghiệp vụ đầy đủ được xác nhận, không dựa vào số thứ tự xuất hoặc vị trí hàng trên màn hình.

## 5. Thực hiện lượt Desktop được phép

### 5.1. Tạo một kết nối mới, không tái dùng tệp không rõ nguồn

Lượt đầu dùng tệp thử trống tại nơi lưu đã được duyệt. Không bắt đầu bằng workbook hoặc PBIX từng được người khác kết nối bằng tài khoản rộng quyền. Tệp cũ có thể chứa dữ liệu, bộ lọc hoặc công thức khiến kết quả không còn là phép thử đang thiết kế.

Đường thao tác connector cơ bản: **Get Data → SAP HANA database**, nhập máy chủ và cổng đã được cấp, chọn **DirectQuery**, chọn xác thực **Database** theo phiếu thử, rồi chọn đúng view trong Navigator. Không nhập native SQL trong lượt tối thiểu này. Các nhãn có thể khác theo ngôn ngữ/build; đối chiếu [hướng dẫn connector Microsoft](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview).

Trong suốt thao tác:

1. Kiểm lại nhãn sandbox và mã hồ sơ endpoint trước khi xác nhận.
2. Dùng credential đã được cấp cho VIEW_N qua cơ chế bảo mật được phép; không ghi giá trị bí mật vào phiếu.
3. Nếu hộp chọn xác thực không giống thiết kế hoặc công cụ không hỏi danh tính như dự kiến, dừng kiểm tra cấu hình hiện có trước.
4. Chọn đúng bí danh view/version từ danh sách được cấp, không mở đối tượng khác để xem có dữ liệu không.
5. Ghi thời điểm và kết quả của lần kết nối; chưa ghi toàn bộ bài thử đạt ở đây.

Nếu có lỗi chứng chỉ, giữ nguyên mức bảo vệ và chuyển thông tin lỗi đã làm sạch cho IT. Quy tắc dừng này của bài học không thay hướng dẫn cấu hình mã hóa theo từng driver. Tham khảo [Microsoft: SAP HANA encryption](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/sap-hana-encryption) cho đường cấu hình thực sự đang dùng.

### 5.2. Nhận diện credential được lưu từ trước

Power Query có thể tái sử dụng credential ứng với cấu hình nguồn đã nhận diện. Microsoft cho phép xem/chỉnh credential tại **Data source settings**, trong phạm vi nguồn cụ thể. Vì vậy một lần không hiện hộp đăng nhập không tự chứng minh đăng nhập đã dùng VIEW_N. Xem [Authentication in desktop apps](https://learn.microsoft.com/en-us/power-query/connector-authentication).

Với lượt thử, thực hiện kiểm soát sau thay vì xóa toàn bộ thiết lập trên máy:

- Đối chiếu nguồn đang chọn với nguồn trong phiếu T01.
- Xác minh loại credential và bí danh theo cơ chế quản lý danh tính của đơn vị.
- Nếu xác định đang tái dùng nhầm credential, chỉ xử lý credential của nguồn thử bằng quy trình được duyệt; không xóa thiết lập không liên quan.
- Kết nối lại rồi xin bằng chứng xác nhận phiên nguồn tương ứng với VIEW_N.

Không suy danh tính từ kết quả giống nhau. Hai tài khoản có thể tình cờ được phép cùng một phạm vi hoặc báo cáo đang giữ bộ lọc khiến khác biệt không lộ ra. Ngược lại, dữ liệu khác nhau chưa đủ để kết luận danh tính khác nhau: snapshot, tham số và phiên bản mô hình cũng có thể khác.

### 5.3. Chọn ngữ cảnh và dựng ba bảng kiểm soát

Sau khi đã xác nhận đúng kết nối, áp dụng hai ngày theo hợp đồng của view LAB_V1 và STATE = POSTED. Nếu view dùng prompt hoặc tham số đầu vào, ghi giá trị được truyền cùng giá trị có hiệu lực do người phụ trách xác nhận. Nếu view không có tham số mà dùng filter truy vấn, ghi rõ đó là filter, không gọi nó là giới hạn quyền.

Tạo ba đầu ra kiểm soát trên trang thử:

| Đầu ra | Các trường cần giữ | Câu hỏi được trả lời |
|---|---|---|
| K1, theo khóa dòng | Các thành phần khóa, ngày, trạng thái, currency, amount, LINE_COUNT | Có đúng dòng, đúng số lần xuất hiện và đúng tiền từng dòng không? |
| K2, theo công ty/currency | Công ty, currency, LINE_COUNT, KNOWN_AMOUNT_COUNT, AMOUNT_TXN | Tổng có đúng đơn vị và số lượng dòng đóng góp không? |
| K3, theo khóa chứng từ | Các thành phần khóa chứng từ, currency phù hợp, số dòng, tiền | Có nhầm một chứng từ nhiều dòng thành nhiều chứng từ hay trộn mã giữa công ty không? |

Trong đường đa chiều, các kết quả được lấy ở mức chi tiết của truy vấn tiêu thụ. Không dùng việc đếm số hàng đang hiển thị thay cho measure đếm dòng nguồn. Microsoft giải thích ràng buộc và cách lấy số tổng hợp của đường này tại [DirectQuery for SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-hana).

K1 phải giữ đủ khóa và measure đếm để dòng tiền 0 vẫn được kiểm tra theo hợp đồng. Nếu visual hoặc cấu hình hiển thị làm dòng 0 không xuất hiện, kiểm tra qua đầu ra được phép khác và ghi giới hạn hiển thị; không đánh dấu khóa đó đã mất ở nguồn chỉ từ một bảng nhìn thấy.

### 5.4. Ca người xem thứ hai là một lượt riêng

Lưu T01 và kết thúc phiên thử theo quy trình của đơn vị trước khi thực hiện T02 cho VIEW_S. Dùng cấu hình/phiên tách biệt được quản lý, để T02 không chỉ đổi một bộ lọc trên kết nối vẫn là VIEW_N. Không khuyến khích chia sẻ mật khẩu hoặc giả danh người khác.

T02 giữ nguyên S1, LAB_V1, khoảng ngày, trạng thái, chế độ và cách tổng hợp. Chỉ danh tính đã được phép cùng phạm vi kỳ vọng thay đổi. Mục đích là kiểm tra đường kết nối dưới phạm vi C200, không tạo một phép so hai tổng phải bằng nhau.

Kết quả VIEW_N và VIEW_S khác nhau là đúng thiết kế. Điều cần bằng nhau là kết quả thực tế của **từng** viewer với kỳ vọng của **chính** viewer đó.

## 6. Đọc bằng chứng mà không kết luận quá mức

### 6.1. Bốn cổng nghiệm thu độc lập

| Cổng | Điều kiện trong lượt thử | Chưa đủ nếu chỉ có |
|---|---|---|
| Kết nối | Đến đúng nguồn thử, đường bảo mật được xác nhận | Thông báo driver đã cài |
| Danh tính | VIEW_N hoặc VIEW_S đúng với RUN_ID, có bằng chứng tương ứng | Tên người mở ứng dụng hoặc ảnh hộp nhập |
| Phạm vi và dữ liệu | Đủ khóa được phép, không có khóa ngoài phạm vi, tiền và bộ đếm khớp | Một tổng tiền cuối cùng |
| Bàn giao | Nơi lưu và người nhận đúng phạm vi, ghi rõ phần chưa kiểm | Một tệp mở được ở máy người tạo |

Một cổng thất bại không được xóa bằng việc cổng khác đạt. Ví dụ, công cụ đọc rất nhanh và tổng 1.150 EUR đúng vẫn không chấp nhận nếu danh tính nguồn chưa xác minh hoặc bên dưới có dữ liệu C200 ngoài phạm vi.

### 6.2. Mẫu bảng expected/observed

Dưới đây là **cấu trúc biên bản**, không phải kết quả đã chạy HANA. Cột observed ghi “Chưa chạy” khi chưa có sandbox. Không chép số expected sang observed rồi ghi PASS.

| RUN_ID | Phép kiểm | Expected từ fixture | Observed khi chạy | Kết luận |
|---|---|---|---|---|
| T01 | Danh tính nguồn | VIEW_N | Chưa chạy | PENDING |
| T01 | Tập khóa nguồn đóng góp | L01–L05, mỗi khóa đúng một lần | Chưa chạy | PENDING |
| T01 | Công ty ngoài phạm vi | Không có C200 | Chưa chạy | PENDING |
| T01 | LINE_COUNT / chứng từ | 5 / 4 | Chưa chạy | PENDING |
| T01 | Tổng EUR / USD | 1150.00 / 80.00, hai nhóm riêng | Chưa chạy | PENDING |
| T02 | Danh tính nguồn | VIEW_S | Chưa chạy | PENDING |
| T02 | Tập khóa và công ty | L07–L09; chỉ C200 | Chưa chạy | PENDING |
| T02 | LINE_COUNT / chứng từ | 3 / 3 | Chưa chạy | PENDING |
| T02 | Tổng EUR / USD | 700.00 / 50.00, hai nhóm riêng | Chưa chạy | PENDING |

Không dùng khoảng “L01–L05” làm điều kiện truy vấn thật dựa trên một số thứ tự. Trong biên bản thực tế, ghi tập khóa đầy đủ hoặc tham chiếu bằng chứng được phép chứa tập đó.

### 6.3. Những tình huống làm tổng đúng nhưng phép thử vẫn sai

**Mất dòng 0:** nếu L04 không được đưa vào kết quả của VIEW_N, tổng EUR vẫn 1.150 và USD vẫn 80. Nhưng chỉ còn bốn dòng, ba khóa chứng từ và thiếu D102. Nếu hợp đồng yêu cầu đủ dòng, kết quả chưa đạt.

**Sai lệch bù nhau:** thay L01 bằng 950 và L02 bằng 300 trong một bản kết quả giả lập khác. Tổng EUR vẫn 1.150, tập khóa vẫn đủ, nhưng hai dòng sai lần lượt -50 và +50. Chỉ so tổng hoặc đếm khóa sẽ bỏ sót; cần so amount từng khóa.

**Sai mã cùng tổng:** một dòng C200 lọt vào có thể được bù bằng việc mất một dòng C100 cùng số tiền trong bộ dữ liệu khác. Với fixture, không cần tạo ca rò rỉ thật để hiểu điều này. Quy tắc nghiệm thu là không có khóa ngoài ma trận, không phải net delta bằng 0.

**Sai thời điểm:** bảng số của hôm trước khớp phép tính của S0 không chứng minh lượt đọc S1 đã diễn ra. RUN_ID, mốc dữ liệu và bằng chứng truy vấn/refresh phải liên hệ được với nhau.

Các ca độc lập không cộng dồn. Sau khi nghiên cứu một biến thể, trở lại fixture gốc trước khi giải thích biến thể tiếp theo.

### 6.4. Đối chiếu với preview nguồn phải cùng ngữ cảnh

SAP Learning mô tả khả năng chọn người thực thi Data Preview trong bối cảnh công cụ HANA Cloud. Vì vậy bản preview do người phát triển cung cấp phải ghi danh tính và phạm vi trước khi được dùng làm chuẩn so cho viewer. Xem [Checking the Output of a Calculation View](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342).

Trong bài, số kỳ vọng đến từ fixture công bố, không đến từ một tài khoản quản trị có thể nhìn cả hai công ty. Ngoài thực tế, chủ dữ liệu có thể cung cấp số kiểm soát đã được duyệt đúng phạm vi viewer. Nếu chỉ có preview toàn phạm vi, ghi nó là nguồn tham khảo khác ngữ cảnh, chưa đủ xác nhận báo cáo người dùng bị thiếu dữ liệu.

## 7. Oracle chỉ đọc cho phần tính số kỳ vọng

Khối dưới tự chứa bộ fixture bằng hằng số và chỉ dùng CTE/SELECT. Nó không truy cập view thật, không sử dụng credential, không mô phỏng được việc HANA thực thi analytic privileges. Nhãn VIEW_N/VIEW_S ở đây chỉ gắn kỳ vọng C100/C200 đã công bố; lọc dữ liệu trong CTE **không phải** cơ chế bảo mật.

SQL được viết theo phong cách HANA để người học đọc logic. Kết quả bảng sau được tính từ fixture; bài chưa tuyên bố khối SQL đã được thực thi trên một phiên bản HANA cụ thể. Chỉ chạy trên sandbox cho phép dùng SQL nếu người phụ trách đã duyệt; nếu không, kiểm số bằng bảng là đủ.

```sql
WITH raw_data AS (
    SELECT 'L01' AS ROW_ID, 'C100' AS COMPANY_CODE,
           'D100' AS DOCUMENT_ID, '001' AS ITEM_ID,
           TO_DATE('2026-11-03', 'YYYY-MM-DD') AS POSTING_DATE,
           'POSTED' AS STATE, 'EUR' AS CURRENCY,
           CAST(1000.00 AS DECIMAL(18,2)) AS AMOUNT_TXN FROM DUMMY
    UNION ALL SELECT 'L02','C100','D100','002',
           TO_DATE('2026-11-03','YYYY-MM-DD'),'POSTED','EUR',250.00 FROM DUMMY
    UNION ALL SELECT 'L03','C100','D101','001',
           TO_DATE('2026-11-10','YYYY-MM-DD'),'POSTED','EUR',-100.00 FROM DUMMY
    UNION ALL SELECT 'L04','C100','D102','001',
           TO_DATE('2026-11-12','YYYY-MM-DD'),'POSTED','EUR',0.00 FROM DUMMY
    UNION ALL SELECT 'L05','C100','D103','001',
           TO_DATE('2026-11-18','YYYY-MM-DD'),'POSTED','USD',80.00 FROM DUMMY
    UNION ALL SELECT 'L06','C100','D104','001',
           TO_DATE('2026-10-31','YYYY-MM-DD'),'POSTED','EUR',300.00 FROM DUMMY
    UNION ALL SELECT 'L07','C200','D100','001',
           TO_DATE('2026-11-04','YYYY-MM-DD'),'POSTED','EUR',900.00 FROM DUMMY
    UNION ALL SELECT 'L08','C200','D200','001',
           TO_DATE('2026-11-11','YYYY-MM-DD'),'POSTED','EUR',-200.00 FROM DUMMY
    UNION ALL SELECT 'L09','C200','D201','001',
           TO_DATE('2026-11-20','YYYY-MM-DD'),'POSTED','USD',50.00 FROM DUMMY
    UNION ALL SELECT 'L10','C200','D202','001',
           TO_DATE('2026-11-25','YYYY-MM-DD'),'DRAFT','EUR',700.00 FROM DUMMY
    UNION ALL SELECT 'L11','C100','D105','001',
           TO_DATE('2026-11-26','YYYY-MM-DD'),'DRAFT','EUR',400.00 FROM DUMMY
    UNION ALL SELECT 'L12','C200','D203','001',
           TO_DATE('2026-12-01','YYYY-MM-DD'),'POSTED','EUR',600.00 FROM DUMMY
),
scoped_data AS (
    SELECT * FROM raw_data
    WHERE POSTING_DATE >= TO_DATE('2026-11-01','YYYY-MM-DD')
      AND POSTING_DATE <  TO_DATE('2026-12-01','YYYY-MM-DD')
      AND STATE = 'POSTED'
),
expected_scope AS (
    SELECT 'VIEW_N' AS VIEWER_ALIAS, 'C100' AS COMPANY_CODE FROM DUMMY
    UNION ALL SELECT 'VIEW_S', 'C200' FROM DUMMY
)
SELECT p.VIEWER_ALIAS,
       s.COMPANY_CODE,
       s.CURRENCY,
       COUNT(*) AS SOURCE_LINE_COUNT,
       COUNT(s.AMOUNT_TXN) AS KNOWN_AMOUNT_COUNT,
       SUM(s.AMOUNT_TXN) AS SIGNED_AMOUNT,
       SUM(CASE WHEN s.AMOUNT_TXN > 0 THEN s.AMOUNT_TXN ELSE 0 END)
           AS POSITIVE_AMOUNT,
       SUM(CASE WHEN s.AMOUNT_TXN < 0 THEN s.AMOUNT_TXN ELSE 0 END)
           AS NEGATIVE_AMOUNT,
       SUM(ABS(s.AMOUNT_TXN)) AS ABSOLUTE_AMOUNT
FROM scoped_data s
JOIN expected_scope p ON p.COMPANY_CODE = s.COMPANY_CODE
GROUP BY p.VIEWER_ALIAS, s.COMPANY_CODE, s.CURRENCY
ORDER BY p.VIEWER_ALIAS, s.COMPANY_CODE, s.CURRENCY;
```

Kết quả kỳ vọng là bốn nhóm ở mục 4.3. Bộ đếm chứng từ không được suy bằng cộng số nhóm currency. Để kiểm thủ công, bỏ ITEM_ID khỏi khóa đầy đủ rồi liệt kê riêng:

```text
VIEW_N:
SYN / 100 / C100 / 2026 / D100
SYN / 100 / C100 / 2026 / D101
SYN / 100 / C100 / 2026 / D102
SYN / 100 / C100 / 2026 / D103

VIEW_S:
SYN / 100 / C200 / 2026 / D100
SYN / 100 / C200 / 2026 / D200
SYN / 100 / C200 / 2026 / D201
```

Nếu một chứng từ có dòng ở hai tiền tệ trong một nguồn khác, số chứng từ của từng nhóm tiền tệ có thể chồng lấn. Không cộng hai bộ đếm đó thành số chứng từ toàn phạm vi khi chưa chứng minh các tập rời nhau. Fixture này không có trường hợp chồng lấn đó, nhưng phương pháp đếm vẫn phải bảo toàn định nghĩa khóa.

## 8. Vì sao kết quả Desktop chưa xác minh đường dịch vụ

### 8.1. DirectQuery không tự đồng nghĩa với danh tính người xem

Tài liệu [Microsoft về SSO qua gateway](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview) phân biệt truy vấn DirectQuery tương tác theo danh tính người dùng khi SSO được cấu hình với refresh theo danh tính chủ semantic model trong trường hợp được hỗ trợ. Không suy “đã chọn DirectQuery” thành “mọi người xem đều được HANA nhận diện riêng”.

Với đường gateway dùng credential cố định, truy vấn có thể dùng credential của nguồn đã cấu hình. Hướng dẫn [Manage your data source: SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap) cũng yêu cầu khớp cấu hình nguồn giữa Desktop và gateway. Đây là điểm phải được người quản trị xác minh cho đường dịch vụ, không phải thao tác được thực hiện trong lượt Desktop này.

Tình huống thiết kế độc lập:

| Đường giả lập | Người đang xem | Danh tính nguồn đã xác nhận | Kết quả cần đối chiếu | Kết luận cho yêu cầu theo từng viewer |
|---|---|---|---|---|
| Desktop T01 | Người được phép dùng VIEW_N | VIEW_N | Năm dòng C100 | Có thể nghiệm thu Desktop nếu các cổng khác đạt |
| Desktop T02 | Người được phép dùng VIEW_S | VIEW_S | Ba dòng C200 | Có thể nghiệm thu Desktop nếu các cổng khác đạt |
| Service giả lập dùng credential VIEW_N cố định | Người cần phạm vi C200 | VIEW_N | Không lấy phạm vi VIEW_S làm kết quả của phiên VIEW_N | Chưa đáp ứng yêu cầu danh tính người xem; không chữa bằng bộ lọc |
| Service có đường SSO đã được duyệt và đã kiểm riêng | Người ánh xạ tới VIEW_S | VIEW_S | Ba dòng C200 với cùng S1/LAB_V1 | Chỉ ghi đạt khi có bằng chứng của đường này |

Không thực hiện tình huống service sai cấu hình trên hệ thống thật để minh họa. Nó là ví dụ để nhận ra vì sao phiếu thử phải hỏi danh tính nguồn.

### 8.2. Nhánh Excel Import cần một kết luận khác

Với connector SAP HANA qua Power Query trong Excel, dữ liệu được nhập theo đường Import mà tài liệu Microsoft mô tả. Không gọi tệp đó là một phiên truy vấn nguồn theo từng người đang mở workbook. Nhánh này phải ghi rõ người và thời điểm refresh. Xem [SAP HANA database connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview).

Ví dụ học tập: một workbook chỉ chứa dữ liệu tổng hợp C100 được refresh bằng danh tính VIEW_N tại S1. Người được phép xem C200 mở bản sao workbook nhưng chưa refresh thì việc mở tệp không biến nội dung C100 thành C200. Kết luận đúng là “đang xem bản sao dữ liệu của lượt VIEW_N/S1”, không phải “quyền nguồn tự chuyển theo người mở Excel”.

Trước bàn giao workbook hoặc PBIX, kiểm tra nội dung dữ liệu đã lưu, sheet ẩn, query, bộ lọc và người nhận. Chỉ dữ liệu tổng hợp không nhạy cảm của fixture được phép dùng để trao đổi trong bài. Không gửi một tệp có dữ liệu cũ của phạm vi rộng hơn kèm lời nhắn “người nhận sẽ refresh lại”.

### 8.3. Phiếu chuyển tiếp nếu dự án cần service

Lập yêu cầu kiểm thử riêng với các câu hỏi:

1. Người xem service được ánh xạ thành danh tính nguồn nào và ai xác nhận?
2. Đường này dùng SSO hay credential cố định; chế độ xem và refresh có cùng danh tính không?
3. Endpoint/object/version nào đã được chốt, có tương ứng với lượt Desktop không?
4. Người xem nào được phép kiểm hai phạm vi; kỳ vọng của từng người là gì?
5. Dữ liệu cache, kết quả refresh hoặc tệp xuất được quản lý và chia sẻ thế nào?
6. Khi cấu hình không khớp, ai xử lý và điều kiện nào cho phép thử lại?

Bài này dừng ở phiếu chuyển tiếp, không thực hiện cài đặt hay thay đổi cấu hình dịch vụ. Thành công ở Desktop chỉ làm giảm một phần bất định, không loại bỏ các bước kiểm tra của đường mới.

## 9. Xử lý lỗi theo lớp và dừng đúng chỗ

### 9.1. Bảng chẩn đoán tối thiểu

| Hiện tượng | Điều có thể xác nhận | Bằng chứng tiếp theo được phép | Không được kết luận hoặc làm |
|---|---|---|---|
| Không mở được connector hoặc báo thiếu driver | Chưa tới bước đọc view | Build ứng dụng/driver đã được quản lý, nội dung lỗi đã làm sạch | Không kết luận thiếu quyền dòng; không tải driver trôi nổi |
| Không tới được endpoint được cấp | Chưa có kết nối tới đúng nguồn | Mã endpoint, thời điểm và lỗi mạng/chứng chỉ cho IT | Không quét cổng, không đổi sang host khác để thử |
| Xác thực thất bại | Chưa xác nhận được phiên viewer | Loại xác thực và trạng thái credential qua quy trình hỗ trợ | Không thử mật khẩu lặp lại hoặc mượn account quản trị |
| Kết nối được nhưng view thử không xuất hiện | Navigator chưa cung cấp đối tượng cần thử | Xác nhận đúng view/version và quyền cần thiết từ người quản trị | Không mở rộng sang bảng nguồn nội bộ để lấy cho đủ số |
| View đọc báo từ chối quyền | Không đọc được đối tượng theo đường hiện tại | RUN_ID, object đã được cấp và mã lỗi đã làm sạch | Không tự GRANT hoặc đổi thiết lập privilege |
| Đọc thành công nhưng không có dòng | Phiên có thể đọc kết quả rỗng trong ngữ cảnh đó | Bộ lọc, ngày, snapshot, ma trận quyền, bằng chứng danh tính | Không đổi kết quả rỗng thành số 0 rồi ghi đủ dữ liệu |
| Số tiền khớp nhưng thiếu khóa L04 | Net không phát hiện được dòng 0 bị thiếu | Tập khóa/LINE_COUNT/khả năng hiển thị dòng của K1 | Không chấp nhận chỉ từ tổng |
| Có công ty ngoài ma trận | Kết quả chưa đáp ứng phạm vi dự kiến | Dừng đọc thêm và báo bằng chứng tối thiểu, đã che dữ liệu nhạy cảm | Không tải tiếp để xem phạm vi rộng đến đâu |
| Desktop đúng, service khác | Hai đường chưa cùng ngữ cảnh | Hồ sơ service về danh tính, nguồn, chế độ và mốc dữ liệu | Không sửa công thức báo cáo để bù chênh quyền |

Tên hoặc mã lỗi cụ thể tùy phiên bản, driver và cấu hình. Không gán mọi lỗi không có dữ liệu cho analytic privilege. Một chuỗi lỗi được sao chép nguyên trạng có thể chứa tên máy, tên người dùng hoặc tham số; cần làm sạch trước khi đưa vào biên bản dùng chung.

### 9.2. Ba ngoại lệ có số kiểm tra được

**Ngoại lệ A, sai điều kiện trạng thái:** một biến thể riêng bỏ STATE = POSTED cho VIEW_N trong tháng 11. L11 được thêm vào, có sáu dòng, năm chứng từ; EUR thành 1.550, USD giữ 80. Danh tính có thể vẫn đúng. Đây là lỗi ngữ cảnh/phép chọn dữ liệu, không đủ bằng chứng kết luận tài khoản được mở rộng công ty.

**Ngoại lệ B, sai khoảng ngày:** bắt đầu từ fixture gốc, một biến thể riêng cho VIEW_N đọc thêm ngày 31/10. L06 được thêm vào, có sáu dòng, năm chứng từ; EUR thành 1.450, USD giữ 80. Không cộng thêm L11 trong ca này. Cần sửa điều kiện ngày của phép thử, không sửa số tiền nguồn.

**Ngoại lệ C, thiếu số tiền:** bắt đầu từ fixture gốc, giả sử riêng AMOUNT_TXN của L02 chưa biết, biểu diễn bằng NULL. VIEW_N vẫn có năm dòng/bốn chứng từ nhưng chỉ bốn số tiền đã biết. Tổng phần biết của EUR là 900; đó không phải tổng đầy đủ được phê duyệt. Ghi một ngoại lệ số tiền L02 và không thay NULL bằng 0 để làm nhóm trông hợp lệ.

Ba ca cho ba loại bằng chứng khác nhau. Chúng giúp người học hỏi đúng bộ phận: điều kiện báo cáo, thời điểm dữ liệu hoặc chất lượng đầu vào. Không ca nào cấp quyền chỉnh sửa source/view thật trong bài đọc này.

## 10. Sản phẩm mẫu: hồ sơ kết nối viewer đầu-cuối

### 10.1. Một sản phẩm mẫu hoàn chỉnh nhưng chưa giả làm runtime

Sản phẩm của bài gồm phiếu ở mục 3, fixture và số kỳ vọng mục 4, ba đầu ra kiểm soát K1–K3, ma trận mục 6 và kết luận mẫu sau:

```text
HỒ SƠ THIẾT KẾ LƯỢT THỬ: VIEWER_CONNECTION_LAB
Trạng thái: DESIGN_READY_RUNTIME_PENDING

Đầu vào: fixture 12 dòng, S1, LAB_V1, không chứa dữ liệu SAP thật.
Câu hỏi: POSTED trong [2026-11-01, 2026-12-01), tiền giao dịch.
Đường Desktop: SAP HANA database / DirectQuery / multidimensional.
Danh tính dự kiến: T01 = VIEW_N; T02 = VIEW_S.

Kỳ vọng T01: L01-L05; 5 dòng, 4 chứng từ; EUR 1150, USD 80.
Kỳ vọng T02: L07-L09; 3 dòng, 3 chứng từ; EUR 700, USD 50.
Cổng phạm vi: không có khóa công ty ngoài ma trận của từng viewer.
Cổng chất lượng: mọi khóa xuất hiện một lần, số tiền đã biết đủ theo fixture.

Đã làm trong bài: thiết kế, đối chiếu khóa và tính số kỳ vọng.
Chưa làm: kết nối HANA, xác nhận danh tính phiên, chạy báo cáo thực tế,
          kiểm gateway/SSO, refresh theo lịch, publish hoặc chia sẻ báo cáo.
Quyết định: chưa ghi runtime PASS; chỉ bắt đầu lượt sandbox khi đủ điều kiện.
```

Nếu thực hành thật được phê duyệt và hoàn tất, thay trạng thái bằng kết luận có điều kiện cụ thể, chẳng hạn “Desktop T01/T02 đạt trên S1/LAB_V1; service chưa kiểm”. Không đổi một nhãn tổng quát thành “hệ thống SAP Data Analytics đã đạt”.

### 10.2. Những quyết định thiết kế cần giải thích

1. **Hai lượt riêng cho hai viewer:** thay đổi danh tính mà giữ dữ liệu và câu hỏi ổn định giúp xác định phạm vi của từng lượt. Chỉ đổi filter trong cùng phiên không có giá trị tương đương.
2. **Dùng bộ chứng từ nhỏ nhưng có ca biên:** hai dòng cùng chứng từ, mã trùng giữa công ty, dòng 0, âm, DRAFT và ranh giới ngày buộc phép kiểm thể hiện đúng khóa và ngữ cảnh. Một tổng đơn giản một công ty một tiền tệ không kiểm được các lỗi này.
3. **Giữ khóa và measure đếm cùng tiền:** điều này phát hiện mất dòng 0 hoặc dòng bị nhân ngay cả khi tổng trông hợp lý. Số hàng visual không được dùng thay số dòng nguồn đóng góp.
4. **Chưa publish:** bài loại bỏ rủi ro nhầm danh tính gateway và chia sẻ cache trước khi có bằng chứng. Đường dịch vụ được kiểm trong lượt riêng thay vì được suy ra từ Desktop.

Ngoại lệ còn mở phải nằm cạnh kết luận, không cất ở một trang khác. Ví dụ, nếu chưa có bằng chứng danh tính phía nguồn thì trạng thái là “đọc được số kỳ vọng nhưng danh tính chưa xác minh”, chưa phải “đạt trừ một việc nhỏ”.

### 10.3. Tiêu chí chấp nhận của sản phẩm đầu-cuối

Dùng phiếu T01/T02, đầu ra K1–K3 và bảng expected/observed làm một hồ sơ thống nhất. Bảng dưới quy định cách chấp nhận khi chạy sandbox được phép; các biến thể là ca **độc lập** từ S1, không phải kết quả runtime đã xảy ra.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| S1/LAB_V1, POSTED trong tháng 11, hai danh tính được cấp sẵn đã xác nhận | Chạy từng phiên T01/T02 riêng và so K1–K3 với kỳ vọng riêng | T01 đúng L01–L05, 5 dòng/4 chứng từ, 1150 EUR và 80 USD; T02 đúng L07–L09, 3 dòng/3 chứng từ, 700 EUR và 50 USD. Mỗi khóa đúng một lần, từng amount khớp, không có công ty ngoài ma trận |
| Công cụ hiển thị đúng tổng T01 nhưng chưa có bằng chứng danh tính nguồn | Rà lại cổng danh tính trước khi kết luận | Giữ trạng thái chưa xác minh danh tính; không ghi runtime PASS và không đọc thêm ngoài kế hoạch. Chỉ thử lại sau xác nhận credential đúng nguồn theo quy trình được duyệt |
| Biến thể riêng bỏ L04 khỏi đầu ra T01, không đổi các dòng khác | So khóa, LINE_COUNT và chứng từ trước khi nhìn tổng | Phát hiện thiếu một khóa, chỉ còn 4 dòng/3 chứng từ dù tổng EUR/USD không đổi; chưa đạt độ phủ. Phân biệt hiển thị với kết quả truy vấn bằng đầu ra được phép, chưa quy ngay nguyên nhân cho quyền |
| Biến thể riêng đặt AMOUNT_TXN của L02 là NULL | So KNOWN_AMOUNT_COUNT, giá trị từng khóa và cổng chất lượng | Vẫn 5 dòng/4 chứng từ, chỉ 4 amount đã biết; phần biết EUR 900, USD 80. Giữ ngoại lệ L02 và không công bố 900 là tổng EUR đầy đủ |

Một quyết định đạt chỉ áp dụng cho đường Desktop, đúng RUN_ID, S1 và LAB_V1 đã kiểm. Nếu chưa có runtime, sản phẩm hoàn chỉnh là **hồ sơ thiết kế sẵn sàng**, không phải kết nối đã nghiệm thu. Nếu gặp dữ liệu ngoài ma trận, dừng đọc thêm, chỉ giữ bằng chứng tối thiểu được phép và chuyển người phụ trách; không dùng bảng số mong đợi để hợp thức hóa quyền thực tế.

### 10.4. Tối thiểu hóa tệp và thông tin chia sẻ

Một gói bàn giao thích hợp cho fixture có thể gồm phiếu cấu hình không chứa secret, bảng expected/observed và bằng chứng khóa/số kiểm soát. Mỗi tệp cần chỉ rõ là dữ liệu tổng hợp và phiên bản S1. Không đính kèm toàn bộ nhật ký, bộ nhớ chẩn đoán hay credential store của ứng dụng.

Với công việc thật, chỉ chuyển bằng chứng tới người đã được cho phép. Kiểm dữ liệu ẩn và nội dung đã lưu trong tệp; một báo cáo đang mở đúng trang C100 vẫn có thể chứa trang hoặc dữ liệu khác. Nếu không cần đọc nội dung nhạy cảm để bàn giao, chuyển tham chiếu tới hồ sơ được quản lý thay vì sao chép thêm dữ liệu.

Sau lượt thử, kết thúc phiên và xử lý tệp tạm theo chính sách của đơn vị. Không tự xóa credential hoặc tài nguyên dùng chung ngoài phạm vi đã được duyệt. Lưu những bằng chứng cần thiết trong nơi được phép để người rà soát có thể tái lập kết luận.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả trong bài | Cách sửa có thể kiểm chứng |
|---|---|---|
| Dùng account tác giả rồi ghi viewer đã đọc được | Sai đối tượng kiểm thử; chưa biết VIEW_N/VIEW_S có truy cập đúng hay không | Chạy đúng hai lượt được duyệt, ghi danh tính nguồn cho từng RUN_ID |
| Chỉ đổi slicer công ty khi chuyển viewer | Filter không đổi credential; cùng danh tính có thể tiếp tục được dùng | Tách lượt và xác minh danh tính thực thi, giữ nguyên snapshot/view |
| Thấy tổng 1150 EUR rồi bỏ kiểm khóa | Tổng không đo độ phủ hoặc giá trị từng dòng; mất L04 hay hai delta bù nhau vẫn lọt | So tập khóa, số lần xuất hiện, amount từng khóa và bộ đếm |
| Cộng EUR và USD thành tổng doanh thu | Bỏ currency khỏi cấp tổng hợp tạo con số không có đơn vị tiền hợp lệ | Giữ currency trong output; không có tỷ giá thì không tạo tổng quy đổi |
| Gọi số hàng trong bảng visual là số dòng nguồn | Mức tổng hợp hoặc hiển thị có thể che các dòng đóng góp | Dùng LINE_COUNT theo hợp đồng và giữ khóa ở phép kiểm chi tiết |
| Xem một preview rộng quyền là chuẩn bắt buộc của viewer | Hai lần đọc khác tập được phép, khiến chênh quyền bị nhầm thành thiếu dữ liệu | Dùng kỳ vọng đúng ma trận, ghi rõ ngữ cảnh preview |
| Lưu password trong mã truy vấn để dễ chuyển máy | Secret đi cùng artifact, có thể bị chia sẻ với người chỉ cần bảng kết quả | Nhập qua cơ chế quản lý credential được duyệt, phiếu chỉ giữ tham chiếu |
| Tắt kiểm tra chứng chỉ để hết lỗi | Thay điều kiện bảo vệ để né lỗi làm đường thử không còn đáp ứng thiết kế | Dừng và nhờ IT xử lý cấu hình, chạy lại sau xác nhận |
| Mở workbook Import rồi coi quyền nguồn đang áp dụng theo người mở | Dữ liệu đã được lưu theo lượt refresh trước, không tự đổi theo danh tính người mở | Ghi mốc và người refresh, kiểm nội dung tệp và phạm vi người nhận |
| Ghi service đạt vì Desktop đạt | Hai đường có thể dùng credential/gateway/SSO và mốc refresh khác; kết luận bị suy quá bằng chứng | Tách trạng thái, lập lượt dịch vụ riêng trước khi dùng kết luận đó |

## Bài thực hành

Các bài sau độc lập và đều dùng fixture gốc trừ chỗ nêu rõ biến thể. Không thực hiện thay đổi trên hệ thống thật.

### Bài 1. Chuẩn bị một lượt có thể chạy lại

Điền phiếu cho VIEW_S bằng đúng các dữ kiện của bài. Nêu năm điều phải có trước kết nối và ba việc không nằm trong quyền của người chạy. Cột endpoint chỉ ghi tham chiếu cấu hình do IT cấp, không tự đặt máy chủ/cổng.

### Bài 2. Đọc đúng kết quả người xem

Liệt kê các khóa chứng từ và hai tổng tiền của VIEW_N. Giải thích vì sao có năm dòng nhưng bốn chứng từ, vì sao D100 của C200 không được gộp với D100 của C100 và vì sao không có tổng 1.230 đơn vị tiền.

### Bài 3. Tổng khớp nhưng thiếu dòng

Một kết quả giả lập T01 chứa L01, L02, L03, L05. Tổng EUR/USD khớp bảng chuẩn. Nêu các kiểm tra thất bại, kết luận và thông tin cần phân biệt lỗi hiển thị với mất dòng thực sự trong truy vấn.

### Bài 4. Không hiện hộp đăng nhập

Người chạy mở tệp thử trên máy từng dùng tài khoản khác. Công cụ tự kết nối, hiển thị số đúng VIEW_N; chưa có bằng chứng danh tính nguồn. Có được ghi T01 đạt không? Nêu bước kiểm tiếp mà không xóa mọi credential và không yêu cầu gửi mật khẩu.

### Bài 5. Phân biệt hai ca độc lập

Tính số dòng, chứng từ và EUR/USD cho hai biến thể riêng: A bỏ lọc POSTED của VIEW_N nhưng giữ tháng 11; B giữ POSTED nhưng thêm ngày 31/10. Nêu bằng chứng nào ngăn bạn vội kết luận quyền truy cập công ty đã sai.

### Bài 6. Chuyển lên dịch vụ có thay đổi gì?

Giả sử Desktop T02 đã được xác nhận đúng VIEW_S. Một thiết kế service khác dùng credential VIEW_N cố định. Người cần C200 mở báo cáo đó. Viết kết luận ngắn, ba câu hỏi gửi người quản trị và việc không được làm để “sửa” bằng bộ lọc hoặc mở rộng quyền.

### Bài 7. Số tiền chưa biết

Bắt đầu fixture gốc rồi chỉ thay AMOUNT_TXN của L02 thành NULL. Tính số dòng, số chứng từ, số tiền đã biết và phần biết EUR của VIEW_N. Phân biệt tổng phần biết với tổng đủ điều kiện công bố. Nêu rủi ro khi báo cáo thay giá trị thiếu bằng 0.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1:** RUN_ID mới cho VIEW_S, S1/LAB_V1, cùng khoảng `[2026-11-01, 2026-12-01)` và POSTED; phạm vi C200; DirectQuery/đọc nguồn đa chiều; loại xác thực theo phiếu được cấp. Năm điều kiện có thể chọn: đúng sandbox/endpoint; driver/build được quản lý; bảo vệ kết nối đã xác nhận; viewer được cấp sẵn; view và số kỳ vọng có sẵn. Không cấp quyền, không ghi nguồn, không publish hoặc chia sẻ ngoài phạm vi. Danh tính nguồn và kết quả thực tế vẫn để chờ kiểm.

**Bài 2:** C100 có các khóa chứng từ D100, D101, D102, D103 trong phạm vi SYN/100/2026. D100 có hai item nên năm dòng chỉ là bốn chứng từ. EUR = 1000 + 250 - 100 + 0 = 1150; USD = 80. D100/C200 khác thành phần COMPANY_CODE của khóa; không được gộp. 1150 và 80 khác đơn vị tiền nên không tạo số 1230 có nghĩa tiền tệ.

**Bài 3:** Thiếu L04 tức thiếu khóa C100/D102/001 theo đầy đủ phạm vi khóa. LINE_COUNT còn 4, số chứng từ còn 3; net không đổi vì tiền dòng bị thiếu bằng 0. Chưa đạt yêu cầu đủ dòng. Kiểm cột/measure và điều kiện visual K1, dùng đầu ra được phép để đối chiếu khóa nguồn đóng góp. Nếu chưa phân biệt được lỗi hiển thị hay lỗi truy vấn, ghi chưa rõ nguyên nhân; không khẳng định nguồn mất chứng từ.

**Bài 4:** Chưa đạt cổng danh tính. Xác minh nguồn trong Data source settings, loại credential và cơ chế quản lý danh tính; xử lý riêng credential nguồn thử nếu phát hiện nhầm theo quy trình được duyệt. Đối chiếu bằng chứng phiên phía nguồn do người quản trị cung cấp với RUN_ID. Số đúng hoặc tên người mở Power BI không thay thế bước này; không gửi mật khẩu qua biên bản.

**Bài 5:** Ca A thêm riêng L11: 6 dòng, 5 chứng từ; EUR 1550, USD 80. Ca B thêm riêng L06: 6 dòng, 5 chứng từ; EUR 1450, USD 80. Cả hai vẫn chỉ C100. Đối chiếu danh tính, tập khóa, ngày/trạng thái của dòng thêm và ma trận công ty giúp phân biệt thay đổi câu hỏi với mở rộng quyền. Không cộng cả L11 và L06 trong một ca.

**Bài 6:** Desktop T02 đạt không xác nhận thiết kế service đúng phạm vi VIEW_S. Nếu nguồn thực thi bằng VIEW_N thì đó là ngữ cảnh C100, không phải bằng chứng về kết quả theo người xem C200. Hỏi: effective identity nào; credential cố định hay SSO và ai xác nhận; kiểm lại nguồn/object/S1 và đường refresh thế nào. Dừng nghiệm thu service, không lọc C200 trên dữ liệu sai ngữ cảnh để tuyên bố đúng, không mở rộng tài khoản nguồn để cả hai thấy đủ rồi bỏ qua thiết kế bảo vệ.

**Bài 7:** Vẫn 5 dòng/4 chứng từ; 4 dòng có tiền. Riêng EUR có 4 dòng, 3 số tiền đã biết; phần biết = 1000 - 100 + 0 = 900. USD vẫn 80. Tổng EUR đầy đủ chưa xác định vì L02 thiếu; 900 chỉ là tổng phần biết. Thay NULL bằng 0 che ngoại lệ và có thể làm người xem coi 900 là số đã duyệt; giữ cờ thiếu, khóa lỗi và trạng thái chưa đủ dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Tên tài khoản đăng nhập Power BI có tự xác định danh tính đọc HANA tại Desktop hoặc service không?
2. Vì sao một view có thể được nhìn thấy trong Navigator nhưng vẫn chưa đọc được đúng phần dữ liệu của viewer?
3. Chọn DirectQuery có tự tạo SSO theo người xem hay không?
4. Vì sao một dòng 0 và một dòng không tồn tại phải có hai cách biểu diễn khác nhau trong hồ sơ?
5. SQL hằng số mục 7 chứng minh được gì, và không chứng minh được gì về quyền?
6. Khi đối chiếu hai người có phạm vi khác nhau, hai tổng có bắt buộc bằng nhau không?
7. Vì sao trước gửi workbook phải kiểm cả dữ liệu đã lưu và nội dung ẩn, dù trang hiện tại đúng công ty?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Không. Phải theo đường xác thực/credential thực sự và bằng chứng phiên nguồn. Desktop và service có thể dùng đường danh tính khác nhau.
2. Khả năng điều hướng metadata, quyền đọc đối tượng và giới hạn dòng là những điều cần phân biệt. Còn phải xác minh ngữ cảnh ngày/trạng thái, danh tính và kết quả khóa/số tiền, không chỉ nhìn tên view.
3. Không. SSO hoặc credential cố định là phần cấu hình đường dịch vụ phải xác nhận riêng; không suy ra từ chế độ lưu trữ.
4. Dòng 0 có khóa và tham gia bộ đếm; không có dòng là thiếu phần tử trong tập kết quả. Net có thể giống nhau nhưng tính đầy đủ khác nhau.
5. Chứng minh phép lọc/tính kỳ vọng trên fixture tổng hợp ở mức logic. Không xác thực người dùng, không chứng minh analytic privilege hoặc kết nối thực tế đã hoạt động.
6. Không. Mỗi người phải khớp kỳ vọng của phạm vi riêng. Tổng khác nhau có thể hoàn toàn đúng; cùng tổng cũng chưa chứng minh cùng tập dòng hoặc cùng quyền.
7. Người nhận có thể tiếp cận dữ liệu không nằm trên trang hiện tại. Phải kiểm toàn bộ artifact được chia sẻ trong phạm vi cần thiết và đúng quyền người nhận, không coi filter/ẩn sheet là biện pháp hạn chế truy cập.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt đúng sandbox, endpoint tham chiếu, object/version và build ứng dụng/driver.
- [ ] Loại xác thực, yêu cầu bảo vệ kết nối và hai viewer thử đã được cấp sẵn.
- [ ] Phiếu không chứa mật khẩu, token hoặc chuỗi kết nối có secret.
- [ ] Từng RUN_ID có bằng chứng danh tính nguồn hoặc được ghi rõ còn chờ.
- [ ] Khoảng ngày, POSTED, S1 và cách giữ tiền tệ thống nhất.
- [ ] K1 giữ đúng khóa đầy đủ, kiểm số lần xuất hiện và amount từng khóa.
- [ ] Dòng 0 L04 không bị quên trong phép kiểm tính đầy đủ của VIEW_N.
- [ ] K2 khớp LINE_COUNT/KNOWN_AMOUNT_COUNT và tổng theo currency.
- [ ] K3 dùng khóa chứng từ đầy đủ, không đếm riêng mã D100 giữa hai công ty.
- [ ] Không có dòng ngoài ma trận người xem; nếu phát hiện đã dừng đọc thêm.
- [ ] Đã phân biệt lỗi dữ liệu, điều kiện truy vấn, hiển thị và quyền, không suy nguyên nhân từ một tổng.
- [ ] Chỉ ghi runtime PASS khi có kết quả quan sát thật trên sandbox được phép.
- [ ] Desktop, service và nhánh Import/refresh có trạng thái riêng, không suy chéo.
- [ ] Tệp bàn giao, nội dung đã lưu/ẩn và người nhận đều đúng phạm vi được duyệt.
- [ ] Không cấp quyền, ghi nguồn, publish hoặc dùng tài khoản rộng hơn để hoàn tất lượt thử.

## Tổng kết

**Kết luận cần đạt:** người học có thể giải thích người nào đọc view nào qua đường nào, vì sao nhận từng khóa và từng số tiền, đồng thời chỉ rõ những gì chưa được kiểm. Thông báo kết nối thành công chỉ mở đầu hồ sơ; quyết định dùng đường đó cho báo cáo phải dựa trên danh tính, phạm vi và bằng chứng số liệu.

## Tài liệu tham khảo

Nguồn chính thức để đối chiếu hành vi sản phẩm theo đúng phiên bản triển khai. Fixture, phiếu RUN_ID, ma trận hai viewer và số nghiệm thu trong bài là thiết kế học tập tự xây dựng, không phải cấu hình SAP hoặc Microsoft đã được triển khai sẵn.

1. [Microsoft Learn: SAP HANA database connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview): connector, driver, lựa chọn kết nối Desktop/Excel và khác biệt khả năng theo host.
2. [Microsoft Learn: DirectQuery for SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-hana): hai cách đọc nguồn HANA và hành vi tổng hợp của đường đa chiều.
3. [Microsoft Learn: Authentication in desktop apps](https://learn.microsoft.com/en-us/power-query/connector-authentication): credential được nhận diện/tái sử dụng và thiết lập cho nguồn cụ thể.
4. [Microsoft Learn: SAP HANA encryption](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/sap-hana-encryption): cấu hình bảo vệ kết nối phù hợp với đường thực tế; không dùng lỗi chứng chỉ làm lý do bỏ bảo vệ.
5. [Microsoft Learn: Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview): danh tính truy vấn tương tác và refresh theo cấu hình SSO được hỗ trợ.
6. [Microsoft Learn: Manage your data source, SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap): credential nguồn và sự tương ứng cấu hình gateway/Desktop; thuộc đường dịch vụ phải kiểm riêng.
7. [SAP Help: Authorizations for Calculation Views](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/authorizations-for-calculation-views): quyền đọc phục vụ báo cáo và bối cảnh loại người dùng.
8. [SAP Learning: Defining Analytic Privileges](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/defining-analytic-privileges_a481fe68-1d01-4eec-bcb9-27e2c1c48724): giới hạn dữ liệu của các người dùng trên calculation view; bài này chỉ kiểm cấu hình đã có, không làm các bước triển khai quyền trong nguồn tham khảo.
9. [SAP Learning: Checking the Output of a Calculation View](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342): ngữ cảnh và danh tính thực thi Data Preview, tránh dùng preview khác quyền làm chuẩn sai cho viewer.
10. [Microsoft Support: Import data from data sources, mục SAP HANA](https://support.microsoft.com/en-us/excel/import-data-from-data-sources-power-query): điều kiện driver và đường nhập dữ liệu vào Excel; không nhầm với DirectQuery của Power BI.
