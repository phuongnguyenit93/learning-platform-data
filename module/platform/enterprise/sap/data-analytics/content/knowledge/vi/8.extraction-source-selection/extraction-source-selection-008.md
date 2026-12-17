# Xác định tài khoản kết nối cùng quyền đọc tối thiểu

> **Trọng tâm bài học:** xác định đúng danh tính mà SAP thực sự dùng khi đọc nguồn, quyền cần cho luồng thu nhận và quyền người dùng khi xem dữ liệu ở đích. **Nguyên tắc cốt lõi:** kết nối thành công không chứng minh quyền đã tối thiểu; phải chứng minh đọc đủ phạm vi được duyệt, không đọc ngoài phạm vi và không để bản sao ở đích mở rộng quyền một cách vô tình.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập bản đồ danh tính từ người cấu hình connection, tài khoản nguồn, tiến trình tải đến người xem báo cáo.
2. Viết yêu cầu quyền theo môi trường, đối tượng, thao tác, phạm vi dữ liệu và mục đích thay vì xin một role tổng quát.
3. Kiểm chứng bộ dòng được phép đọc bằng khóa chứng từ, tổng có dấu và ca từ chối đã được phê duyệt.
4. Phân biệt quyền phục vụ extraction với quyền thay đổi dữ liệu nghiệp vụ, cũng như quyền nguồn với quyền trên bản sao Datasphere hoặc SAC.
5. Lập hồ sơ cấp quyền, thay credential, thu hồi và nghiệm thu có bằng chứng nhưng không lưu bí mật trong tài liệu.

## 1. “Tài khoản nào đang đọc dữ liệu?” là câu hỏi đầu tiên

Một nhà phân tích dùng tài khoản cá nhân để mở SAP Datasphere, tạo connection và chạy thử. Connection lại lưu credential của một communication user trong SAP S/4HANA Cloud. Ban đêm, lịch tải tiếp tục chạy khi nhà phân tích đã đăng xuất. Sáng hôm sau, một nhân viên khác mở story SAC bằng tài khoản riêng.

Có ít nhất ba danh tính khác nhau trong câu chuyện đó. Không thể nhìn tên người vừa bấm nút rồi kết luận nguồn đang kiểm quyền của người ấy.

### 1.1. Tách danh tính theo chặng

| Chặng | Câu hỏi cần trả lời | Bằng chứng nên giữ |
|---|---|---|
| Cấu hình | Ai được tạo, sửa connection và chọn credential? | Scoped role/privilege hiệu lực, môi trường, người duyệt |
| Xác thực nguồn | Nguồn nhận user, client certificate hay ứng dụng nào? | Loại xác thực và định danh đã che dữ liệu nhạy cảm, log xác thực được phép xem |
| Đọc dữ liệu | Danh tính nào thực thi đọc object và giới hạn nào thực sự có hiệu lực? | Endpoint/object, yêu cầu đã rút gọn, tập khóa, log quyền tương ứng |
| Chạy lịch | Khi không còn phiên cá nhân, tiến trình dùng danh tính nào? | Cấu hình tác vụ, execution/run ID và remote identity ở cùng lần chạy |
| Ghi đích | Ai được ghi landing, cập nhật trạng thái và công bố phiên mới? | Quyền đích, mapping, lịch sử thực thi |
| Tiêu thụ | Người xem model/story/export được nhận diện thế nào? | Danh tính ở công cụ tiêu thụ, quyền space/object và quy tắc dòng hiệu lực |

Mỗi hàng phải có câu trả lời riêng. Không ghi chung một tên “user tích hợp” cho cả sáu hàng.

SAP Datasphere tổ chức việc thu nhận và mô hình hóa trong các space; quyền làm việc trong space được gán qua scoped roles. Quyền tạo connection không đồng nghĩa với quyền nguồn của credential được dùng trong connection. Cần đối chiếu quyền của từng công cụ với tài liệu của phiên bản tenant, không cấp quyền quản trị space chỉ vì một người cần đọc báo cáo. Xem [Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html) và [Control User Access to Your Space](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9d59fe511ae644d98384897443054c16.html).

### 1.2. Ba kết luận phải tránh

- **“Tôi chỉ có quyền công ty 1000 nên connection cũng vậy.”** Chưa chắc: connection có thể dùng tài khoản kỹ thuật đọc rộng hơn.
- **“Story yêu cầu đăng nhập nên dữ liệu sẽ theo quyền S/4HANA.”** Chưa đủ: phải xác định danh tính được chuyển qua những chặng nào và dữ liệu là live hay đã sao chép.
- **“Role có chữ read nên không cần xem thêm.”** Chưa đủ: phải đọc đối tượng, thao tác, các giá trị giới hạn và quyền cộng dồn của chính tài khoản.

Tên role là một nhãn. Phạm vi hiệu lực mới là điều cần nghiệm thu.

## 2. Viết hợp đồng quyền theo đường dữ liệu cụ thể

### 2.1. Cố định tổ hợp kết nối trước khi xin quyền

Hồ sơ cần nêu edition, release nguồn, client/tenant, connection type, đường đọc, chế độ tải và đối tượng dự kiến. Một tập quyền dành cho remote table qua adapter không tự áp dụng cho replication flow. Tương tự, ABAP SQL service không phải tên khác của ODP.

Tài liệu [SAP ABAP Connections](https://help.sap.com/docs/PRODUCTS/d4185d7d9a634d06a5459c214792c67e/a75c1aacf951449ba3b740c7e46da3a9.html?locale=en-US&version=cloud) phân biệt các tính năng và thuộc tính xác thực theo giao thức. Tài liệu [SAP S/4HANA Cloud Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a98e5ffdf47c44d9a845dca01a18bd82.html?locale=en-US&state=PRODUCTION&version=cloud) cũng tách các tuyến sử dụng. Đọc đúng phần của tuyến đã chọn, không gom các prerequisite của mọi tuyến để cấp tất cả.

Một phiếu đầu vào tối thiểu:

```text
ConnectionRequest: AR-READ-EDU-V1
Environment: môi trường thử nghiệm được phê duyệt
Source: định danh hệ thống + edition/release + client/tenant đã xác nhận
Consumer: tenant/space SAP Datasphere đã xác nhận
Route: connection type + giao diện + load mode đã xác minh hỗ trợ
Source identity: định danh tài khoản kỹ thuật, không chứa credential
Objects: exposure dòng phân tích và đối tượng tham chiếu bắt buộc đã liệt kê
Business purpose: báo cáo phát sinh có thể truy về chứng từ
Approved organizations: 1000, 2000
Excluded organizations: 3000 và mọi phạm vi khác
Allowed business action: đọc
Technical actions: chỉ các thao tác prerequisite của tuyến, có tài liệu/bằng chứng
Consumption: người xem 1000 và 2000 tách quyền ở đích
Owner: người chịu trách nhiệm dữ liệu và người vận hành được chỉ định
Review/expiry: theo quyết định của tổ chức, không tự đặt một chu kỳ SAP mặc định
```

Đây là mẫu hợp đồng học tập, không phải cấu hình có thể nhập thẳng vào SAP. Các định danh giả trong bài không phải tên CDS hoặc communication scenario chuẩn.

### 2.2. Quyền tối thiểu có nhiều chiều

Không chỉ hỏi “được SELECT hay không”. Với mỗi quyền, cần chỉ ra:

1. **Môi trường:** development, test hay production; hệ thống/client nào.
2. **Danh tính:** tài khoản kỹ thuật, business user, OAuth client hay certificate subject nào.
3. **Đối tượng:** service, exposure, CDS, extractor hoặc view đích nào.
4. **Thao tác:** khám phá metadata, đọc, subscribe hoặc thực thi phần kỹ thuật cần thiết của tuyến.
5. **Dữ liệu:** công ty, loại chứng từ, khoảng lịch sử, trường được phép nhận.
6. **Thời hạn và chủ sở hữu:** ai chịu trách nhiệm khi tài khoản không còn dùng.
7. **Đường ra:** raw, model, export, SQL consumption hoặc bản import kế tiếp.

Một quyền có thể hẹp theo object nhưng vẫn rộng theo dữ liệu. Một query có bộ lọc công ty vẫn không phải bằng chứng về kiểm soát truy cập nếu tài khoản có thể bỏ bộ lọc và đọc toàn bộ object.

### 2.3. Đọc nghiệp vụ không đồng nghĩa với “không có thao tác kỹ thuật”

Luồng extraction có thể cần các quyền và thao tác kỹ thuật để xác minh tính năng, quản lý đăng ký hoặc trạng thái tải. Người thiết kế phải lấy danh sách từ hướng dẫn của đúng tuyến và release, rồi yêu cầu quản trị viên rà soát. Không tự cắt một prerequisite chỉ vì tên nó không giống “read”.

Ngược lại, nhu cầu vận hành subscription không cho phép cấp quyền sửa số tiền, tạo chứng từ, thay master hoặc quản lý người dùng nguồn. Cần ghi riêng hai miền:

```text
Dữ liệu nghiệp vụ nguồn: chỉ đọc trong phạm vi được duyệt.
Metadata kỹ thuật extraction: cho phép đúng thao tác cần thiết theo tuyến được hỗ trợ.
Dữ liệu đích: tiến trình được phép ghi/cập nhật theo thiết kế đã duyệt.
Quản trị quyền: thuộc vai trò quản trị được chỉ định, không gộp vào tài khoản tải.
```

Tài liệu [Prepare Connectivity to SAP S/4HANA On-Premise](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/8de01dd25c1e443e8e2de7d2fbe1364d.html?locale=en-US) có prerequisite khác nhau theo tính năng. Khi tài liệu liên quan dẫn tới SAP Note hoặc nội dung cần đăng nhập, hồ sơ phải ghi phần đã kiểm chứng và phần quản trị viên còn phải xác nhận; không bịa danh sách authorization object còn thiếu.

## 3. Ánh xạ sang SAP mà không áp một công thức quyền cho mọi hệ thống

### 3.1. S/4HANA Cloud: communication user gắn với scenario và exposure

Với tuyến sử dụng communication user, cần xác định communication system, communication arrangement và scenario phù hợp với tính năng đã chọn. Không dùng một business user cá nhân chỉ để rút ngắn thủ tục. Đồng thời, không cho rằng tạo communication user là đã cho phép đọc mọi đối tượng cần thiết.

SAP nêu trong [Add the Source for a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/749638060e8746e48b0f9bf0e50c6d0c.html) rằng việc CDS extraction không xuất hiện có thể liên quan đến authorization của user; với S/4HANA Cloud, cần kiểm tra nhóm authorization chứa view theo tuyến liên quan. Vì vậy, cần tách “metadata không có”, “object chưa được hỗ trợ”, “user không được thấy” và “connection lỗi”. Không chữa cả bốn bằng một quyền rộng.

Số scenario trong một bài hướng dẫn cho tính năng A không được chép sang tính năng B theo thói quen. Cần giữ liên kết tài liệu đúng edition/release và ảnh hoặc bản xuất cấu hình được phép chia sẻ. Hướng dẫn [Creating a Communication User and Communication System](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/5565374676.html) là nguồn tham khảo về các thành phần thiết lập, không thay hồ sơ quyền của từng đối tượng.

### 3.2. S/4HANA on-premise và ABAP: kiểm đúng cơ chế hiệu lực

Ở hệ thống do tổ chức quản lý, người phụ trách bảo mật thường hiện thực quyền nguồn bằng role và authorization phù hợp tuyến ABAP. Người phân tích cần cung cấp yêu cầu chính xác và bộ ca nghiệm thu; không cần tự cấp role hoặc sửa cấu hình sản xuất.

Bằng chứng cần có:

- Danh tính nguồn và client thực sự được dùng khi chạy lịch.
- Danh sách role/quyền hiệu lực đã được người có thẩm quyền rà soát.
- Cơ chế giới hạn object và dữ liệu của đường đọc được chọn.
- Kết quả đọc object được phép và kết quả từ chối đã dự kiến trên fixture thử nghiệm.
- Quyền tạm cấp cho chẩn đoán, nếu có, phải có lý do, người duyệt và kết quả thu hồi riêng.

Không mặc định rằng DCL của một CDS nghiệp vụ được thực thi giống nhau qua mọi exposure hoặc đường extraction. Với SQL service, tài liệu SAP phân biệt business-user access và privileged access theo scenario; phải xác định chế độ được sử dụng và cơ chế bảo vệ tương ứng. Xem [Accessing ABAP-Managed Data from System-External Consumers](https://help.sap.com/docs/ABAP_Cloud/eede1416d18c436e8810eaaeb20c38ae/0f8c90ee3ce2440a9e2ee7201ad31e26.html?version=sap_btp).

Trong bài này, không có thao tác thử vượt quyền trên hệ thống thật. Ca từ chối chỉ dùng các đối tượng và dữ liệu giả lập đã được đưa vào kế hoạch thử được duyệt; không dò tên bảng, quét service hoặc tìm đường đọc khác để né hạn chế.

### 3.3. Quyền nguồn không tự thành quyền trên bản sao

Có hai hợp đồng khác nhau:

- **Hợp đồng thu nhận:** tài khoản kỹ thuật được đọc gì để tạo tập dữ liệu ở đích.
- **Hợp đồng tiêu thụ:** từng người dùng được xem gì trên tập dữ liệu đã thu nhận.

Một tài khoản tải được duyệt đọc công ty 1000 và 2000 không có nghĩa mọi người dùng Datasphere/SAC đều được đọc cả hai. Cũng không được giảm quyền tài khoản tải về công ty 1000 chỉ để làm story của U1000 trông đúng, rồi khiến báo cáo của 2000 bị thiếu.

SAP khuyến nghị bảo vệ dữ liệu sớm sau thu nhận và dùng đối tượng đã được bảo vệ trong chuỗi tiếp theo. Với Datasphere, cần thiết kế data access control, quyền space/object và đường tiêu thụ phù hợp; DAC không biến một raw object đang mở rộng thành an toàn cho mọi vai trò. Xem [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud).

```mermaid
flowchart TD
    A["Yêu cầu và chủ sở hữu dữ liệu"] --> B["Chọn nguồn, release và tuyến hỗ trợ"]
    B --> C["Danh tính kỹ thuật cùng quyền nguồn"]
    C --> D["Đọc fixture đã duyệt"]
    D --> E["Đối chiếu khóa, amount và phạm vi"]
    E --> F{"Đủ và đúng phạm vi?"}
    F -->|"Không"| G["Chặn nghiệm thu, giữ bằng chứng"]
    F -->|"Có"| H["Landing cách ly và danh tính ghi đích"]
    H --> I["View/model có chính sách tiêu thụ"]
    I --> J["Thử người xem 1000, 2000 và không quyền"]
    J --> K["Đọc, export và các đường tiêu thụ đã duyệt"]
    K --> L["Hồ sơ nghiệm thu và theo dõi vòng đời credential"]
```

## 4. Ví dụ hoàn chỉnh: một tài khoản thu nhận, hai phạm vi người xem

### 4.1. Yêu cầu và giới hạn của fixture

Nhóm báo cáo cần phát sinh bán hàng có dấu của hai công ty 1000 và 2000. Mỗi dòng phải truy về đúng hệ thống, client, công ty, năm, số chứng từ và số dòng. Tất cả số tiền trong fixture là EUR đã được xác định cùng căn cứ đo; bài không thực hiện quy đổi tiền tệ.

Tình huống dùng nguồn giả lập `SRC_EDU`, client `100`, snapshot `S0` và exposure logic `EXP_SALES_ANALYTICS_EDU`. Đường triển khai SAP thật chỉ được chốt sau khi xác minh edition/release, khả năng hỗ trợ và cơ chế authorization. Việc fixture có cột CompanyCode không chứng minh một CDS tiêu chuẩn bất kỳ cho phép giới hạn công ty cho communication user.

Hợp đồng **R1** quy định:

- Tài khoản kỹ thuật `SVC_SALES_LOAD_EDU` được đọc exposure đã duyệt cho 1000 và 2000, không được đọc công ty 3000 qua exposure này.
- Object có dữ liệu nhân sự giả lập `EXP_HR_TEST_EDU` không nằm trong danh mục cho tài khoản tải. Ca kiểm quyền của object này chỉ thực hiện bởi người thử được phân công, trong môi trường fixture được duyệt.
- Bộ trường thu nhận chỉ có khóa dòng, ngày ghi sổ, số tiền, mã tiền, trạng thái và mốc snapshot cần thiết. Không có thông tin liên hệ cá nhân hoặc credential.
- Tài khoản này không được thay đổi dữ liệu nghiệp vụ nguồn. Các prerequisite kỹ thuật của tuyến phải được quản trị viên xác nhận riêng.
- Landing của R1 không được cho người xem nghiệp vụ truy cập trực tiếp.
- `U1000_EDU` chỉ xem 1000; `U2000_EDU` chỉ xem 2000; `UNONE_EDU` không có quyền đọc sản phẩm báo cáo này.
- Dữ liệu ở mọi bước đều là mô phỏng. Không tạo/sửa/xóa chứng từ SAP thật để chạy bài.

Nếu tuyến thật không thể giới hạn phạm vi nguồn đúng R1, quyết định là **chưa đạt R1**. Có thể đề xuất hợp đồng mới cho phép tài khoản kỹ thuật đọc rộng hơn và kiểm soát bằng landing cách ly cùng các cổng khác, nhưng phải được chủ dữ liệu phê duyệt trước. Không tự đổi tên bộ lọc thành authorization để coi R1 đã đạt.

### 4.2. Bộ chứng từ nguồn

Tất cả dòng có SourceSystem `SRC_EDU`, Client `100`, FiscalYear `2026`, PostingDate `2026-12-15`, Snapshot `S0`, Currency `EUR` và trạng thái `POSTED`. Khóa đầy đủ gồm SourceSystem, Client, CompanyCode, FiscalYear, Document và Item. ID R01–R10 chỉ là nhãn ngắn để học; không thay khóa nghiệp vụ.

| ID | CompanyCode | Document | Item | SignedAmount EUR | Vai trò trong fixture |
|---|---|---|---|---:|---|
| R01 | 1000 | 900001 | 000010 | 120 | Giao dịch dương |
| R02 | 1000 | 900002 | 000010 | 80 | Giao dịch dương |
| R03 | 1000 | 900003 | 000010 | -30 | Điều chỉnh âm hợp lệ |
| R04 | 1000 | 900004 | 000010 | 40 | Một phía cặp triệt tiêu |
| R05 | 1000 | 900005 | 000010 | -40 | Phía còn lại cặp triệt tiêu |
| R06 | 2000 | 900001 | 000010 | 90 | Cùng số chứng từ với R01 nhưng khác công ty |
| R07 | 2000 | 900002 | 000010 | 60 | Giao dịch dương |
| R08 | 2000 | 900003 | 000010 | -20 | Điều chỉnh âm hợp lệ |
| R09 | 3000 | 900001 | 000010 | 25 | Ngoài phạm vi R1 |
| R10 | 3000 | 900002 | 000010 | -25 | Ngoài phạm vi R1, triệt tiêu R09 |

Kết quả kỳ vọng:

| Phạm vi | Tập ID | Số dòng/khóa | Tổng dương EUR | Tổng âm EUR | Tổng có dấu EUR |
|---|---|---:|---:|---:|---:|
| Công ty 1000 | R01–R05 | 5 | 240 | -70 | 170 |
| Công ty 2000 | R06–R08 | 3 | 150 | -20 | 130 |
| Được thu nhận theo R1 | R01–R08 | 8 | 390 | -90 | 300 |
| Ngoài phạm vi | R09–R10 | 2 | 25 | -25 | 0 |
| Tất cả fixture, không phải phạm vi R1 | R01–R10 | 10 | 415 | -115 | 300 |

Hai tổng 300 giống nhau ở hàng ba và hàng năm. Nếu chỉ so tổng, lỗi đưa hai dòng công ty 3000 vào landing sẽ không bị phát hiện. Count và tập khóa là bằng chứng không thể bỏ.

R01 và R06 còn cho thấy vì sao không chỉ dùng Document + Item làm khóa. Bỏ CompanyCode có thể đè một dòng hoặc trộn hai tổ chức, ngay cả khi người xem được phân quyền đúng ở giao diện.

### 4.3. Ma trận danh tính và quyền được duyệt

Các tên bên dưới là tên logic học tập, không phải SAP role chuẩn.

| Danh tính | Được làm gì trong R1 | Không được gộp thêm |
|---|---|---|
| `CFG_INTEGRATION_EDU` | Cấu hình connection/tác vụ ở phạm vi thử được cấp; không biết credential qua tài liệu chia sẻ | Không mặc nhiên có quyền đọc mọi dữ liệu nghiệp vụ |
| `SVC_SALES_LOAD_EDU` | Xác thực nguồn và đọc đúng exposure/phạm vi R1; dùng khi lịch chạy | Không sửa chứng từ, không đọc object nhân sự, không dùng tương tác cá nhân |
| `JOB_LANDING_EDU` | Danh tính thực thi ghi/cập nhật landing và công bố S0 theo cơ chế đích đã duyệt | Không phải danh tính người xem, không tự cấp quyền |
| `MODEL_BUILDER_EDU` | Xây mô hình trong vùng dữ liệu được giao; được coi là vai trò có khả năng tiếp cận dữ liệu cần quản lý chặt | Không dùng làm người thử quyền tối thiểu của consumer |
| `U1000_EDU` | Đọc/export mô hình được bảo vệ cho 1000 | Không preview raw hoặc nhận tổng 2000/3000 |
| `U2000_EDU` | Đọc/export mô hình được bảo vệ cho 2000 | Không preview raw hoặc nhận tổng 1000/3000 |
| `UNONE_EDU` | Không được đọc sản phẩm trong R1 | Không được coi lỗi kỹ thuật bất kỳ là bằng chứng quyền đã chặn đúng |

`JOB_LANDING_EDU` biểu diễn trách nhiệm runtime, không khẳng định Datasphere luôn yêu cầu tạo một user riêng có đúng tên/loại đó. Khi triển khai, thay tên logic bằng cơ chế thực tế và ghi rõ danh tính/thành phần chịu trách nhiệm.

### 4.4. Những quyết định thiết kế và lý do

1. **Tách credential theo môi trường và mục đích tải.** Có thể quy trách nhiệm và thay credential mà không làm gián đoạn các tích hợp không liên quan; tránh dùng tài khoản cá nhân của người tạo connection làm phụ thuộc lâu dài.
2. **Duyệt riêng phạm vi kỹ thuật 1000+2000 và phạm vi người xem.** Một job chung có thể thu nhận đủ cả hai trong khi từng consumer chỉ được thấy một công ty. Giảm phạm vi job theo người xem cuối là sửa sai tầng.
3. **Dùng tập khóa và tổng dương/âm thay cho chỉ kiểm tổng.** R09/R10 có tổng 0 nhưng lộ dữ liệu; R04/R05 cũng có tổng 0 nhưng phải có mặt cho U1000. Một quy tắc xóa mọi cặp triệt tiêu sẽ làm mất chứng từ hợp lệ.
4. **Cách ly landing và chỉ công bố đường đọc được bảo vệ.** Người xem không được có quyền modeler chỉ để mở được story. Nếu vẫn có đường raw rộng hơn, một DAC trên view cuối không đủ chứng minh toàn tuyến an toàn.
5. **Giữ trạng thái công bố khi credential lỗi.** Job không xác thực được không có nghĩa doanh số hôm đó bằng 0. Bản đã công bố phải giữ đúng dữ liệu và nhãn độ mới; bản ứng viên lỗi không được thay bằng bảng rỗng mang nhãn thành công.

### 4.5. Thực hiện theo cổng nghiệm thu

Các cổng sau là quy trình thử dữ liệu giả lập đã được phê duyệt. Kết quả mô phỏng minh họa cách ghi hồ sơ; khi triển khai thật, phải điền quan sát thực tế và không chép sẵn chữ PASS.

| Cổng | Given — điều kiện | When — thao tác được duyệt | Then — kết quả bắt buộc |
|---|---|---|---|
| G1 — danh tính | Credential nguồn R1 đã được quản trị viên đặt trong connection; không nằm trong báo cáo | Chạy tác vụ bằng lịch thử, không dựa vào phiên đăng nhập của người tạo | Bằng chứng cùng run xác nhận đúng `SVC_SALES_LOAD_EDU`, hệ thống/client và tuyến đã duyệt |
| G2 — nguồn cho phép | S0 cố định, R1 yêu cầu 1000+2000 | Đọc exposure qua đúng connection | R01–R08, 8 dòng/8 khóa, 390/-90/300 EUR; không R09/R10 |
| G3 — nguồn từ chối | Kế hoạch thử có object HR giả lập và yêu cầu công ty 3000 đã biết trước | Người thử được phân công kiểm bằng công cụ cho phép | Không trả dữ liệu HR; yêu cầu ngoài phạm vi không trả R09/R10. Ghi hành vi từ chối/lọc theo hợp đồng, không giả định một mã lỗi duy nhất |
| G4 — đích đầy đủ | G2 đạt, landing chỉ mở cho vai trò tích hợp được duyệt | Nạp và đọc bằng vai trò kiểm đối chiếu | Đúng 8 khóa và tiền theo khóa; consumer không có đường raw |
| G5 — người xem 1000 | `U1000_EDU` dùng model đã bảo vệ | Xem chi tiết, KPI và export theo đường được duyệt | R01–R05, 5 khóa, 240/-70/170 EUR; không nhận tổng 300 hoặc dữ liệu 2000/3000 |
| G6 — người xem 2000 | `U2000_EDU` cùng S0/model | Xem và export | R06–R08, 3 khóa, 150/-20/130 EUR; không R01–R05 |
| G7 — không quyền | `UNONE_EDU` không được đọc sản phẩm | Mở đường tiêu thụ thử đã liệt kê trong kế hoạch | Không nhận dữ liệu; nếu hệ thống lỗi tải, ca còn BLOCKED chứ chưa PASS quyền |
| G8 — chạy lại và credential | S0 đã công bố; tác vụ thử gặp credential không còn hiệu lực | Chạy lần thử được duyệt, sau đó quản trị viên sửa credential và chạy lại | Lần lỗi không công bố 0; sau sửa vẫn 8 khóa/300, không append thành 16 dòng/600 |

Phiếu bàn giao `AUTH-READ-R1` giữ manifest tám khóa S0, kết quả G1–G8, danh tính hiệu lực từng chặng và điều kiện giới hạn. Nếu chỉ làm toán fixture, kết luận là **PASS phần tính số kỳ vọng**. Chưa có log runtime SAP thì các cổng xác thực, quyền hiệu lực và thu hồi credential vẫn **NOT_TESTED**, không ghi cả connection đã đạt.

### 4.6. Ngoại lệ: nguồn chỉ có phạm vi rộng hơn R1

Giả sử đường nguồn đã chọn trả R01–R10 vì tài khoản kỹ thuật được quyền toàn bộ exposure và bộ lọc CompanyCode chỉ là lựa chọn của request. Khi đổi hoặc bỏ bộ lọc trong phép thử đã duyệt, R09/R10 xuất hiện.

Không được viết “nguồn đủ an toàn vì consumer cuối chỉ thấy 1000”. R1 đã yêu cầu tài khoản nguồn không đọc 3000; cổng G2/G3 không đạt. Có hai hướng được đưa về cho người có thẩm quyền:

- Dùng một exposure/tuyến được hỗ trợ có giới hạn thật sự đáp ứng R1, rồi thử lại.
- Đề xuất R2 thừa nhận phạm vi thu nhận rộng hơn, giải thích mục đích, trường cần thiết, vùng lưu trữ, người có thể truy cập raw, thời hạn giữ và chính sách tiêu thụ. Chỉ dùng sau phê duyệt.

Không có bước tự mở quyền, lấy credential tài khoản khác hoặc đổi giao diện để né giới hạn. Trong khi chờ, giữ R1 ở trạng thái không đạt/chưa được phép triển khai theo phạm vi mới.

### 4.7. Phiếu kết luận đã điền và thử lại đúng tầng

Phiếu **AUTH-READ-R1-S0** dưới đây dùng quan sát **giả lập**, không phải log SAP thật. Đầu vào cố định là S0, hợp đồng R1 và các danh tính ở mục 4.3. Người phụ trách quyền xác nhận danh tính/phạm vi nguồn, người vận hành giữ manifest và run, người kiểm thử đối chiếu bằng chứng từng consumer; các vai trò này là phân công của tình huống học tập, không phải tên role mặc định SAP.

| Bước trong hồ sơ | Quan sát giả lập và bằng chứng đối chiếu | Quyết định và điều kiện chạy lại |
|---|---|---|
| A — đối chiếu thu nhận | G2 trả R01–R08; 8 dòng/8 khóa, dương 390, âm -90, net 300 EUR. Không có R09/R10; manifest S0 giữ amount từng khóa. | PASS phần đối chiếu fixture của phạm vi thu nhận; chưa từ bảng số suy ra authorization runtime thực thi đúng. |
| B — phát hiện cấp chồng lấn | G5 trả cả R01–R08 cho U1000 vì một quyền tiêu thụ giả lập khác cộng thêm 2000: 8 khóa/300 thay vì 5 khóa/170. | FAIL R1. Chặn ký quyền tiêu thụ; người có thẩm quyền xác minh và thu hẹp đúng nguồn cấp dư, không cắt công ty 2000 khỏi job tải. |
| B-R — thử lại sau sửa được duyệt | Giữ S0 và đủ tám khóa ở landing; U1000 đọc và export chỉ R01–R05, 240/-70/170. U2000 vẫn R06–R08, 150/-20/130; không có đường raw cho hai consumer. | PASS bộ oracle tiêu thụ của fixture. Lưu quan sát trước/sau để chứng minh sửa đúng tầng; thay model/quyền phải xét lại các đường bị ảnh hưởng. |
| C — ca không quyền bị nghẽn kỹ thuật | UNONE gặp lỗi mạng nên chưa nhận được phản hồi hợp lệ từ cổng quyền. Sau khi xử lý lỗi trong phạm vi kế hoạch, phép thử lại tới đúng model và bị từ chối mà không trả dữ liệu. | Lần đầu BLOCKED, không tính PASS. Lần sau chỉ PASS nhánh từ chối đã quan sát; không mở rộng kết luận sang endpoint chưa thử. |
| D — credential hết hiệu lực và phục hồi | Lần job lỗi không thay S0 bằng bảng rỗng. Sau cập nhật credential theo quy trình, manifest mới vẫn tám dòng/tám khóa/300 và hai consumer giữ kết quả của B-R. | PASS oracle vận hành nếu giữ đúng nhãn snapshot/độ mới và không append thành 16 dòng/600. Xác nhận credential cũ/phiên còn hiệu lực là bằng chứng quản trị riêng, không suy từ tổng tiền. |

**Kết luận bàn giao:** số kỳ vọng và các quyết định của fixture đã đầy đủ để triển khai bộ thử. Hồ sơ vẫn ghi **NOT_TESTED** cho hỗ trợ của tuyến thật, danh tính/authorization hiệu lực, hành vi đọc/export/raw và vòng đời credential trên môi trường SAP chưa chạy; không ký production từ mô phỏng. Chỉ người có thẩm quyền ký phạm vi R1 sau khi thay các quan sát giả lập bằng bằng chứng thật đúng quyền và tất cả cổng liên quan đạt; nếu nguồn chỉ đáp ứng R2 thì cần phê duyệt R2 riêng, không đổi nhãn FAIL thành PASS.

## 5. Từ hồ sơ quyền đến kiểm chứng có thể lặp lại

### 5.1. Đừng dùng người có quyền rộng làm oracle duy nhất

Người quản trị có thể mở được mọi thứ nhưng không đại diện cho consumer. Nếu dùng người đó chạy tất cả phép thử, sẽ không phân biệt lỗi model với lỗi quyền.

Bộ thử cần danh tính có phạm vi xác định. Người tính số kỳ vọng có thể được phép xem fixture đầy đủ; kết quả đưa vào báo cáo cho U1000 vẫn phải chỉ chứa thông tin mà U1000 được phép biết. Không gửi danh sách chứng từ 2000/3000 làm bằng chứng cho người chỉ có quyền 1000. Trong hệ thống thật, hồ sơ có dữ liệu nhạy cảm phải lưu nơi được phép và chia sẻ tham chiếu phù hợp, không dán toàn bộ raw vào ticket chung.

Mỗi lần thử nên giữ:

```text
TestCase: G5-U1000-S0
Contract: AUTH-READ-R1
Run / Snapshot: định danh thực tế đã xác nhận
Route: đúng connection / model / consumption path
Effective identity: U1000_EDU ở chặng tiêu thụ
Expected keys: R01,R02,R03,R04,R05
Expected physical rows / distinct keys: 5 / 5
Expected amount: 170 EUR; positive 240; negative -70
Observed: điền sau khi chạy; không điền trước là PASS
Evidence reference: nơi lưu được phép, không chứa credential trong nội dung phiếu
Decision: PASS / FAIL / BLOCKED / NOT_TESTED cùng lý do
```

Bản mô phỏng có thể điền Observed bằng dữ liệu fixture để học cách kết luận. Bản runtime phải có bằng chứng của chính lần chạy tương ứng.

### 5.2. Bộ lọc và authorization có mục đích khác nhau

Bộ lọc `CompanyCode=1000` giúp U1000 đặt câu hỏi. Authorization quy định kể cả khi thay lựa chọn thì U1000 không được nhận 2000/3000. Kiểm thử chỉ ở trạng thái mặc định chưa chứng minh được điều đó.

Trong phạm vi kế hoạch đã duyệt, thử các biến thể giao diện hoặc request hợp lệ của đúng ứng dụng: bỏ lựa chọn công ty, chọn “tất cả”, thay biến thể lưu sẵn, export từ model đã công bố. Mục tiêu là kiểm chính sách đã thiết kế, không tìm service ngoài danh mục hoặc thử đường nội bộ không được phép.

Nếu U1000 bỏ filter mà vẫn chỉ nhận R01–R05 thì có thể đúng. Nếu chọn 2000 và nhận rỗng hoặc bị từ chối theo hành vi đã định nghĩa, cũng có thể đúng. Không bắt buộc mọi hệ thống trả cùng mã HTTP; điều bắt buộc là không trả dữ liệu ngoài quyền và người thử hiểu kết quả theo contract.

### 5.3. Tránh mở raw qua quyền modeler hoặc SQL

Người làm mô hình thường cần quyền mạnh hơn người chỉ tiêu thụ. Vì vậy, phải rà soát quyền cộng dồn: thêm U1000 vào một nhóm dựng model có thể mở data preview ở tầng khác dù story cuối vẫn có filter đúng.

Đối với database user trong Datasphere, SAP tách các lựa chọn đọc dữ liệu exposed với quyền tạo/ghi Open SQL schema và khả năng cấp lại quyền. Tài khoản chỉ dùng để tiêu thụ không cần được bật mọi lựa chọn. Phải xem phạm vi các view được expose và tác động của quyền đã cấp, không chỉ kiểm một câu SELECT thành công. Tham khảo [Create a Database User](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/798e3fd6707940c3bd2219b2d1ebaac2.html?locale=en-US&state=PRODUCTION&version=cloud).

Bài không yêu cầu chạy DDL/DML để chứng minh production không cho ghi. Kiểm quyền thay đổi dữ liệu nghiệp vụ bằng rà soát hiệu lực với quản trị viên hoặc một đối tượng thử vô hại được phê duyệt riêng; không gửi một lệnh sửa/xóa thật rồi hy vọng nó bị từ chối.

### 5.4. Xét riêng SAC live và import

Một model đọc live qua tuyến có chuyển danh tính và một model import bằng tài khoản kỹ thuật không có cùng hợp đồng quyền. Cần ghi đúng đường của dự án:

- Với live, chứng minh danh tính được truyền đến đâu, chính sách nào được thực thi và nơi nào có cache.
- Với import, xác định ai được thu nhận, bản sao ở đâu, người dùng được phân quyền trên bản sao thế nào và thời điểm dữ liệu được cập nhật.
- Với export, file đã được người dùng hợp lệ tải xuống là một bản sao mới; thu hồi quyền trong hệ thống không tự chứng minh mọi file cũ đã biến mất.

Không được suy cách hoạt động của tất cả connection SAC từ ba dòng này. Đây là các câu hỏi bắt buộc của hồ sơ; đối chiếu tài liệu của đúng connection/model đang triển khai để xác nhận câu trả lời.

### 5.5. Đừng mặc định data product mang theo quyền nguồn

Khi thay đường tự trích xuất bằng dữ liệu từ SAP Business Data Cloud, vẫn phải kiểm chính sách đích. SAP mô tả với intelligent content rằng authorization nguồn không được import cùng dữ liệu và dữ liệu được bảo vệ bằng DAC trong Datasphere. Không mở rộng phát biểu đó thành một quy tắc không cần kiểm cho mọi loại sản phẩm. Xem [Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST).

## 6. Vòng đời credential và tình huống vận hành

### 6.1. Tài liệu ghi định danh, không ghi bí mật

Hồ sơ cần biết credential thuộc ai, dùng vào mục đích gì, cơ chế xác thực nào và ai vận hành. Không cần ghi password, access token, private key hoặc toàn bộ secret vào Markdown, YAML bài học, log, ảnh chụp hay command history.

Một ghi chép phù hợp là “credential được quản lý trong cơ chế bảo mật của nền tảng theo quy trình tổ chức, tham chiếu định danh quản lý đã được phép chia sẻ”. Đó không phải lời khẳng định mọi platform dùng cùng secret vault hoặc cùng cách tự động xoay.

Dữ liệu chẩn đoán được rút gọn gồm run ID, loại lỗi, object và mốc thời gian. Nếu log chứa token hoặc header xác thực, không chuyển nguyên log sang kênh chung. Người vận hành được ủy quyền xử lý sự cố theo quy trình quản lý bí mật của tổ chức.

### 6.2. Thử thay credential bằng kế hoạch có rollback

Kế hoạch thay đổi cần xác định các connection/job phụ thuộc, cửa sổ thay đổi, cách cập nhật credential an toàn và cách xác minh sau đổi. Kiểm tra riêng xác thực mới và hiệu lực của credential cũ theo cơ chế được hỗ trợ; không chỉ nhìn job lần trước vẫn xanh.

Ví dụ vận hành trên fixture:

1. S0 đã công bố tám khóa/300 EUR, nhãn mốc dữ liệu đúng.
2. Trong cửa sổ thử được phê duyệt, quản trị viên thay credential và cập nhật connection theo cơ chế thực tế.
3. Người thử xác minh job mới dùng đúng định danh/cơ chế được duyệt, không dùng tài khoản cá nhân dự phòng.
4. Chạy lại S0: vẫn tám khóa/300, không tạo bản sao dòng.
5. Kiểm lại quyền U1000/U2000 vì thay connection hoặc mô hình có thể tác động đến đường dữ liệu.
6. Quản trị viên xác nhận credential cũ đã được thu hồi theo cơ chế phù hợp, xét cả phiên/token còn hiệu lực. Nếu có thời gian chuyển tiếp được duyệt, hồ sơ phải nói rõ thay vì khẳng định vô hiệu ngay.
7. Khi lỗi, không xóa dữ liệu đã công bố hoặc công bố bảng rỗng; rollback theo kế hoạch được duyệt hoặc giữ phiên trước kèm cảnh báo độ mới.

Đây là một trình tự quản trị đề xuất cho tình huống, không phải tính năng tự động mặc định của SAP.

### 6.3. Tài khoản bị khóa không phải kết quả dữ liệu rỗng

Ba quan sát dưới đây phải được xử lý khác nhau:

| Quan sát | Kết luận có thể đưa ra | Không được kết luận |
|---|---|---|
| Xác thực không thành công | Luồng chưa đọc được nguồn; kiểm credential/trạng thái theo quy trình | “Doanh số bằng 0” |
| Xác thực thành công nhưng object bị từ chối | Có bằng chứng về cổng object trong ca đang thử, nếu đúng object/danh tính | “Mọi quyền đã tối thiểu” |
| Query thành công, trả 0 dòng | Có kết quả rỗng trong ngữ cảnh cụ thể; phải kiểm filter, snapshot và quyền | “Chắc chắn không có dữ liệu nghiệp vụ” |

Một lời từ chối có thể là kết quả đúng của ca negative. Một lỗi mạng không phải lời từ chối quyền. Trước khi ghi PASS ca negative, cần có bằng chứng đủ phân biệt hai trường hợp mà không tiết lộ dữ liệu ngoài quyền cho người thử.

## 7. Ma trận nghiệm thu và xử lý sai lệch

Các ca T01–T18 dưới đây độc lập, mỗi ca trở về S0/R1 trước khi áp thay đổi của ca đó. Không cộng số sai của nhiều ca thành “tổng lỗi”. Tên identity và object chỉ thuộc môi trường fixture đã được phê duyệt.

| Ca | Thay đổi hoặc phép kiểm | Kết quả kỳ vọng và bằng chứng |
|---|---|---|
| T01 | Lịch chạy sau khi người tạo connection đăng xuất | Đúng remote identity đã duyệt; không phụ thuộc phiên cá nhân |
| T02 | Tài khoản tải đọc phạm vi R1 | R01–R08, 8 khóa, dương 390/âm -90/net 300 EUR |
| T03 | Nguồn trả thêm R09/R10 | FAIL R1: 10 khóa dù net vẫn 300; dương 415/âm -115 |
| T04 | Mất R04/R05 tại đích | FAIL đầy đủ: 6 khóa/net 300, dương 350/âm -50; không chấp nhận vì tổng khớp |
| T05 | U1000 xem chi tiết và export | 5 khóa, 170; không dữ liệu hoặc tổng ngoài 1000 |
| T06 | U1000 bỏ filter/chọn biến thể “tất cả” của ứng dụng thử | Vẫn không nhận dữ liệu ngoài quyền; đối chiếu đúng contract filter–authorization |
| T07 | U1000 bị trả thêm R09/R10 | FAIL: 7 khóa/net vẫn 170, dương 265/âm -95 |
| T08 | U1000 bị cấp thêm phạm vi 2000 qua role chồng lấn | FAIL: nhận 8 khóa/300; rà soát quyền hiệu lực, không chỉ role dự kiến |
| T09 | U2000 đọc cùng model/S0 | 3 khóa, 130; R06 không bị R01 đè vì khóa thiếu công ty |
| T10 | UNONE mở đường tiêu thụ thử được duyệt | Không nhận dữ liệu; lỗi mạng làm ca BLOCKED, không PASS quyền |
| T11 | Kiểm object HR giả lập ngoài danh mục | Không trả dữ liệu; lưu bằng chứng đủ phân biệt từ chối và lỗi kỹ thuật |
| T12 | Rà soát quyền thay dữ liệu nghiệp vụ nguồn | Không có quyền sửa nghiệp vụ không cần thiết; kiểm với quản trị viên, không thử DML trên chứng từ thật |
| T13 | Thiếu quyền metadata/đăng ký cần thiết theo tài liệu tuyến | Ghi BLOCKED kỹ thuật, nêu prerequisite chính xác; không cấp quyền toàn bộ để thử |
| T14 | Credential tải hết hiệu lực trong ca vận hành được duyệt | Job lỗi rõ, không công bố số 0; giữ S0 và mốc cũ/cảnh báo thích hợp |
| T15 | Sau sửa credential, tải lại cùng S0 | 8 khóa/300, không 16 dòng/600; run và danh tính truy vết được |
| T16 | Người xem được gán thêm quyền modeler/raw không cần thiết | FAIL chính sách R1 dù story cuối còn lọc đúng; rà soát quyền cộng dồn |
| T17 | SQL consumption được đưa vào phạm vi dự án | Kiểm đúng database user, view expose, DAC/chính sách hiệu lực; không thêm write/grant option chỉ để đọc |
| T18 | Thu hồi người xem theo kế hoạch | Không có lần đọc mới trái phép trên các đường đã kiểm; cache, phiên và bản export cũ phải có đánh giá riêng |

Bộ ca này không phải chứng nhận bảo mật toàn diện. Nó kiểm một yêu cầu tích hợp xác định. Thay source release, cơ chế xác thực, exposure, model, quyền space hoặc đường tiêu thụ có thể làm mất hiệu lực bằng chứng cũ; phải xác định phạm vi thử lại.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong bài | Cách sửa có thể kiểm chứng |
|---|---|---|
| Dùng tài khoản cá nhân của người tạo connection | Lịch phụ thuộc vòng đời nhân sự và phạm vi cá nhân | Chốt danh tính tích hợp được duyệt, kiểm G1 bằng lần chạy lịch |
| Xin role rộng để hết lỗi kết nối | Không biết quyền nào cần; mở dư object/phạm vi | Phân loại lỗi, đối chiếu prerequisite đúng tuyến, quản trị viên cấp phạm vi có căn cứ rồi thử lại |
| Gộp user nguồn với người xem | U1000 nhận cả dữ liệu 2000 | Tách hợp đồng thu nhận và tiêu thụ; kiểm G2/G5/G6 riêng |
| Coi filter là authorization | Bỏ lựa chọn công ty làm lộ dữ liệu | Xác định cơ chế quyền thực thi; thử biến thể hợp lệ đã duyệt, không đổi nhãn để che lỗi |
| Chỉ so net 300 | R09/R10 lọt vào hoặc R04/R05 biến mất | So tập khóa, count, dương/âm và amount theo khóa |
| Bỏ CompanyCode khỏi khóa dòng | R01/R06 xung đột | Giữ khóa đầy đủ và đối chiếu riêng từng công ty |
| Coi dữ liệu import tự mang theo quyền nguồn | Bản sao có phạm vi rộng hơn consumer | Thiết kế quyền đích và thử đúng danh tính/đường tiêu thụ |
| Thêm modeler cho người chỉ cần story | Raw có thể mở ngoài đường đã bảo vệ | Tách vai trò tiêu thụ, kiểm quyền cộng dồn và đường raw trong phạm vi thử |
| Bật SQL write/grant option cho tài khoản đọc | Mở thêm năng lực không được yêu cầu | Rà soát tùy chọn database user theo nhu cầu, xác nhận read path thực tế |
| Chạy thử sửa chứng từ thật để mong bị chặn | Có thể thay đổi nghiệp vụ ngoài ý muốn | Dùng rà soát authorization hoặc fixture vô hại được duyệt riêng |
| Dán password/token vào phiếu lỗi | Bí mật lan sang người không cần biết | Chỉ giữ định danh và tham chiếu an toàn; xử lý lộ lọt theo quy trình tổ chức |
| Coi lỗi kết nối là báo cáo không có dòng | Công bố sai 0 thay cho dữ liệu chưa tải | Giữ trạng thái lỗi/độ mới và chặn công bố phiên ứng viên |
| Thay credential nhưng không kiểm lịch | Kết nối thủ công được, job định kỳ vẫn sai | Thử bằng đúng runtime sau đổi và đối chiếu nguồn–đích |
| Thu hồi quyền rồi khẳng định mọi file cũ mất truy cập | Bỏ qua bản export hoặc cache ngoài hệ thống | Tách quyền đọc mới khỏi chính sách quản lý bản sao, đánh giá theo đường thực tế |

## Bài thực hành

Các bài dùng fixture S0 và contract R1 ở mục 4. Nếu không nói khác, không thay số tiền, snapshot hoặc phạm vi. Tất cả dữ liệu là giả lập; chỉ thiết kế phép thử hoặc tính oracle, không thực thi cấp quyền trên SAP thật.

### Bài 1 — Hai báo cáo cùng 300 EUR

Đích A có R01–R08. Đích B có R01–R10. Cả hai hiển thị 300 EUR.

1. Tính count, tổng dương và tổng âm của mỗi đích.
2. Đích nào đạt phạm vi thu nhận R1? Nêu lý do không thể chỉ so net.
3. Viết một điều kiện nghiệm thu dùng tập khóa thay vì hình chụp KPI.

### Bài 2 — Người xem thấy tổng đúng nhưng lộ dòng

U1000 phải thấy R01–R05. Một cấu hình trả thêm R09/R10 nhưng không đổi net 170 EUR.

1. Tính count, dương/âm của tập sai.
2. Có thể nghiệm thu vì không lộ “tổng tiền công ty 3000” không?
3. Chọn bằng chứng nào đủ để ghi FAIL mà không gửi raw ngoài quyền vào kênh chung của U1000?

### Bài 3 — Tài khoản tải rộng hơn người xem

Job cần thu nhận 1000 và 2000. Sau khi giảm tài khoản tải chỉ còn 1000, story của U1000 đúng 170 EUR nhưng U2000 không có dữ liệu.

1. Vì sao đây không phải cách sửa quyền đúng cho R1?
2. Nêu phạm vi và kết quả kỳ vọng của tài khoản tải, U1000 và U2000.
3. Nếu nguồn không thể thực thi giới hạn loại 3000 như R1, cần quyết định gì trước khi đi tiếp?

### Bài 4 — Quyền đọc và quyền vận hành

Một người đề xuất cấp toàn bộ quyền quản trị nguồn cho tài khoản tải vì luồng có thể cần đăng ký extraction. Người khác đề xuất xóa mọi quyền không có tên “read”, kể cả prerequisite kỹ thuật đã được tài liệu yêu cầu.

1. Chỉ ra điểm sai của cả hai đề xuất.
2. Viết yêu cầu quyền theo ba miền: dữ liệu nghiệp vụ nguồn, metadata kỹ thuật extraction và ghi đích.
3. Nêu cách kiểm không có quyền sửa nghiệp vụ mà không gửi DML vào chứng từ thật.

### Bài 5 — Credential hết hiệu lực

S0 tám khóa/300 EUR đã công bố. Job tiếp theo không xác thực được. Sau khi quản trị viên cập nhật credential, người phát triển muốn append lại S0 vào bảng đang có để “chắc không mất dữ liệu”.

1. Trong thời gian lỗi, báo cáo có nên hiện 0 không? Nhãn độ mới cần phân biệt điều gì?
2. Nếu append nguyên S0, số dòng và tổng là bao nhiêu?
3. Viết các điều kiện kiểm sau sửa credential, gồm quyền người xem và không cộng lặp.

### Bài 6 — Đăng nhập thành công không chứng minh đường quyền

Nhóm thử chỉ lưu ảnh connection xanh và ảnh story U1000 hiển thị 170. Họ chưa chạy bằng lịch, chưa kiểm export, chưa kiểm raw, chưa xác minh credential nguồn, và chưa kiểm UNONE. Trong một ca riêng, UNONE mở story nhưng gặp lỗi mạng.

1. Có đủ điều kiện ký AUTH-READ-R1 không?
2. Nêu ít nhất bốn bằng chứng còn thiếu và danh tính cần dùng.
3. Ca UNONE hiện là PASS, FAIL hay BLOCKED? Vì sao?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở phần tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** A có 8 dòng/khóa, dương 390, âm -90, net 300 EUR. B có 10 dòng/khóa, dương 415, âm -115, net vẫn 300. Chỉ A đạt phạm vi fixture của R1; chưa từ đó kết luận quyền runtime SAP đã được chứng minh. GWT mẫu: Given S0 và R1, When tài khoản tải đọc exposure qua connection dự kiến, Then tập khóa chính xác R01–R08 và không có R09/R10; chênh tập khóa phải rỗng, count vật lý/khóa đều 8 và tiền theo khóa khớp.

**Bài 2.** Tập sai có 7 khóa, dương 265, âm -95, net 170. Vẫn FAIL vì hai dòng ngoài quyền đã xuất hiện; tổng 0 không làm dữ liệu trở thành công khai. Người kiểm được phép xem fixture đầy đủ giữ bản đối chiếu khóa/identity ở nơi hạn chế, ghi kết luận và tham chiếu phù hợp cho người xử lý. Không dán raw 3000 vào kênh dành cho U1000 để “chứng minh lộ”.

**Bài 3.** Đã đổi sai hợp đồng thu nhận để chữa hợp đồng tiêu thụ. Job R1 phải có tám khóa/300; U1000 năm khóa/170; U2000 ba khóa/130. Cần thiết kế quyền tiêu thụ đúng thay vì làm mất dữ liệu nguồn 2000. Nếu tuyến không giới hạn được nguồn như R1, đánh dấu không đạt, chọn một exposure/tuyến hỗ trợ phù hợp hoặc đề xuất hợp đồng mới được chủ dữ liệu phê duyệt; không tự chấp nhận phạm vi rộng hơn bằng bộ lọc giao diện.

**Bài 4.** Quyền quản trị nguồn mở dư năng lực; cắt theo chữ trong tên quyền có thể phá prerequisite. Nghiệp vụ nguồn chỉ đọc đúng object/phạm vi; phần kỹ thuật chỉ có thao tác cần thiết theo tài liệu tuyến và quản trị viên xác nhận; đích được ghi theo thiết kế tải đã duyệt. Kiểm quyền sửa nghiệp vụ bằng rà soát hiệu lực hoặc fixture an toàn được duyệt riêng, không thực hiện sửa thật để xem có bị từ chối.

**Bài 5.** Không công bố 0 từ lỗi xác thực. Giữ S0 nếu chính sách cho phép dùng phiên trước, đồng thời thể hiện snapshot/mốc dữ liệu cũ và trạng thái cập nhật lỗi; không biến thời điểm mở dashboard thành thời điểm dữ liệu mới. Append tạo 16 dòng vật lý, chỉ 8 khóa phân biệt, tổng 600. Sau sửa: đúng credential/remote identity và runtime lịch, tám dòng/tám khóa/300, U1000 170 và U2000 130, không raw ngoài quyền; xác minh xử lý credential cũ theo cơ chế được duyệt và lưu run/evidence mới.

**Bài 6.** Chưa đủ. Thiếu bằng chứng G1 danh tính khi lịch chạy; G2/G3 phạm vi nguồn và ca ngoài danh mục; G4 quyền landing/raw; G5/G6 export và danh tính consumer; G7 không quyền; cùng kiểm vận hành phù hợp. UNONE gặp lỗi mạng là BLOCKED: chưa quan sát được hệ thống quyền xử lý yêu cầu hợp lệ, không đủ cơ sở kết luận bị từ chối bởi authorization. Các ảnh hiện tại chỉ chứng minh những quan sát riêng, không chứng minh toàn tuyến đã tối thiểu.

</details>

## Câu hỏi tự kiểm tra

1. Người tạo connection, danh tính nguồn và người xem story có bắt buộc là cùng một tài khoản không?
2. Vì sao tài khoản “chỉ đọc nghiệp vụ” vẫn có thể cần prerequisite kỹ thuật của extraction?
3. Tại sao R09/R10 xuất hiện là lỗi quyền dù net báo cáo không đổi?
4. Bằng chứng nào phân biệt bộ lọc công ty với kiểm soát truy cập công ty?
5. Có thể mặc định source authorization được mang sang mọi bản sao Datasphere/SAC hoặc intelligent content không?
6. Vì sao dùng modeler/admin chạy ca của consumer có thể tạo kết luận sai?
7. Khi thu hồi credential hoặc quyền người xem, cần tách những loại phiên, dữ liệu và bản sao nào?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Không. Phải xác định danh tính hiệu lực ở từng chặng và bằng chứng của chính tuyến đó.
2. Vì đọc nghiệp vụ và vận hành cơ chế thu nhận là hai miền khác nhau. Chỉ cấp phần kỹ thuật được tài liệu/thiết kế yêu cầu; không suy thành quyền sửa chứng từ hay quản trị nguồn.
3. Quyền áp vào tập dòng và trường được phép đọc, không chỉ vào số ròng. Hai dòng vẫn tiết lộ dữ liệu công ty 3000 và làm sai phạm vi R1.
4. Cần xác nhận cơ chế enforcement và thử biến thể hợp lệ đã được duyệt: thay/bỏ lựa chọn không được làm nhận dữ liệu ngoài quyền. Một request mặc định có filter chưa đủ.
5. Không. Kiểm hợp đồng từng đường nguồn–đích. Với intelligent content, tài liệu SAP nêu quyền nguồn không được import và cần bảo vệ ở Datasphere; không bỏ bước kiểm chính sách tiêu thụ.
6. Quyền cộng dồn và khả năng preview/raw có thể rộng hơn người xem. Phải dùng đúng danh tính consumer có phạm vi xác định và ghi quan sát thực tế.
7. Tách lần xác thực mới, phiên/token còn hiệu lực, job dùng credential cũ, quyền dữ liệu đích, cache, bản import và file đã export. Không khẳng định thu hồi ở một chặng đã xử lý mọi bản sao.

</details>

## Checklist nghiệm thu

- [ ] Có edition/release, hệ thống/client/tenant, connection type, giao diện và load mode được xác nhận.
- [ ] Người cấu hình, tài khoản nguồn, runtime ghi đích và người xem được phân biệt rõ.
- [ ] Danh tính nguồn được kiểm qua lần chạy lịch thật hoặc ghi NOT_TESTED nếu mới thiết kế fixture.
- [ ] Mỗi quyền có object, thao tác, phạm vi, mục đích và người duyệt; không dựa vào tên role.
- [ ] Quyền đọc nghiệp vụ nguồn tách khỏi prerequisite kỹ thuật và quyền ghi đích.
- [ ] Cơ chế giới hạn nguồn được chứng minh, không gọi request filter là authorization.
- [ ] Có bộ khóa, count, tiền theo khóa và tổng dương/âm để phát hiện triệt tiêu.
- [ ] Có ca được phép và ca bị từ chối trong môi trường/đối tượng đã được phê duyệt.
- [ ] Lỗi mạng, lỗi xác thực, từ chối quyền và query rỗng không bị ghi chung là PASS.
- [ ] Landing/raw được cách ly; người xem không được gán quyền modeler/admin chỉ để tiêu thụ.
- [ ] Model, export, SQL consumption và đường live/import trong phạm vi đều được kiểm theo đúng danh tính.
- [ ] Không có quyền sửa nghiệp vụ nguồn, SQL write hoặc cấp lại quyền không cần thiết.
- [ ] Không lưu password/token/private key trong hồ sơ, lệnh hoặc ảnh bằng chứng.
- [ ] Có chủ sở hữu credential, phụ thuộc job và kế hoạch thay/thu hồi theo cơ chế hỗ trợ.
- [ ] Credential lỗi không làm công bố số 0; chạy lại không tạo dòng trùng.
- [ ] Thay tuyến, release, model hoặc quyền hiệu lực có quyết định phạm vi thử lại.
- [ ] Hồ sơ phân biệt PASS tính fixture với nghiệm thu runtime và quyết định cho phép triển khai.

## Tài liệu tham khảo

Các nguồn SAP sau dùng để xác minh thành phần và giới hạn sản phẩm. Fixture, hợp đồng R1, tên identity/object và bộ kiểm thử là thiết kế học tập trong bài; không phải dữ liệu hay role chuẩn SAP. Luôn chọn phiên bản tài liệu phù hợp hệ thống triển khai.

1. [SAP Datasphere — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): quyền theo tính năng, không đánh đồng đọc tiêu thụ với preview/mô hình hóa.
2. [SAP Datasphere — Control User Access to Your Space](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9d59fe511ae644d98384897443054c16.html): scoped role và quản lý thành viên/quyền trong space.
3. [SAP Datasphere — SAP ABAP Connections](https://help.sap.com/docs/PRODUCTS/d4185d7d9a634d06a5459c214792c67e/a75c1aacf951449ba3b740c7e46da3a9.html?locale=en-US&version=cloud): tính năng và cấu hình xác thực theo giao thức/tuyến.
4. [SAP Datasphere — SAP S/4HANA Cloud Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a98e5ffdf47c44d9a845dca01a18bd82.html?locale=en-US&state=PRODUCTION&version=cloud): phân biệt replication flow, remote table và prerequisite tương ứng.
5. [SAP Datasphere — Prepare Connectivity to SAP S/4HANA On-Premise](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/8de01dd25c1e443e8e2de7d2fbe1364d.html?locale=en-US): chuẩn bị kết nối/quyền theo tính năng, có các tham chiếu chi tiết cho quản trị viên.
6. [SAP Datasphere — Add the Source for a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/749638060e8746e48b0f9bf0e50c6d0c.html): discovery nguồn, quyền với CDS và tuyến SQL service.
7. [SAP Support Content — Creating a Communication User and Communication System](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/5565374676.html): thành phần communication user/system khi thiết lập kết nối S/4HANA Cloud.
8. [SAP ABAP Cloud — Accessing ABAP-Managed Data from System-External Consumers](https://help.sap.com/docs/ABAP_Cloud/eede1416d18c436e8810eaaeb20c38ae/0f8c90ee3ce2440a9e2ee7201ad31e26.html?version=sap_btp): phân biệt các scenario business-user/privileged access và federation/replication.
9. [SAP Datasphere — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud): bảo vệ dữ liệu sau thu nhận và sử dụng đối tượng đã bảo vệ.
10. [SAP Datasphere — Create a Database User](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/798e3fd6707940c3bd2219b2d1ebaac2.html?locale=en-US&state=PRODUCTION&version=cloud): tùy chọn đọc, ghi Open SQL schema, cấp lại quyền và xác thực.
11. [SAP Datasphere — Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST): xử lý quyền đích cho intelligent content của SAP Business Data Cloud.
