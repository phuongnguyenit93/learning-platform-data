# Xác minh công cụ tạo KPI và nội dung Fiori được hỗ trợ

> **Trọng tâm:** xác minh công cụ tạo KPI và nội dung Fiori trong đúng sản phẩm, edition và release; một ô KPI xuất hiện trên launchpad chưa chứng minh doanh nghiệp có thể tạo KPI mới bằng đường đó. **Nguyên tắc cốt lõi:** chỉ chấp nhận quyết định khi đã nối được bằng chứng về vòng đời công cụ, loại nội dung, nguồn dữ liệu, quyền truy cập và đường phát hành, đồng thời đối chiếu số liệu theo phạm vi người dùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt công cụ thiết kế KPI, nội dung phân tích được phân phối và ứng dụng chạy lúc người dùng mở báo cáo.
2. Tra cứu theo đúng sản phẩm, edition và release, thay vì dùng tài liệu mới nhất hoặc ảnh chụp giao diện làm bằng chứng duy nhất.
3. Lập hồ sơ xác minh cho một KPI gồm ứng dụng tạo, nguồn, ngữ nghĩa đo lường, quyền, vòng đời nội dung và môi trường đích.
4. Tách lỗi không có quyền, lỗi nguồn dữ liệu và trường hợp chức năng đã bị deprecate khỏi kết luận “SAP không hỗ trợ”.
5. Đưa ra quyết định có điều kiện: được thử nghiệm, cần bổ sung bằng chứng, cần chọn đường khác hoặc chưa được phát hành.

## 1. Bối cảnh và phạm vi xác minh

Trong SAP Data Analytics, bài toán không dừng ở việc tạo được một con số đẹp trên màn hình. Người làm báo cáo phải chỉ ra con số đến từ chứng từ nào, công cụ nào còn phù hợp với hệ thống đang dùng, người nào được xem dữ liệu và điều gì phải kiểm chứng lại sau một đợt nâng cấp. Bài học này tập trung vào quyết định trước khi cấu hình KPI, không thay thế hướng dẫn triển khai cho một tenant cụ thể.

**Sản phẩm thực hành:** một phiếu xác minh công cụ và nội dung, kèm bảng đối chiếu số liệu theo người dùng. Phiếu phải cho người khác tái hiện được kết luận mà không cần dùng tài khoản quản trị của người lập phiếu.

## 2. “Được hỗ trợ” là một kết luận có phạm vi

Câu hỏi “SAP có hỗ trợ tạo KPI này không?” quá rộng. Cần viết lại thành một mệnh đề có thể kiểm tra:

> Trên sản phẩm, edition và release đã xác định, công cụ X cho phép tạo loại nội dung Y, dùng nguồn Z theo cách được công bố; môi trường và tài khoản thử nghiệm đáp ứng điều kiện cần, và đường phát hành được xác định.

Một kết luận tốt tách ít nhất sáu lớp:

| Lớp xác minh | Câu hỏi phải trả lời | Bằng chứng phù hợp | Không được suy ra chỉ từ đó |
|---|---|---|---|
| Khả năng sản phẩm | Release này có chức năng tạo loại nội dung cần dùng không? | Tài liệu SAP đúng release, mục tính năng và giới hạn | Tenant đã được cấu hình đầy đủ |
| Vòng đời nội dung | App, loại report và nguồn đang ở trạng thái nào? | What's New, thông báo deprecation, successor nếu có | Nội dung cũ tự động được chuyển đổi |
| Khả năng triển khai | Các phụ thuộc cần cho app đã có ở môi trường này chưa? | Thông tin triển khai và cấu hình thực tế | Mọi người dùng đều được sử dụng |
| Khả năng thao tác | Người thử có quyền tạo, sửa hay chỉ xem? | Thiết kế quyền và phép thử có kiểm soát | Không có nút Create nghĩa là sản phẩm không hỗ trợ |
| Khả năng dữ liệu | Nguồn được chọn có đúng phạm vi và ý nghĩa không? | Metadata nguồn, hợp đồng đo lường, đối chiếu chứng từ | Nguồn trả số nghĩa là KPI đúng |
| Khả năng vận hành | Nội dung có đường phát hành, người sở hữu và cách kiểm chứng lại không? | Kế hoạch transport/phát hành, kiểm thử tại đích | Preview thành công nghĩa là đã sẵn sàng production |

Các lớp này không thay thế nhau. Một app có trong danh mục SAP nhưng thiếu cấu hình tại tenant là vấn đề khác với một đường tạo report đã bị deprecate. Một app mở được nhưng trả dữ liệu vượt company code lại là lỗi nghiêm trọng dù chức năng tạo KPI vẫn được hỗ trợ.

Cũng không dùng kết luận của bài học để cam kết về giấy phép, hợp đồng hỗ trợ hoặc mức dịch vụ của doanh nghiệp. Khi cần các kết luận đó, phải kiểm tra điều kiện thương mại và phạm vi hợp đồng tương ứng.

### 2.1. Bộ từ vựng để tránh nhầm đối tượng

- **Design time:** lúc người có thẩm quyền định nghĩa hoặc sửa nội dung phân tích.
- **Runtime:** lúc người dùng mở tile, report hoặc drill-down để đọc dữ liệu.
- **KPI:** định nghĩa chỉ tiêu cần theo dõi; không phải mọi con số trên tile đều là một KPI tùy chỉnh được tạo bằng cùng công cụ.
- **Evaluation:** cách biểu diễn KPI với phạm vi lọc, mục tiêu và ngưỡng cụ thể.
- **Tile:** điểm vào hoặc cách trình bày trên launchpad; không phải nguồn cấp quyền dữ liệu.
- **Target mapping:** cấu hình điều hướng đến ứng dụng đích; điều hướng đúng không chứng minh kết quả nghiệp vụ đúng.
- **Predelivered content:** nội dung SAP cung cấp sẵn. Sao chép hay mở được nội dung này không tự chứng minh đường tạo mới tương tự còn được khuyến nghị.
- **Deprecated:** đã được công bố không nên tiếp tục dùng theo hướng hiện tại, có thể còn tồn tại trong giai đoạn chuyển tiếp. Không đồng nghĩa với đã bị xóa ngay.

Trong tài liệu Public Edition 2602, Manage KPIs and Reports tổ chức các đối tượng như group, KPI và report; evaluation xác định lựa chọn dữ liệu cùng mục tiêu, ngưỡng. Không được đồng nhất group quản lý KPI với một nhóm phân quyền dữ liệu. [SAP Help: Manage KPIs and Reports, Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/c00cbf7fe8464663aee830fb6e7eec13.html?locale=en-US&state=PRODUCTION&version=2602.00)

## 3. Đóng băng bối cảnh trước khi tìm công cụ

Ghi thông tin hệ thống vào phiếu trước khi mở tài liệu. Các nhãn dưới đây là trường ghi chép của bài thực hành, không phải tên kỹ thuật bắt buộc của SAP:

```text
Sản phẩm / edition:
Release và mức cập nhật đã xác nhận:
Môi trường / mục đích thử nghiệm:
Nguồn bằng chứng xác nhận release:
Nhu cầu: tạo mới / sửa bản sao / chạy nội dung sẵn có:
Loại kết quả: KPI tile / report / phân tích đa chiều / loại khác:
App ứng viên và App ID:
Nguồn dữ liệu ứng viên, trạng thái sử dụng:
Người thiết kế / người tiêu thụ / người phát hành:
Ngày kiểm tra và chủ sở hữu phiếu:
```

### 3.1. Vì sao edition và release là khóa tra cứu

Public Edition, Private Edition và SAP S/4HANA không phải ba nhãn có thể thay thế cho nhau khi áp dụng hướng dẫn triển khai. Một chức năng xuất hiện trong What's New của một edition chưa đủ để kết luận edition khác cũng có tại cùng thời điểm. Tương tự, tài liệu nói “latest” có thể thay đổi sau khi phiếu được lập.

Trong SAP Fiori Apps Reference Library, cần chọn đúng sản phẩm và phiên bản ứng dụng trong **Implementation Information**. Tài liệu thư viện nêu rằng thông tin mặc định có thể là phiên bản mới nhất của product suite đã chọn; thay đổi phiên bản cũng thay đổi phần **Product Features**. Đây là lý do phải ghi lại lựa chọn, không chỉ lưu một liên kết mở trang chủ. [SAP Help: Detail View and List View](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/d1632a416c914a0bb5aac8105e4806e2.html?locale=en-US&state=PRODUCTION&version=Ship)

**Ví dụ sai:** “Hôm nay tài liệu có tab Review Booklets, vậy mọi hệ thống có Manage KPIs and Reports đều có thể tạo booklet.”

**Cách viết đúng:** “Đã tìm thấy chức năng trong tài liệu của sản phẩm và release A; cần đối chiếu tenant B trước khi kết luận.” Với mọi mục chưa xác minh, dùng nhãn **chưa có bằng chứng**, không tự chuyển thành “không hỗ trợ”.

### 3.2. Phân biệt chứng cứ bên ngoài với quan sát tại tenant

| Loại chứng cứ | Có thể xác nhận | Giới hạn |
|---|---|---|
| Trang SAP đúng sản phẩm và release | Khả năng và điều kiện được công bố | Không biết cấu hình hiện tại của tenant |
| App ID cùng thông tin triển khai | Đúng ứng dụng và các phụ thuộc cần đối chiếu | Không chứng minh người dùng đã được gán đúng quyền |
| Ảnh màn hình có thời điểm, môi trường, tài khoản thử | Điều đã quan sát trong một lần thử | Có thể thiếu bộ lọc, variant, nguồn hoặc thông tin làm mới |
| Kết quả đối chiếu từ chứng từ | Số liệu khớp ở lát cắt đã thử | Không chứng minh mọi trường hợp và mọi vai trò đều đúng |
| Phiếu transport hoặc phát hành đã xác nhận tại đích | Nội dung thực sự tới môi trường đích | Không thay thế kiểm thử quyền và dữ liệu tại đích |

Không ghi mật khẩu, token, dữ liệu khách hàng thật hoặc ảnh chụp chứa thông tin ngoài phạm vi cần chứng minh vào phiếu học tập.

## 4. Tra cứu theo đối tượng, không theo thói quen dùng công cụ

### 4.1. Quy trình tra cứu bốn lượt

**Lượt 1: xác định ứng dụng.** Tìm theo tên và App ID nếu có. Đọc mô tả nhu cầu được giải quyết. Tránh chọn app chỉ vì tên chứa “KPI”, “analytics” hoặc “report”. Một ứng dụng phân tích nghiệp vụ được phân phối sẵn có thể là đích phù hợp hơn một KPI tùy chỉnh.

**Lượt 2: xác định phạm vi triển khai.** Đối chiếu thành phần, yêu cầu cấu hình và nội dung truy cập được công bố cho đúng phiên bản. Thư viện có các vùng thông tin về điều kiện cài đặt, dịch vụ, catalogs, roles và phụ thuộc. Chỉ trích các mục liên quan, không sao chép toàn bộ danh sách thành yêu cầu cấp quyền. [SAP Help: SAP Fiori Apps Reference Library - User Guide](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/5a8c8240cd43410ea3e3ea6cb901dab7.html?locale=en-US&source=redirect)

**Lượt 3: xác định khả năng tạo đúng loại đối tượng.** Đọc hướng dẫn của loại nội dung dự kiến tạo. Kiểm tra trạng thái draft/active, nguồn chấp nhận được và những thao tác chỉ áp dụng cho loại đó. Không lấy hướng dẫn tạo story để chứng minh đường tạo KPI, hoặc hướng dẫn chạy report để chứng minh quyền thiết kế.

**Lượt 4: đọc thay đổi vòng đời.** Tìm deprecation, replacement và giới hạn theo release. Sau đó đối chiếu cấu hình thực tế. Kết luận phải ghi ngày kiểm tra và điều kiện phải kiểm tra lại khi nâng cấp.

### 4.2. Ba ví dụ SAP cho thấy vì sao phải khóa phạm vi

Các ví dụ dưới đây là thông tin sản phẩm đã công bố, không phải kết quả kiểm tra hệ thống của người học:

| Ví dụ chính thức | Kết luận được phép | Kết luận không được phép |
|---|---|---|
| Tài liệu Public Edition nêu việc **tạo Data Analyzer reports** đã deprecated từ 2508, khuyến nghị Multidimensional Reports | Khi chọn đường tạo mới trong phạm vi này phải xem lại lựa chọn | “Mọi Data Analyzer ở mọi sản phẩm đều đã bị bỏ” |
| What's New của SAP S/4HANA và Cloud Private Edition 2025 FPS01 nêu Review Booklet Designer trong Manage KPIs and Reports | Chức năng tạo/sửa booklet cần được kiểm tra theo đúng release và quyền của nó | “Có app F2814 là chắc chắn có toàn bộ designer ở mọi release” |
| What's New Public Edition 2608 thông báo deprecation cho nguồn OData phân tích Sales Order Fulfillment và các đối tượng liên quan | Cần kiểm kê phụ thuộc của nội dung cũ trước khi nâng cấp hoặc tiếp tục đầu tư | “Toàn bộ nguồn OData hoặc toàn bộ KPI đều deprecated” |

Nguồn cho từng hàng: [Manage KPIs and Reports, Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/c00cbf7fe8464663aee830fb6e7eec13.html?locale=en-US&state=PRODUCTION&version=2602.00), [Create Review Booklets, 2025 FPS01](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/87f0fd34dc294e31b35667565efc79ca.html), [Deprecation of OData-Based Data Source for Sales Order Fulfillment Analysis, 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/fd6a72f312a74b6a935d1a2ea741dd26.html?locale=en-US&version=2608.00).

Lưu ý khác biệt ở ví dụ thứ ba: tài liệu nêu nguồn có successor, còn group/KPI/report được phân phối dựa trên nguồn đó deprecated không có successor tương ứng. Vì vậy không viết kế hoạch “đổi tên app là xong”; cần đọc cụ thể đối tượng nào được thay thế và kiểm chứng lại hành vi nghiệp vụ. [SAP Help: Deprecation of OData-Based Data Source for Sales Order Fulfillment Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/fd6a72f312a74b6a935d1a2ea741dd26.html?locale=en-US&version=2608.00)

## 5. Xác minh chuỗi công cụ, nội dung, nguồn và quyền

Một chuỗi chứng minh đầy đủ đi từ nhu cầu tới số liệu nguồn, không bắt đầu và kết thúc ở tile:

```mermaid
flowchart TD
    A["Chốt nhu cầu và hợp đồng KPI"] --> B["Xác nhận sản phẩm edition release"]
    B --> C["Tra app và tài liệu đúng phiên bản"]
    C --> D{"Loại nội dung và nguồn còn phù hợp?"}
    D -->|Chưa đủ bằng chứng| E["Ghi thiếu sót và chưa cấu hình mới"]
    D -->|Không phù hợp| F["Đánh giá đường thay thế theo tài liệu"]
    D -->|Có căn cứ| G["Kiểm tra phụ thuộc và quyền thiết kế"]
    G --> H["Thử tại môi trường được phép"]
    H --> I["Kiểm tra tile và ứng dụng đích"]
    I --> J["Đối chiếu chứng từ theo bộ lọc và người dùng"]
    J --> K{"Đạt tiêu chí số liệu và phân quyền?"}
    K -->|Chưa đạt| L["Khoanh vùng lỗi và thử lại"]
    L --> H
    K -->|Đạt| M["Chuẩn bị hồ sơ phát hành và kiểm thử tại đích"]
```

Sơ đồ này là quy trình xác minh đề xuất cho bài học, không phải một workflow có sẵn mang tên tương tự trong SAP.

### 5.1. Kiểm tra nguồn ở mức đủ để không chọn sai công cụ

Không suy ra từ chữ “CDS” rằng nguồn nào cũng dùng được cho mọi kiểu nội dung. Với nguồn ứng viên, ghi ít nhất:

- Định danh nguồn thật và cách truy cập được tài liệu của đường thiết kế đó chấp nhận.
- Trạng thái được phép sử dụng, mục đích sử dụng và phụ thuộc cần thiết của nguồn trong hệ thống đích.
- Measure, đơn vị tiền, đơn vị đo, quy tắc dấu và mức chi tiết của mỗi bản ghi.
- Bộ lọc bắt buộc, biến, ngày chốt và các giá trị mặc định có thể thay đổi kết quả.
- Quy tắc phân quyền dữ liệu và cách xác minh bằng tài khoản bị giới hạn.
- Khả năng truy về chứng từ đủ để giải thích chênh lệch giữa KPI và hệ thống nguồn.

Nguồn được đọc trong Fiori không mặc nhiên là nguồn trích xuất hợp lệ cho SAP Datasphere, BW/4HANA hoặc một data product trong SAP Business Data Cloud. Đây là các quyết định tích hợp khác; cần xác minh giao diện và mục đích sử dụng riêng. Tương tự, một story SAP Analytics Cloud có con số giống tile chưa chứng minh hai bên dùng cùng nguồn, cùng chế độ kết nối hay cùng thời điểm dữ liệu.

### 5.2. Bốn quyền phải kiểm tra riêng

| Quyền | Phép thử | Bằng chứng đạt |
|---|---|---|
| Mở công cụ thiết kế | Đăng nhập bằng tài khoản thiết kế đã được phê duyệt | Mở đúng app và thao tác cần thử được phép |
| Xem nội dung runtime | Dùng tài khoản người tiêu thụ dự kiến | Tile và đích điều hướng hoạt động trong phạm vi được giao |
| Đọc dữ liệu | Thử company code được phép và ngoài phạm vi | Chỉ có dữ liệu được phép; không lộ qua tổng, bộ lọc hay drill-down |
| Phát hành/transport | Kiểm tra chủ thể chịu trách nhiệm và quy trình tại đích | Có người có thẩm quyền và bằng chứng phát hành khi thực hiện |

Không dùng tài khoản quản trị để kết luận quyền của người tiêu thụ. Không cấp một vai trò rộng chỉ để làm mất lỗi trong thử nghiệm.

Tài liệu **on-premise** về quyền Fiori có yêu cầu riêng cho quản lý analytical applications bằng Manage KPIs and Reports, chẳng hạn `/UIF/FLEX` với `/UIF/KEYU = 'X'`. Đây là ví dụ về quyền thiết kế theo ngữ cảnh triển khai, không phải hướng dẫn áp nguyên mẫu PFCG hoặc đối tượng ABAP cho mọi Public Edition tenant. [SAP Help: General Authorizations Required for SAP Fiori](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/22bbe89ef68b4d0e98d05f0d56a7f6c8/cd6e1b6b87dd423ca491f2cd38b7bf4f.html)

### 5.3. Phân biệt lưu nháp, kích hoạt và nghiệm thu

Lưu một đối tượng không có nghĩa nó đã dùng được tại runtime. Hướng dẫn **Creating a KPI** của Public Edition 2608 nêu KPI mới cần được activate trước khi sử dụng runtime; cấu hình report và tạo application yêu cầu KPI active. Cần đối chiếu hướng dẫn cùng release khi thực hiện, không coi trạng thái active là chứng nhận chất lượng số liệu. [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&state=PRODUCTION&version=2608.500)

Trong bài thực hành này, chỉ quan sát hoặc thay đổi tại môi trường được cho phép. Nếu nhiệm vụ chỉ là xác minh, ghi đề xuất và bằng chứng, không tự kích hoạt, transport hay phát hành nội dung thật.

## 6. Sản phẩm mẫu: hồ sơ quyết định đường tạo tile công nợ quá hạn

### 6.1. Dữ kiện và ranh giới tình huống

Đây là **dữ liệu mô phỏng do bài học xây dựng**, không phải tenant, App ID tùy chỉnh hay số liệu thực của doanh nghiệp. Hệ thống giả định là **SAP S/4HANA Cloud Public Edition 2602**, môi trường chất lượng. Nhu cầu là tạo một KPI tile công nợ quá hạn và mở được bảng chi tiết chứng từ theo cùng phạm vi.

Nhóm nhận hai đề xuất:

- **Đề xuất A:** đánh giá đường KPI trong Manage KPIs and Reports cho nhu cầu theo dõi ngưỡng.
- **Đề xuất B:** làm theo một tài liệu cũ về tạo Data Analyzer report vì “trước đây nhóm đã dùng được”.

Chưa có quyền phát hành production. Manage KPIs and Reports là ứng viên cần xác minh, không phải quyết định tự động chỉ vì tài liệu có app này. Các tên `KPI_AR_OVERDUE_DEMO`, `EVAL_A_DEMO` và `Q_AR_KEYDATE_DEMO` dưới đây chỉ là nhãn trong phiếu học tập, **không phải tên CDS, dịch vụ hay đối tượng SAP được phân phối sẵn**.

### 6.2. Hợp đồng đo lường phải có trước khi chọn nguồn

| Thành phần | Quy ước riêng của bài mô phỏng |
|---|---|
| Câu hỏi nghiệp vụ | Tại ngày chốt, công nợ khách hàng quá hạn còn mở là bao nhiêu? |
| Ngày chốt | 30/11/2026, cuối ngày nghiệp vụ đã thống nhất |
| Phạm vi | Company code A, B; chỉ các khoản phải thu khách hàng thuộc phạm vi bài |
| Điều kiện | Ngày đến hạn trước ngày chốt; khoản còn mở tại ngày chốt |
| Số tiền | Giá trị có dấu: khoản tăng phải thu dương, khoản giảm phải thu âm |
| Đơn vị | Triệu VND; mọi bản ghi dưới đây cùng đơn vị, không có quy đổi tỷ giá |
| Mức chi tiết | Một dòng khoản phải thu; không phải tất cả các dòng Nợ/Có của sổ nhật ký |
| Khóa truy vết | Hệ thống nguồn, client, company code, năm tài chính, chứng từ, dòng |
| Thời điểm nguồn | Ảnh chụp đối chiếu giả định đã cố định cho ngày chốt |
| Tiêu chí đúng | Đúng tập khóa, số dòng và tổng có dấu trong từng phạm vi quyền |

Một khoản được thanh toán sau ngày chốt vẫn có thể phải có trong báo cáo lịch sử tại ngày chốt. Vì vậy không thay điều kiện “còn mở tại 30/11” bằng “hiện đang còn mở”. Không cộng toàn bộ bút toán hai vế rồi kết luận số dư phải thu bằng không.

### 6.3. Bộ dữ liệu đối chiếu

Các dòng sau đều thuộc hệ thống `S-DEMO`, client `100`, năm tài chính `2026`; đều đến hạn trước ngày chốt và còn mở tại ngày chốt theo giả định. Mỗi khóa viết tắt trong bảng là một khóa đầy đủ khi ghép với ba thành phần chung trên.

| Khóa viết tắt: company/chứng từ/dòng | Diễn giải mô phỏng | Số tiền triệu VND |
|---|---|---:|
| A/910001/001 | Hóa đơn A1 | +100 |
| A/910002/001 | Hóa đơn A2 | +50 |
| A/910003/001 | Ghi giảm thuộc phạm vi phải thu A | -20 |
| B/920001/001 | Hóa đơn B1 | +80 |
| B/920002/001 | Khoản tăng phải thu B | +30 |
| B/920003/001 | Khoản giảm phải thu B | -30 |

Kết quả mong đợi:

```text
A: 100 + 50 - 20 = 130 triệu VND; 3 khóa
B: 80 + 30 - 30 = 80 triệu VND; 3 khóa
A và B: 130 + 80 = 210 triệu VND; 6 khóa
```

Hai dòng `+30` và `-30` của B triệt tiêu về tổng, nhưng không được phép biến mất khỏi đối chiếu chi tiết. Tổng đúng với chỉ bốn khóa là **không đạt**. Tiêu chí tập khóa giúp phát hiện lỗi mà phép so sánh một con số không thấy được.

### 6.4. Phiếu bằng chứng của tình huống

Bảng là **kết quả giả định cho bài tập**, không phải phép thử đã được thực hiện trên hệ thống thật:

| Mã | Bằng chứng giả định đã thu thập | Kết luận trong tình huống |
|---|---|---|
| E01 | Chủ hệ thống xác nhận Public Edition 2602 và môi trường chất lượng | Có bối cảnh để chọn tài liệu |
| E02 | Đã đối chiếu Manage KPIs and Reports với tài liệu Public Edition 2602 | Có căn cứ đánh giá đường KPI; chưa chứng minh toàn bộ tenant sẵn sàng |
| E03 | Đã đọc ghi chú deprecation tạo Data Analyzer reports từ 2508 | Không chọn B làm đường tạo mới mặc định |
| E04 | Nguồn ứng viên được kiểm tra về cách dùng; fixture trả đủ sáu khóa và đơn vị triệu VND | Đạt phép thử dữ liệu mẫu, không suy rộng mọi nguồn CDS |
| E05 | Tài khoản thiết kế tạo được bản thử trong phạm vi được giao; người xem không được sửa | Tách được thiết kế khỏi tiêu thụ |
| E06 | Tài khoản chỉ được A thấy ba khóa A; tài khoản tổng hợp thấy sáu khóa; tài khoản không có quyền không đọc được | Đạt ca phân quyền mẫu |
| E07 | Tile và đích mở cùng ngày chốt, cùng phạm vi; đối chiếu kết quả như mục 6.3 | Đạt ca điều hướng và số liệu mẫu |
| E08 | Chưa có phát hành và kiểm thử production | Chỉ đề nghị tiếp tục thử nghiệm, không công bố đã triển khai |

**Quyết định:** tiếp tục pilot đề xuất A với các điều kiện đã ghi. Không chọn đề xuất B chỉ vì nội dung cũ còn chạy. Nếu nhu cầu chuyển thành phân tích đa chiều, đánh giá Multidimensional Reports theo khuyến nghị và yêu cầu thực tế, không giả định nó tự động tái tạo toàn bộ hành vi KPI cũ.

### 6.5. Ngưỡng và người dùng là phần của phép thử

Bài mô phỏng thống nhất chỉ tiêu “càng thấp càng tốt” và hai hồ sơ ngưỡng độc lập:

| Evaluation mô phỏng | Phạm vi được phép | Xanh | Cảnh báo | Đỏ | Kết quả mong đợi |
|---|---|---|---|---|---|
| `EVAL_A_DEMO` | A | Giá trị ≤ 100 | 100 < giá trị ≤ 150 | Giá trị > 150 | 130, cảnh báo |
| `EVAL_AB_DEMO` | A và B | Giá trị ≤ 180 | 180 < giá trị ≤ 220 | Giá trị > 220 | 210, cảnh báo |

Đây là quy tắc nghiệp vụ của bài, không phải các ngưỡng SAP mặc định. Khi cấu hình thật phải kiểm tra cách công cụ biểu diễn ranh giới và thử đúng tại 100, 150, 180, 220 cùng hai phía của mỗi ranh giới. Nếu công cụ không diễn đạt được quy tắc đã thống nhất, ghi lại chênh lệch và giải quyết trước khi phát hành.

Tài khoản chỉ có quyền A không được thấy tổng A+B qua tile, drill-down, giá trị gợi ý bộ lọc hoặc một liên kết khác. Không “sửa” chênh lệch giữa 130 và 210 bằng cách cấp thêm quyền B. Cần xác định rõ evaluation nào được phân phối cho nhóm nào; bộ lọc evaluation không được thay thế cơ chế bảo vệ dữ liệu phía nguồn.

### 6.6. Ba quyết định thiết kế cần giải thích được

1. **Khóa release trước khi chọn đường tạo.** Tài liệu cũ có thể mô tả thao tác từng tồn tại. E01–E03 ngăn nhóm xây mới trên một đường đã deprecated trong bối cảnh bài.
2. **Chấp nhận theo tập khóa và tổng, không chỉ tổng.** Hai dòng triệt tiêu ở B chứng minh tổng 210 chưa đủ phát hiện thiếu chi tiết. Khóa phải giữ thành phần hệ thống và client để tránh nhầm chứng từ giữa các nguồn.
3. **Tách quyền người xem khỏi bộ lọc và quyền người tạo.** Một evaluation lọc A là cấu hình nội dung; phép thử âm với người không có quyền mới giúp phát hiện lộ dữ liệu. Người thiết kế thành công không thể thay thế ca này.

### 6.7. Bản kết luận bàn giao đã điền

Đây là phần đầu ra cuối cùng của ca mô phỏng, dùng cùng E01–E08 và sáu khóa ở trên. Nhãn quyết định là quy ước hồ sơ học tập, không phải trạng thái hệ thống SAP.

| Trường bàn giao | Nội dung đã chốt trong mẫu |
|---|---|
| Nhu cầu và phạm vi | Tạo KPI tile công nợ quá hạn; Public Edition 2602; môi trường chất lượng; ngày chốt 30/11/2026; triệu VND |
| Đường được tiếp tục | Đề xuất A: pilot KPI trong Manage KPIs and Reports; có căn cứ sản phẩm E02 và phép thử mẫu E04–E07 |
| Đường không chọn cho tạo mới | Đề xuất B: không dùng việc report cũ còn chạy để bỏ qua deprecation tạo Data Analyzer reports từ 2508 |
| Tiêu chí dữ liệu đã đạt trong mẫu | A: ba khóa, 130; B: ba khóa, 80; A+B: sáu khóa, 210; so cả tập khóa, không chỉ tổng |
| Tiêu chí quyền đã đạt trong mẫu | Người giới hạn A chỉ đọc ba khóa A tại tile và đích; người tổng hợp đọc sáu khóa; người không được phép không đọc công nợ |
| Kết luận và giới hạn | **ĐỦ CĂN CỨ TIẾP TỤC PILOT — CHƯA ĐƯỢC PHÁT HÀNH PRODUCTION**; E08 còn mở |
| Việc còn phải đóng | Người phụ trách phát hành xác nhận đường đưa nội dung tới đích; người phụ trách quyền chạy phép thử dương/âm; chủ KPI đối chiếu dữ liệu và ngưỡng tại đích trước nghiệm thu |
| Điều kiện chặn | Thiếu khóa dù tổng đúng hoặc lộ dữ liệu B cho người chỉ được A: **TẠM DỪNG PILOT** để xử lý; thiếu bằng chứng release: chưa đủ căn cứ chọn công cụ; riêng E08 chưa đóng thì tiếp tục **CHẶN PHÁT HÀNH**, không tự nâng pilot thành production |
| Điều kiện kiểm tra lại | Nâng cấp release, thay nguồn, đổi đích, đổi quyền hoặc nhận thông báo vòng đời tác động tới phụ thuộc đã dùng |

Bản bàn giao không biến bằng chứng mô phỏng thành kết quả tenant thật. Khi dùng mẫu tại doanh nghiệp, người lập phiếu phải thay E01–E08 bằng bản ghi thực có môi trường, thời điểm, người thử, bộ lọc và kết quả; chỗ chưa thử phải giữ là chưa chứng minh. Nhờ vậy, người duyệt có thể tiếp tục pilot mà không hiểu nhầm rằng quyền phát hành đã được cấp.

## 7. Các nhánh ngoại lệ độc lập

Mỗi nhánh dưới đây bắt đầu lại từ dữ kiện gốc của mục 6, không cộng dồn lỗi giữa các nhánh.

### 7.1. Không có nút tạo

**Quan sát:** người xem mở được report nhưng không thấy thao tác tạo KPI.

**Chưa thể kết luận:** chức năng không được hỗ trợ hoặc cần cài thêm một công cụ khác.

**Cách xử lý:** xác minh đúng app, đúng release, loại người dùng và quyền thiết kế. Nếu tài khoản thiết kế được phê duyệt vẫn không có chức năng, kiểm tra cấu hình và điều kiện của loại nội dung. Chỉ kết luận thiếu hỗ trợ khi có căn cứ sản phẩm tương ứng; ghi “chưa xác định” nếu còn thiếu bằng chứng.

### 7.2. Công cụ còn dùng được nhưng nguồn hoặc nội dung cũ đổi vòng đời

**Quan sát:** công cụ mở bình thường, một nội dung phân phối cũ dùng nguồn đã có thông báo deprecation.

**Cách xử lý:** ghi riêng trạng thái app, nguồn và từng đối tượng phụ thuộc. Đọc release note đúng phạm vi, đánh giá successor hoặc đường nghiệp vụ thay thế. Không tiếp tục nhân bản hàng loạt nội dung cũ chỉ vì app thiết kế chưa bị deprecate; cũng không tuyên bố mọi KPI đều không còn hỗ trợ.

### 7.3. Tile 210 nhưng drill-down chỉ có bốn khóa

**Quan sát:** drill-down thiếu hai khóa `B/920002/001` và `B/920003/001` nhưng tổng vẫn 210.

**Cách xử lý:** kết luận không đạt tính đầy đủ. So sánh tập khóa, bộ lọc và mức chi tiết giữa tile và đích; xác định có phép gộp hoặc loại dòng không đúng hợp đồng hay không. Không chấp nhận chỉ vì tổng trùng. Chưa có bằng chứng rằng công cụ tạo KPI không được hỗ trợ.

### 7.4. Báo cáo hiện tại 190, báo cáo ngày chốt 210

**Dữ kiện riêng:** một khoản giảm 20 được ghi nhận sau 30/11; số còn mở hiện tại theo cùng phạm vi là 190. Trong nhánh này, 210 là kết quả lịch sử đúng theo hợp đồng.

**Cách xử lý:** kiểm tra ngày chốt, logic còn mở tại ngày chốt và thời điểm nguồn. Không sửa công thức bằng cách cộng thêm 20 cố định để khớp mẫu. Nếu hai báo cáo trả lời hai câu hỏi thời gian khác nhau, giải thích khác biệt; nếu cùng hợp đồng mà vẫn lệch, tiếp tục đối chiếu chứng từ.

### 7.5. Người chỉ có quyền A thấy 210

**Quan sát:** tile của người giới hạn A trả 210 hoặc đích cho phép đọc khóa B.

**Cách xử lý:** dừng phân phối nội dung cho nhóm đó và ghi sự cố phân quyền. Kiểm tra cả nguồn, cấu hình tiêu thụ và hành vi runtime bằng tài khoản thử phù hợp. Việc bỏ nút chọn B khỏi giao diện không đủ sửa rò rỉ. Không phát hành cho tới khi phép thử âm đạt.

### 7.6. Sau nâng cấp giao diện vẫn giống nhưng kết quả hoặc đích thay đổi

**Cách xử lý:** lập lại đối chiếu release và vòng đời, kiểm tra các phụ thuộc bị thay đổi, chạy lại dữ liệu mẫu, quyền và điều hướng. Giữ tên tile hoặc ảnh giao diện cũ không phải bằng chứng không có thay đổi. Phiếu cũ là đường cơ sở để so sánh, không phải giấy miễn kiểm thử cho release mới.

## 8. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả đối với quyết định | Cách sửa có thể kiểm chứng |
|---|---|---|
| Tra tài liệu “latest” nhưng tenant ở release khác | Chọn chức năng chưa có hoặc bỏ qua thay đổi liên quan | Ghi release tenant và lựa chọn phiên bản tài liệu |
| Tìm theo tên tile rồi bỏ qua App ID | Nhầm nội dung tiêu thụ với công cụ thiết kế | Ghi tên, ID và mục đích của từng đối tượng |
| Thấy app trong thư viện là kết luận đã dùng được | Bỏ qua phụ thuộc, quyền và cấu hình | Đối chiếu yêu cầu công bố với môi trường thật |
| Đồng nhất deprecated với đã bị xóa | Đánh giá sai rủi ro và kế hoạch chuyển tiếp | Ghi đúng đối tượng, release hiệu lực, successor và điều chưa biết |
| Dùng hướng dẫn on-premise cho Public Edition | Đề xuất quyền hoặc thao tác không đúng ngữ cảnh | Chọn tài liệu đúng edition và cách quản trị tương ứng |
| Cấp vai trò rộng để hết lỗi | Mất khả năng chứng minh quyền tối thiểu, có thể lộ dữ liệu | Chẩn đoán từng lớp và thử theo phạm vi đã phê duyệt |
| Chỉ so tổng tile với tổng report | Bỏ sót mất dòng hoặc nhân bản triệt tiêu nhau | So tập khóa, số dòng, tổng có dấu và bộ lọc |
| Coi ngày làm mới là ngày nghiệp vụ | Nhầm số hiện tại với ảnh chụp tại ngày chốt | Ghi riêng ngày chốt, thời điểm nguồn và thời điểm chạy |
| Coi active hoặc preview là đã nghiệm thu | Đưa nội dung chưa kiểm thử tới người dùng | Tách trạng thái kỹ thuật, kết quả kiểm thử và phê duyệt phát hành |
| Coi nguồn Fiori là giao diện trích xuất dùng chung | Chọn sai đường tích hợp sang nền tảng khác | Kiểm tra giao diện và mục đích sử dụng của từng sản phẩm |

## 9. Bài thực hành

Không cần truy cập tenant để giải các bài dưới đây. Nếu thực hành trên hệ thống thật, chỉ dùng dữ liệu và môi trường được phép, không tự cấp quyền, activate hoặc transport ngoài nhiệm vụ.

### Bài 1. Kết luận từ bằng chứng chưa đủ

Một nhóm dùng Public Edition 2602. Người dùng U mở được một report trên launchpad, nhưng không thấy nút tạo KPI. Nhóm gửi ảnh chụp hướng dẫn on-premise và đề nghị cấp mọi quyền của analytics specialist. Chưa kiểm tra App ID, quyền thiết kế hoặc tài liệu đúng release.

**Yêu cầu:**

1. Viết kết luận tạm thời không vượt quá bằng chứng.
2. Chỉ ra bốn thông tin phải thu thập tiếp.
3. Giải thích vì sao không được dùng phép thử trên U để kết luận sản phẩm thiếu chức năng.

### Bài 2. Tổng đúng có đủ nghiệm thu không?

Ca độc lập dùng ảnh chụp công nợ tại ngày chốt 30/11/2026, cùng đơn vị triệu VND, mọi dòng còn mở và đã quá hạn. Sáu khóa viết tắt cùng thuộc hệ thống S-DEMO, client 100, năm tài chính 2026: A/910001/001 = +100; A/910002/001 = +50; A/910003/001 = -20; B/920001/001 = +80; B/920002/001 = +30; B/920003/001 = -30. Không có khóa khác. Kết quả thử như sau:

| Tài khoản | Phạm vi được phép | Khóa runtime trả về | Tổng runtime |
|---|---|---|---:|
| U-A | Chỉ A | Ba khóa A | 130 |
| U-AB | A và B | Ba khóa A và `B/920001/001` | 210 |
| U-NONE | Không được đọc công nợ | Không có khóa | Không đọc được |

**Yêu cầu:** lập bảng ba tài khoản gồm số dòng/tổng mong đợi và kết luận đạt/không đạt; xác định hai khóa thiếu của U-AB và giải thích vì sao tổng không thay đổi. Với U-NONE, phân biệt không được đọc với số dư nghiệp vụ bằng 0.

### Bài 3. Đọc thông báo vòng đời mà không suy diễn

Nhóm muốn tạo mới Data Analyzer report trên Public Edition 2602, viện dẫn report cũ còn mở được. Tài liệu sản phẩm được cung cấp trong bài nêu tạo Data Analyzer reports deprecated từ Public Edition 2508, khuyến nghị Multidimensional Reports. Nhóm cũng tìm thấy tài liệu Review Booklet Designer của Private Edition/SAP S/4HANA 2025 FPS01.

**Yêu cầu:** viết quyết định cho đường tạo mới; chỉ ra hai điều không thể suy ra từ các bằng chứng này; liệt kê ba kiểm tra trước khi chọn một đường thay thế.

### Bài 4. Có được phát hành không?

Ca độc lập trên Public Edition 2602, môi trường chất lượng, đo công nợ quá hạn còn mở tại 30/11/2026 bằng triệu VND. Nhóm A có ba khoản +100, +50, -20; nhóm B có ba khoản +80, +30, -30; không có khoản khác. U-A chỉ được A, U-AB được A và B, U-NONE không được đọc công nợ. Evaluation A lọc A, càng thấp càng tốt: xanh khi giá trị ≤ 100; cảnh báo khi 100 < giá trị ≤ 150; đỏ khi giá trị > 150.

Tài khoản thiết kế xem evaluation A được 130, màu cảnh báo; U-A cũng thấy 130 trên tile nhưng khi mở đích lại thấy cả sáu khoản và tổng 210. Chưa có kết quả thử U-AB, U-NONE hoặc production. Người phụ trách đề nghị “ẩn cột company code rồi phát hành”.

**Yêu cầu:** viết quyết định chặn/cho phép phát hành và nêu lỗi; lập bảng tiêu chí thử lại cho ba tài khoản, trong đó U-A phải có kết quả mong đợi ở cả tile và đích; ghi ít nhất bốn điều kiện cần đóng và vai trò chịu trách nhiệm trước khi xem xét phát hành lại. Không tự ghi ca chưa chạy thành đã đạt.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một kết quả không có dữ liệu không đủ để khẳng định người dùng không có quyền?
2. Khác nhau thế nào giữa bộ lọc evaluation và cơ chế phân quyền dữ liệu?
3. Một KPI active có chứng minh con số và ngưỡng đúng không?
4. Khi nào phải kiểm tra lại hồ sơ hỗ trợ công cụ dù doanh nghiệp không đổi tên tile?
5. Vì sao phiếu cần ghi cả ngày nghiệp vụ, thời điểm nguồn và thời điểm chạy?

## 11. Đáp án gợi ý và hướng dẫn tự đối chiếu

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### 11.1. Bài 1

Kết luận phù hợp: **chưa đủ bằng chứng về khả năng tạo KPI của tài khoản U và cấu hình tenant; không thể kết luận sản phẩm không hỗ trợ**. Việc U mở được report chỉ chứng minh một hành vi tiêu thụ tại thời điểm đó.

Bốn nhóm thông tin tối thiểu:

1. App ID và loại nội dung report đang mở, đối chiếu với công cụ tạo dự kiến.
2. Tài liệu Public Edition 2602 cho chức năng cần tạo và vòng đời liên quan.
3. Vai trò/quyền thiết kế được phê duyệt cho U hoặc một tài khoản thử thiết kế phù hợp.
4. Các điều kiện cấu hình và nguồn cần thiết, cùng kết quả thử tại môi trường cho phép.

Không cấp quyền hàng loạt từ hướng dẫn on-premise. U có thể là tài khoản chỉ xem; thiếu thao tác tạo có thể đúng thiết kế. Nếu vẫn thiếu chức năng với tài khoản và cấu hình đã đúng, tiếp tục khoanh vùng bằng chứng thay vì suy đoán.

### 11.2. Bài 2

| Tài khoản | Số dòng và tổng mong đợi | Đánh giá kết quả đã cho |
|---|---|---|
| U-A | Ba khóa A; 100 + 50 - 20 = 130 triệu VND | Đạt ca số liệu này; vẫn cần thử không đọc được B qua các đường nằm trong phạm vi kiểm thử |
| U-AB | Sáu khóa A+B; 130 + 80 + 30 - 30 = 210 triệu VND | **Không đạt tính đầy đủ**: thực tế chỉ bốn khóa dù tổng 210 đúng |
| U-NONE | Không có dòng dữ liệu được phép trả; không được đọc tổng công nợ | Phù hợp ca quyền đã nêu; phải lưu bằng chứng từ chối hoặc hành vi an toàn, không ghi thành số dư nghiệp vụ bằng 0 |

Hai khóa thiếu là `B/920002/001` và `B/920003/001`, có giá trị `+30` và `-30`. Bỏ cả hai không làm đổi tổng vì `30 - 30 = 0`. Đó là lý do phải so cả tập khóa và số dòng, không chỉ `210 = 210`.

### 11.3. Bài 3

Không chọn đường tạo mới Data Analyzer report theo tài liệu cũ làm phương án mặc định cho bối cảnh này. Ghi đúng lý do: đường **tạo** đó đã deprecated trong Public Edition từ 2508; đánh giá Multidimensional Reports hoặc lựa chọn đáp ứng nhu cầu bằng tài liệu đúng release.

Không thể suy ra rằng mọi khả năng Data Analyzer trong mọi sản phẩm đã bị xóa. Cũng không thể suy ra rằng Review Booklet Designer của Private Edition/SAP S/4HANA 2025 FPS01 chắc chắn có và được cấp quyền trong tenant Public Edition 2602.

Ba nhóm kiểm tra trước khi chọn đường khác:

1. Đường thay thế có trong đúng edition/release và còn phù hợp về vòng đời không?
2. Loại nội dung, nguồn, bộ lọc và khả năng điều hướng có đáp ứng hợp đồng nghiệp vụ không?
3. Tenant, quyền thiết kế/tiêu thụ, cách phát hành và phép thử dữ liệu có đáp ứng điều kiện không?

Một khuyến nghị của tài liệu không phải bằng chứng tự động di chuyển nội dung cũ hoặc giữ nguyên mọi hành vi cũ.

### 11.4. Bài 4

**Không phát hành.** U-A được phép A nhưng đọc được dữ liệu B qua đích. Đây là lỗi quyền, không phải vấn đề trình bày cột. Ẩn company code vẫn để lộ tổng và các khoản không được phép.

Kết quả mong đợi của U-A: tile 130 theo evaluation A; đích chỉ có ba khóa A, tổng 130, cùng ngày chốt và đơn vị triệu VND. Phải xác định các đường truy cập dữ liệu nằm trong phạm vi triển khai, không chỉ lần bấm tile vừa thử.

Bảng tiêu chí thử lại, **không phải kết quả đã chạy**:

| Tài khoản | Đầu ra phải kiểm chứng | Vì sao |
|---|---|---|
| U-A | Tile evaluation A: 130, cảnh báo; đích: chỉ ba khoản A, tổng 130; không truy được B qua các đường thuộc phạm vi thử | Bộ lọc nội dung và quyền nguồn cùng phải đúng; ẩn cột không bảo vệ số liệu |
| U-AB | Ở phép thử tổng hợp A+B được giao: sáu khoản, tổng 210; nếu chủ động chọn evaluation A thì lát cắt vẫn chỉ A, tổng 130 | Có quyền đọc B không có nghĩa mọi evaluation tự động trả toàn bộ quyền |
| U-NONE | Không đọc được dữ liệu công nợ, kể cả tổng hoặc drill-down; lưu bằng chứng hành vi an toàn | Không được dùng giá trị 0 thay cho kết luận quyền |

Điều kiện trước khi xem xét lại:

1. Người phụ trách phân quyền cùng chủ nguồn xác định và sửa nguyên nhân lộ dữ liệu tại lớp thực sự kiểm soát truy cập.
2. Người kiểm thử thử lại U-A, U-AB và U-NONE; lưu cả phép thử dương và âm, giữ trạng thái chưa chạy cho mọi ca chưa có kết quả.
3. Chủ KPI cùng người kiểm thử đối chiếu tile/đích về tập khoản, số dòng, tổng, bộ lọc, ngày chốt và ngưỡng.
4. Người phụ trách phát hành xác nhận quy trình và thẩm quyền; chỉ xem xét phê duyệt khi ca chất lượng đạt, rồi kiểm thử lại tại đích theo quy trình.
5. Người lập hồ sơ lưu chủ sở hữu lỗi và bằng chứng cho phép tái hiện kết quả, không chỉ ảnh chụp màu cảnh báo.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–5</summary>

### 11.5. Câu hỏi tự kiểm tra

1. **Không có dữ liệu:** có thể do không có nghiệp vụ phù hợp, sai bộ lọc, sai ngày, nguồn chưa sẵn sàng hoặc quyền. Cần dùng fixture có dữ liệu đã biết và so với tài khoản được phép; không suy luận chỉ từ một màn hình trống.
2. **Bộ lọc và quyền:** bộ lọc chọn lát cắt để trả lời câu hỏi; quyền quyết định dữ liệu người đó được phép đọc. Thay đổi hoặc bỏ bộ lọc không được mở rộng quyền.
3. **Active:** là trạng thái kỹ thuật để sử dụng nội dung theo điều kiện của công cụ, không phải kết quả nghiệm thu ngữ nghĩa, số liệu hay bảo mật.
4. **Kiểm tra lại:** khi nâng cấp release, đổi nguồn, đổi loại nội dung/đích, thay cấu hình hoặc quyền có liên quan, hoặc có thông báo vòng đời ảnh hưởng chuỗi phụ thuộc. Tên tile không đủ nhận diện toàn bộ thay đổi.
5. **Ba thời điểm:** ngày nghiệp vụ xác định câu hỏi đo lường; thời điểm nguồn phản ánh dữ liệu đã có; thời điểm chạy là lúc quan sát. Trộn chúng có thể biến chênh lệch thời gian thành một “lỗi số liệu” giả, hoặc che một lỗi thật.

</details>

## 12. Checklist nghiệm thu hồ sơ xác minh

- [ ] Đã ghi sản phẩm, edition, release và môi trường bằng bằng chứng có thể kiểm tra.
- [ ] Đã phân biệt ứng dụng tạo, nội dung phân tích và ứng dụng chạy.
- [ ] Đã xác định App ID hoặc định danh tương ứng; không chỉ dùng tên tile.
- [ ] Tài liệu tham chiếu có phạm vi phiên bản rõ ràng và ngày tra cứu.
- [ ] Đã kiểm tra vòng đời riêng cho app, loại nội dung, nguồn và đối tượng phụ thuộc.
- [ ] Không nhầm deprecated với removed hoặc coi successor là bản chuyển đổi tự động.
- [ ] Nguồn ứng viên đáp ứng cách sử dụng được công bố; không giả định mọi CDS đều phù hợp.
- [ ] Hợp đồng KPI có phạm vi, ngày chốt, measure, đơn vị, dấu, mức chi tiết và khóa truy vết.
- [ ] Quyền thiết kế, tiêu thụ, dữ liệu và phát hành được kiểm tra riêng.
- [ ] Có phép thử âm với người không có quyền hoặc ngoài phạm vi tổ chức.
- [ ] Tile và đích được đối chiếu theo cùng bộ lọc, thời điểm, tập khóa, số dòng và tổng.
- [ ] Ngưỡng có chiều tốt/xấu và ranh giới được kiểm thử, không chỉ xem một màu mẫu.
- [ ] Đã ghi rõ điều đạt, điều chưa chứng minh, người xử lý và điều kiện kiểm tra lại.
- [ ] Không ghi “đã triển khai” khi mới preview, thử tại chất lượng hoặc mới có kế hoạch transport.

## 13. Ghi nhớ để áp dụng

**Chọn công cụ sau khi khóa bối cảnh, không chọn bối cảnh để hợp với công cụ quen dùng.** Một quyết định đủ tốt phải trả lời được: đúng release nào, tạo loại nội dung nào, dựa trên nguồn nào, ai được thao tác và ai được xem, số liệu đối chiếu ra sao, điều gì còn ngăn phát hành.

Nếu thiếu một mắt xích, hãy ghi đúng phần chưa có bằng chứng. Không biến lỗi quyền thành kết luận sản phẩm thiếu hỗ trợ, không biến tổng đúng thành chứng nhận dữ liệu đầy đủ và không biến một tile đang chạy thành lý do tiếp tục xây trên đường đã deprecated.

## Tài liệu tham khảo

Các tài liệu dưới đây dùng cho phạm vi đã nêu trong bài. Khi áp dụng vào hệ thống thật, chọn lại edition/release phù hợp và ghi ngày tra cứu; không lấy chữ “latest” làm phiên bản cố định.

1. [SAP Fiori Apps Reference Library - User Guide](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/5a8c8240cd43410ea3e3ea6cb901dab7.html?locale=en-US&source=redirect): cách sử dụng thư viện để khảo sát và lập kế hoạch triển khai.
2. [Detail View and List View](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/d1632a416c914a0bb5aac8105e4806e2.html?locale=en-US&state=PRODUCTION&version=Ship): lựa chọn phiên bản và các nhóm thông tin của app.
3. [Manage KPIs and Reports — Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/c00cbf7fe8464663aee830fb6e7eec13.html?locale=en-US&state=PRODUCTION&version=2602.00): phạm vi đối tượng phân tích và ghi chú về đường tạo Data Analyzer reports.
4. [Creating a KPI — Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&state=PRODUCTION&version=2608.500): ví dụ về trạng thái và điều kiện sử dụng KPI; không dùng thay hướng dẫn của release khác.
5. [General Authorizations Required for SAP Fiori — SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/22bbe89ef68b4d0e98d05f0d56a7f6c8/cd6e1b6b87dd423ca491f2cd38b7bf4f.html): ví dụ quyền kỹ thuật theo ngữ cảnh on-premise.
6. [Create Review Booklets in Manage KPIs and Reports — SAP S/4HANA và Private Edition 2025 FPS01](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/87f0fd34dc294e31b35667565efc79ca.html): ví dụ khả năng thiết kế nội dung gắn với release và edition cụ thể.
7. [Deprecation of OData-Based Data Source for Sales Order Fulfillment Analysis — Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/fd6a72f312a74b6a935d1a2ea741dd26.html?locale=en-US&version=2608.00): ví dụ cần kiểm tra vòng đời của nguồn và các đối tượng phụ thuộc riêng biệt.
