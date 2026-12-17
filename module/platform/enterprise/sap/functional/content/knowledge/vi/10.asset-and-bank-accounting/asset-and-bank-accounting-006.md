# Thiết lập dữ liệu ngân hàng, tài khoản ngân hàng và tài khoản sổ cái liên quan

## 1. Mục tiêu và phạm vi

Một lỗi số tài khoản, company code hoặc ánh xạ G/L có thể làm chương trình thanh toán chọn sai nguồn tiền, sao kê không nhận diện được tài khoản, hoặc số dư đi vào sai sổ. Vì vậy thiết lập ngân hàng cần được xem như một chuỗi liên kết dữ liệu và nghiệp vụ, không chỉ là nhập tên ngân hàng.

Bài học thuộc phạm vi SAP_FUNCTIONAL: cấu hình và kiểm chứng dữ liệu ngân hàng phục vụ FI, thanh toán, nhận tiền và đối chiếu sao kê. Người học cần nối được tài khoản thực tại ngân hàng với house bank account, bank account master và các tài khoản G/L chính/trung gian.

Sau bài học, người học cần:

- Phân biệt bank master, house bank, house bank account, bank account master và G/L account.
- Xác định đúng khóa, company code, đồng tiền, chủ tài khoản và dữ liệu thanh toán.
- Chọn và kiểm chứng quan hệ G/L theo balance sheet account approach hoặc bank reconciliation account approach.
- Giải thích vai trò của tài khoản ngân hàng chính, tài khoản trung gian thu/chi và open item.
- Kiểm tra ánh xạ giữa thanh toán, sao kê và sổ cái bằng ca số liệu.
- Chẩn đoán lỗi dữ liệu chủ, bank determination, account determination và phạm vi báo cáo.

Bài dùng khái niệm của SAP ERP/SAP S/4HANA, đồng thời phân biệt khả năng mới của S/4HANA. Tên ứng dụng, giao dịch, trường và quy trình activation/approval cần được xác nhận trên phiên bản và phạm vi triển khai. Không áp dụng nguyên cấu hình FI-CA, in-house banking, payment factory hoặc giải pháp ngành vào ca FI thông thường nếu chưa có thiết kế tương ứng.

Các mã company code, house bank, account ID, G/L và số chứng từ trong bài là giả định. Số tài khoản thực được che; bài không tạo IBAN, BIC hoặc bank key giả để dùng trong giao dịch thật. Ca kiểm chứng dùng mô hình mô phỏng, không phải lệnh gửi tiền qua ngân hàng.

## 2. Năm đối tượng có tên gần nhau nhưng vai trò khác nhau

| Đối tượng | Nó đại diện cho gì? | Thông tin nhận diện chính | Có tự chứa số dư tiền đã hạch toán không? |
|---|---|---|---|
| Bank master | Ngân hàng/chi nhánh theo danh mục của hệ thống | Bank country/region và bank key | Không |
| House bank | Quan hệ ngân hàng của company code | Company code và house bank ID | Không chỉ từ việc tạo master |
| House bank account | Tài khoản mà company code dùng tại house bank | Company code, house bank ID và account ID | Cần liên kết và giao dịch kế toán |
| Bank account master trong BAM | Hồ sơ quản lý tài khoản thực, chủ tài khoản, trạng thái và connectivity | Định danh hồ sơ cùng các dữ liệu tài khoản | Không tự là chứng từ tiền vào/ra |
| G/L account | Nơi phản ánh giao dịch kế toán | Chart of accounts, số G/L và company code extension | Có số dư theo các bút toán hợp lệ |

Không gọi bank key là số tài khoản của doanh nghiệp. Không gọi account ID là số tài khoản thực. Không cho rằng tạo một bank account active sẽ tự làm tiền xuất hiện trong G/L.

### 2.1. Bank master: nhận diện ngân hàng

Bank master có thể chứa tên, địa chỉ, bank number, SWIFT/BIC và dữ liệu điều khiển. Một bản ghi được xác định bằng bank country và bank key; SAP mô tả trong [Using Bank Accounts](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/using-bank-accounts).

Ví dụ một ngân hàng được dùng bởi công ty, khách hàng và nhà cung cấp. Cùng bank master có thể được tham chiếu từ nhiều hồ sơ tài khoản. Thay đổi tên hoặc BIC ở bản ghi dùng chung có phạm vi ảnh hưởng khác với đổi số tài khoản của riêng công ty.

Ngân hàng có nhiều chi nhánh hoặc mã định tuyến không được tùy tiện gộp chỉ vì tên thương mại giống nhau. Cần theo cấu trúc danh mục và quy tắc quốc gia được triển khai.

### 2.2. House bank: quan hệ theo company code

House bank là cách hệ thống biểu diễn ngân hàng công ty dùng trong phạm vi company code. House bank ID giúp định vị ngân hàng khi chọn nguồn thanh toán; account ID giúp phân biệt các tài khoản dưới house bank.

Mối quan hệ giữa company code, bank ID và account ID được SAP mô tả trong [House Banks](https://help.sap.com/docs/SAP_ERP/4d6b9b32599844ee81b23a443efedb7f/167bc753b1081d4be10000000a174cb4.html).

C620/HB01 và C630/HB01 không được xem là cùng một tài khoản chỉ vì house bank ID cùng chữ HB01. Phải giữ company code trong khóa đối chiếu.

### 2.3. Account ID: mã nội bộ, không thay số tài khoản thực

Một house bank có thể có tài khoản VND và USD, hoặc nhiều tài khoản cùng VND với mục đích khác nhau. Account ID như VND01 hay USD01 là mã nội bộ giúp phân biệt chúng.

| Dữ liệu | Ví dụ khái niệm |
|---|---|
| House bank ID | HB01 |
| Account ID | VND01 |
| Số tài khoản tại ngân hàng | Số thực đã được xác minh, trong bài che thành …0620 |
| Currency | VND |
| Chủ tài khoản | Pháp nhân thuộc C620 |
| G/L liên kết | B_MAIN theo mô hình ca chính |

Nếu nhập VND01 vào trường bank account number, hệ thống có thể không nhận đúng sao kê hoặc dữ liệu gửi ngân hàng. Nếu nhập số tài khoản thực vào house bank ID, cũng không thay được quan hệ cấu hình.

### 2.4. Bank account master và connectivity

Trong Bank Account Management, bank account master quản lý thông tin như số tài khoản, account holder, IBAN nếu áp dụng, dữ liệu quan hệ ngân hàng, trạng thái và house bank account connectivity. Connectivity nối hồ sơ tài khoản với house bank account hoặc định danh phù hợp ở hệ thống trung tâm/remote; xem [Defining Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/f5abb752bf730226e10000000a4450e5.html).

Không mặc định ID của bank account record phải bằng account ID VND01. Cần đọc đúng từng trường và quan hệ.

Một hồ sơ có thể có nhiều connectivity theo khả năng và thiết kế của hệ thống. Ca chính chỉ dùng một kết nối trực tiếp để dễ kiểm tra; không suy thành quy tắc mọi bank account đều chỉ có đúng một kết nối.

### 2.5. Dữ liệu ngân hàng của BP là phía đối tác

Bank details của nhà cung cấp hoặc khách hàng cho biết tài khoản của đối tác. Dữ liệu house bank account của công ty cho biết nguồn/đích tài khoản của chính company code.

Hai phía có thể cùng tham chiếu một bank master nếu mở tại cùng ngân hàng, nhưng không phải cùng chủ sở hữu hoặc cùng số tài khoản. SAP mô tả dữ liệu ngân hàng đối tác và liên kết bank country/key trong [Defining the Banks of Your Customers and Vendors](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f31c04a6a6124f8a80f32850ae4169de/6760d353c6244308e10000000a174cb4.html?locale=en-us).

Khi thanh toán nhà cung cấp, cần kiểm tra cả tài khoản chi của công ty lẫn tài khoản nhận của nhà cung cấp. Có đúng HB01 không chứng minh đã chọn đúng tài khoản hưởng của đối tác.

## 3. Dữ liệu định danh và kiểm tra quốc gia

### 3.1. Bank country, bank key, BIC và IBAN

| Trường/khái niệm | Vai trò | Không được suy nhầm |
|---|---|---|
| Bank country/region | Phạm vi quốc gia của ngân hàng trong danh mục | Không luôn bằng quốc gia company code |
| Bank key | Khóa nhận diện ngân hàng theo quy tắc quốc gia | Không luôn bằng SWIFT/BIC |
| Bank number/routing data | Thông tin định tuyến theo hệ thống ngân hàng áp dụng | Không tự là số tài khoản chủ tài khoản |
| SWIFT/BIC | Mã nhận diện phục vụ các luồng yêu cầu nó | Không thay được mọi trường local routing |
| Bank account number | Số tài khoản tại ngân hàng | Không thay house bank/account ID nội bộ |
| IBAN | Định dạng tài khoản quốc tế khi được áp dụng | Không tự bịa để vượt trường bắt buộc |
| Account holder | Chủ tài khoản | Không chỉ là mô tả house bank |

Bank key có thể được xác định theo bank number hoặc cách khác tùy country-specific checks. SAP mô tả các kiểm tra độ dài, kiểu ký tự và quy tắc liên quan trong [Checks for Bank Master Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/08a25fe4b10f49ecb461f5e8182b8cc4/a304d153c9684608e10000000a174cb4.html?locale=en-US).

Một chuỗi qua được kiểm tra hình thức chưa chứng minh tài khoản có thật, đúng chủ sở hữu hoặc được phép dùng. Cần đối chiếu với chứng từ mở tài khoản và dữ liệu được ngân hàng xác nhận.

### 3.2. Chuẩn hóa nhưng không làm mất dữ kiện

Các số 0 đầu, ký tự kiểm tra hoặc cấu trúc phân cách có thể có ý nghĩa. Khi đối chiếu số tài khoản giữa file sao kê và master, dùng quy tắc chuẩn hóa của format và quốc gia, không tự xóa ký tự cho tới khi hai chuỗi “giống nhau”.

Nếu một tài khoản không nhận diện được sau import, giữ thông tin raw từ file và thông tin master để phân tích. Không sửa số tài khoản master theo một dòng sao kê chưa được xác minh.

### 3.3. Danh mục nhập từ bên ngoài

Khi dùng bank directory import, kiểm tra nguồn, phạm vi country, quy tắc bank key và bản ghi thay đổi trước cập nhật. SAP có chức năng test run hiển thị thay đổi dự kiến mà chưa cập nhật database trong kịch bản [Import Bank Data](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-bank-account-management-bfa-de/import-bank-data).

Không nhập toàn bộ danh mục rồi coi các house bank account của công ty đã được tạo. Bank directory là lớp dữ liệu ngân hàng, không thay hồ sơ tài khoản và liên kết G/L.

## 4. Hai cách liên kết house bank account với G/L

### 4.1. Balance sheet account approach

Trong cách dùng G/L balance sheet thông thường, mỗi house bank account được nối với G/L ngân hàng riêng và các G/L clearing tương ứng theo thiết kế. Hai chiều bank account↔G/L cần nhất quán.

Mô hình khái niệm của một tài khoản:

~~~text
Bank master
     |
     v
C620 / HB01
     |
     v
C620 / HB01 / VND01  <---->  Hồ sơ tài khoản thực …0620
     |
     v
B_MAIN
  |       |
  v       v
B_OUT   B_IN
trung gian chi / trung gian thu
~~~

Đây là mô hình ca chính của bài. B_MAIN, B_OUT và B_IN là ba G/L, không phải ba tài khoản tiền gửi thực khác nhau.

### 4.2. Bank reconciliation account approach

S/4HANA hỗ trợ bank reconciliation account và bank subaccount để một bộ G/L có thể phục vụ nhiều house bank account phù hợp. Không áp đặt quan hệ một G/L riêng cho mỗi tài khoản thực lên cách tiếp cận này; xem [Assigning G/L Accounts to House Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/3247e8093a34431ab7423653835a1d8f.html?locale=en-US).

| Đặc điểm | Balance sheet account approach | Bank reconciliation account approach |
|---|---|---|
| Quan hệ chính | Bộ G/L riêng theo house bank account trong mô hình thông thường | Có thể dùng chung bộ G/L khi đáp ứng điều kiện |
| Loại G/L | Balance Sheet Account | Cash Account với subtype phù hợp |
| Clearing | G/L trung gian theo thiết kế | Bank subaccount gắn với bank reconciliation account |
| Nhận diện từng tài khoản thực | Thường gắn rõ qua G/L riêng và house bank/account | Phải giữ đúng định danh house bank/account và chiều báo cáo |
| Tác động tạo tài khoản mới | Có thể cần bộ G/L mới | Có thể tái sử dụng bộ G/L phù hợp |

Cách tiếp cận được quyết định bằng master data và cấu hình liên quan. Không bắt buộc chuyển mọi tài khoản đang vận hành sang mô hình mới chỉ vì phiên bản có hỗ trợ.

### 4.3. Không nhầm với reconciliation account của khách hàng/nhà cung cấp

“Bank reconciliation account” là khái niệm của cash account trong mô hình ngân hàng. Nó không phải chỉ đặt cờ customer/vendor reconciliation cho một G/L ngân hàng.

Trong phân loại cash account của SAP, bank reconciliation account và bank subaccount là các subtype khác nhau; bank subaccount phải có liên kết về bank reconciliation account. SAP mô tả tại [G/L Account Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/381146531c9eac48e10000000a423f68.html).

Không đổi account type của G/L đã có giao dịch như một thao tác nhập liệu đơn giản. Khả năng đổi loại và chuyển số dư có điều kiện riêng; cần xác định kế hoạch chuyển đổi và các item còn mở.

### 4.4. Tài khoản chính và tài khoản trung gian

| G/L theo ca | Vai trò |
|---|---|
| B_MAIN | Phản ánh số tiền tại ngân hàng theo các nghiệp vụ sao kê đã ghi nhận của ca |
| B_OUT | Theo dõi khoản chi đã ghi FI nhưng chờ hoặc đang được đối chiếu với ngân hàng |
| B_IN | Theo dõi khoản thu theo quy trình đã chọn, trước khi hoàn tất quan hệ với sao kê |
| BANK_FEE | Tài khoản chi phí ngân hàng, không phải tiền gửi |
| Tài khoản làm rõ nếu dùng | Giữ giao dịch chưa xác định theo thiết kế, không thay cho tài khoản customer đúng |

Clearing account cần khả năng theo dõi và clearing từng khoản; SAP nêu yêu cầu open item management của clearing G/L trong [Define G/L Accounts for Payment Processes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/5c1eb2ea64bb425abd373c98c96db0c1.html).

Không mặc định bật open item management giống nhau cho mọi tài khoản chính và phụ. Xác định chức năng của account, trạng thái dữ liệu và điều kiện thay đổi trước khi thiết lập.

## 5. Chuẩn bị bộ dữ liệu trước thiết lập

### 5.1. Thông tin từ nghiệp vụ và ngân hàng

Một bộ dữ liệu cần đủ các nhóm sau:

| Nhóm | Thông tin cần xác minh |
|---|---|
| Chủ sở hữu | Pháp nhân, company code, account holder |
| Ngân hàng | Country/region, bank key, tên, chi nhánh, routing/BIC khi áp dụng |
| Tài khoản thực | Số tài khoản, IBAN nếu áp dụng, currency, loại và mục đích |
| Sử dụng | Chi, thu, trả lương, tiền gửi, khoản vay hoặc mục đích khác |
| Kế toán | Approach đã chọn, G/L main và clearing, currency control |
| Thanh toán | Payment methods, nguồn chọn bank, format và định danh cần gửi |
| Sao kê | Tài khoản được báo cáo, format, statement identifiers và quy tắc xử lý |
| Quản lý | Opening/closing date, trạng thái, người chịu trách nhiệm và workflow áp dụng |
| Tích hợp | Hệ thống trung tâm/remote, connectivity và dữ liệu cần đồng bộ |

Không lấy số tài khoản từ ví dụ mẫu của hệ thống để thay cho chứng từ ngân hàng. Cũng không chọn company code theo mã G/L đang có sẵn nếu chủ tài khoản thuộc pháp nhân khác.

### 5.2. Xác định tài khoản có cần posting không

Một hồ sơ tài khoản có thể phục vụ theo dõi hoặc báo cáo mà không dùng để post trong cùng hệ thống. Với tài khoản **posting relevant**, cần G/L assignment phù hợp để ghi nhận nghiệp vụ; SAP phân biệt phạm vi này tại [Assigning G/L Accounts to House Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/3247e8093a34431ab7423653835a1d8f.html?locale=en-US).

Ca chính là tài khoản dùng thu/chi và sao kê có posting. Vì vậy một hồ sơ được lưu nhưng chưa có G/L hoặc connectivity chưa đủ không đạt tiêu chí vận hành của ca.

### 5.3. Quy tắc đặt mã

House bank và account ID nên giúp người vận hành phân biệt được đối tượng nhưng không thay dữ liệu gốc. Có thể dùng quy ước theo ngân hàng, currency hoặc mục đích đã thống nhất.

Không nhét mọi thông tin vào mã. Khi chủ tài khoản, currency hoặc mục đích thay đổi, cần xem có đang tạo tài khoản mới hay sửa thuộc tính của hồ sơ hiện hữu; không giữ một mã gây hiểu nhầm chỉ vì đã dùng trong báo cáo.

Quan trọng hơn độ dễ đọc của mã là tính nhất quán của full key và quan hệ. Bộ C620/HB01/VND01 phải được dùng đúng xuyên suốt cấu hình, payment selection, file và báo cáo.

## 6. Trình tự thiết lập và xác minh

### 6.1. Bank master

Tìm đúng bank country/key trước khi tạo mới để tránh nhân bản danh mục. Đối chiếu tên, routing và BIC với nguồn được xác nhận. Nếu có dữ liệu sẵn, xác định đó có đúng ngân hàng/chi nhánh cần dùng không.

Không sửa một record của ngân hàng khác để làm nó giống ngân hàng mới. Nếu thay thông tin của record dùng chung, phải hiểu ảnh hưởng đến các house bank và BP đang tham chiếu.

### 6.2. House bank

Tạo hoặc kiểm tra house bank trong đúng company code, gắn đúng bank master. Xem lại bank country/key sau save, không chỉ tên ngân hàng.

Trên S/4HANA, việc quản lý house bank có thể được thực hiện từ ứng dụng ngân hàng theo phạm vi được kích hoạt. Một kịch bản SAP minh họa nhập company code và house bank trong Manage Banks - Cash Management; xem [Manage Banks Cash Management Data](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-bank-account-management-j77-us/manage-banks-cash-management-data-d140a0cf478e4300af0176d5f407f268). Không coi tên màn hình của một scope item là duy nhất cho mọi phiên bản.

### 6.3. G/L main và clearing

Trước kết nối, xác nhận G/L đã được tạo/extend đúng company code và có các thiết lập phù hợp:

| Thuộc tính | Nội dung cần kiểm chứng |
|---|---|
| Chart of accounts và company code | Account có sẵn trong phạm vi cần post |
| Account type/subtype | Đúng approach và vai trò main/subaccount |
| Currency | Phù hợp tài khoản và loại nghiệp vụ được phép |
| Open item management | Phù hợp vai trò clearing và điều kiện phiên bản |
| Field status | Cho phép/bắt buộc house bank, account ID, value date và các trường liên quan khi cần |
| Posting/block status | Không bị chặn ngoài ý định |
| Master assignment | Quan hệ về house bank account hoặc bank reconciliation account đúng |
| Reporting/cash management data | Đúng nhóm và chiều cần báo cáo theo thiết kế |

Trong balance sheet approach của ca, main và các clearing G/L đều dùng VND. Không suy rằng mọi mô hình dùng shared bank reconciliation account đều có cùng quy tắc currency như ca này.

Nếu dùng account symbol với masked account determination, quy tắc số tài khoản phải phù hợp. Không chọn một số G/L “đẹp” nhưng làm mask tạo ra account không tồn tại. SAP nhấn mạnh quan hệ giữa số G/L và account symbols tại [Define G/L Accounts for Payment Processes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/5c1eb2ea64bb425abd373c98c96db0c1.html?locale=en-US).

### 6.4. Bank account master và house bank account connectivity

Nhập tài khoản thực, holder, currency, các ngày và thông tin liên quan theo hồ sơ. Tạo connectivity đúng category/system, company code, house bank, account ID và G/L.

Nếu đang tạo tài khoản trong hệ thống hiện tại, không chọn nhầm category dành cho remote G/L hoặc một hệ thống khác chỉ vì có cùng tên account. Ca chính dùng kết nối house bank account ở hệ thống hiện tại.

Một quy trình SAP minh họa tạo connectivity rồi save/activate bank account trong [Create Bank Account](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-bank-account-management-bfa-de/create-bank-account?locale=en-US&state=PRODUCTION&version=2608). Workflow và trạng thái cụ thể phụ thuộc phạm vi triển khai.

Sau activation, đọc lại dữ liệu có hiệu lực. Draft, inactive revision và active record có thể khác nhau. Không dựa vào bản đang chỉnh sửa để kết luận chương trình thanh toán đã dùng giá trị mới.

### 6.5. Kiểm tra chéo hai chiều

| Đi từ đâu | Cần lần tới đâu |
|---|---|
| Số tài khoản thực | Bank account record và chủ tài khoản |
| Bank account record | House bank account connectivity có hiệu lực |
| Company code/house bank/account ID | Đúng bank country/key, account number, currency |
| House bank account | G/L main đã gán |
| G/L main trong balance sheet approach | House bank/account ID tương ứng theo thiết kế |
| Bank subaccount trong mô hình mới | Bank reconciliation account cha |
| Payment method | Đúng nguồn bank và G/L clearing được xác định |
| Statement account identifier | Đúng bank account/house bank account cần xử lý |

Kiểm tra một chiều có thể bỏ sót liên kết ngược cũ hoặc connectivity bị tạo sai phạm vi.

## 7. Nối dữ liệu chủ với thanh toán và sao kê

### 7.1. House bank được tạo chưa đủ để chương trình chọn

Bank determination còn liên quan payment method, currency, ranking order, account selection, available amounts, value date và các điều kiện khác. SAP trình bày các thành phần trong [Configuring the Bank Selection](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/configuring-the-bank-selection).

Một account active nhưng không nằm trong lựa chọn payment method/currency có thể không được đề xuất. Ngược lại, rank ưu tiên không bảo đảm ngân hàng đã thực hiện lệnh.

Nếu available amount là giá trị cấu hình/giá trị được quản lý trong quy trình, không mặc định nó là số dư khả dụng thực tế nhận trực tiếp từ ngân hàng. Cần biết nguồn và thời điểm cập nhật.

### 7.2. Xác định clearing account khác nhau theo approach

Với balance sheet approach, kiểm tra account determination của payment program theo tổ hợp phạm vi được sử dụng. Với bank reconciliation account approach, subaccount có thể được tự xác định từ account symbol và payment method, có điều kiện SIP/self-initiated payment theo chức năng.

SAP mô tả việc gán subaccount vào account symbol, gán symbol cho payment method và liên kết subaccount với bank reconciliation account trong [Automatic Determination of Bank Subaccounts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/72f6dbff22504808ba732b13ce591f1e.html).

Nếu trường Bank Subaccount bị khóa vì được derive, không xem đó ngay là thiếu quyền. Kiểm tra cơ chế xác định và dữ liệu nguồn; cũng không nhập tùy ý một G/L khác để vượt lỗi.

### 7.3. Sao kê: nhận diện tài khoản và xác định bút toán là hai việc

Một file được import đúng format chưa chứng minh đã tìm đúng bank account hoặc post đúng G/L. Cần kiểm tra:

1. Account identifier trong file được gắn với tài khoản thực nào.
2. Company code/house bank/account ID được nhận diện ra sao.
3. External transaction và dấu được hiểu thế nào.
4. Posting/processing rule nào được áp dụng.
5. Account symbol hoặc điều kiện dẫn tới G/L nào.
6. Reference có đủ ghép khoản chờ clearing không.
7. Kết quả posting và clearing từng bước.

Posting rules có thể quyết định debit/credit, loại tài khoản và việc clearing; rule hai bước có thể qua interim account. SAP giải thích tại [Posting Rules](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/1b16bc98571c435792da966b4e3692b5.html).

Trong các phiên bản hiện hành có processing rules, cần xác định doanh nghiệp đang dùng cơ chế nào. SAP mô tả các cấu hình và processing rules như lựa chọn kế tiếp của posting rules tại [Configuration for Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/828a6a386d0342319c64d22e24c62518.html).

Không nhập một danh sách mã external transaction của ngân hàng khác rồi kỳ vọng đúng dấu và đối ứng.

### 7.4. Trường nhập không luôn là G/L cuối cùng trên journal

Bút toán minh họa của bài mô tả các tài khoản cuối cùng. Nó không có nghĩa mọi app yêu cầu nhập clearing G/L vào trường có tên G/L Account.

Trong một số luồng incoming payment của SAP, người dùng được hướng dẫn lấy G/L từ house bank account connectivity và nhập account main, sau đó hệ thống xử lý tài khoản liên quan theo thiết kế; xem [Post Incoming Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/93989d2a2525dfad0241175bef4a1f77/40478e97711748b1bc0bfd0a16ba39d8.html?locale=en-US&state=PRODUCTION&version=2608).

Vì thế, đọc help của trường, simulation và journal để biết G/L cuối cùng. Không đưa B_IN vào mọi trường ngân hàng chỉ vì sơ đồ kế toán có dùng B_IN.

## 8. Ca xuyên suốt: số dư đầu 1.000, chi 120, thu 80, phí 2

### 8.1. Dữ kiện và mô hình

Đây là tình huống học tập giả định độc lập:

| Dữ liệu | Giá trị |
|---|---|
| Company code | C620 |
| House bank | HB01 |
| Account ID | VND01 |
| Bank country/key | Ngân hàng đã được xác minh; bank key thực không trình bày trong bài |
| Số tài khoản thực | Che thành …0620 |
| Currency | VND |
| Chủ tài khoản | Pháp nhân của C620 |
| Approach | Balance sheet account approach |
| G/L main | B_MAIN |
| Clearing chi/thu | B_OUT và B_IN |
| Chi phí ngân hàng | BANK_FEE |
| Số dư đầu B_MAIN | Nợ 1.000 triệu |
| Số dư đầu B_OUT và B_IN | 0 |
| Khoản phải trả đã có | Nhà cung cấp SUP620, 120 triệu |
| Khoản phải thu đã có | Khách CUS620, 80 triệu |

Ca không có thuế, tỷ giá, phí ngoài khoản 2 triệu được nêu, cash pooling hoặc intercompany payment. Số dư đầu các khoản phải thu/phải trả đã có chứng từ riêng; bài không ghi lại hóa đơn để tạo thêm chi phí hoặc doanh thu.

Quy trình được chọn:

- Ghi khoản chi FI qua B_OUT, sau đó sao kê đối ứng B_MAIN.
- Ghi khoản thu FI qua B_IN, sau đó sao kê đối ứng B_MAIN.
- Phí ngân hàng được ghi từ sao kê vào BANK_FEE.
- Các cặp clearing được ghép bằng reference hợp lệ.
- Sao kê thực tế của ca xác nhận đủ các giao dịch.

### 8.2. Cấu hình kỳ vọng

| Điểm kiểm tra | Kỳ vọng |
|---|---|
| C620/HB01 | Trỏ đúng bank master của tài khoản …0620 |
| C620/HB01/VND01 | Đúng số tài khoản, holder và VND |
| Connectivity | Đúng hệ thống hiện tại và B_MAIN |
| Payment chi | Chọn đúng VND01, xác định B_OUT |
| Quy trình thu | Xác định B_IN theo luồng đã chọn |
| Statement chi 120 | Nợ B_OUT/Có B_MAIN |
| Statement thu 80 | Nợ B_MAIN/Có B_IN |
| Statement phí 2 | Nợ BANK_FEE/Có B_MAIN |
| Clearing | Theo đúng từng reference, không chỉ cân tổng |

Đây là mapping mục tiêu của ca, không phải mã posting rule chuẩn dùng chung cho mọi ngân hàng.

### 8.3. Ghi nhận khoản chi 120 qua trung gian

Chứng từ PAY-OUT-01:

| Nợ | Có | Số tiền, triệu VND |
|---|---|---:|
| SUP620/phải trả | B_OUT | 120 |

Phải trả 120 được xử lý theo chứng từ và clearing của nhà cung cấp. B_OUT mang số Có 120 chờ đối chiếu ngân hàng. B_MAIN vẫn 1.000 ở thời điểm chưa post dòng sao kê.

Chứng từ FI hoặc payment medium được tạo không chứng minh ngân hàng đã ghi Nợ thành công. Cần theo dõi trạng thái gửi/thực hiện và bằng chứng sao kê tương ứng theo luồng.

Không ghi thêm Có B_MAIN 120 bằng tay nếu sao kê sau đó cũng sẽ ghi đúng khoản này vào B_MAIN, trừ khi thiết kế đang xử lý một quy trình khác có đối ứng được giải thích.

### 8.4. Ghi nhận khoản thu 80 qua trung gian

Chứng từ PAY-IN-01 theo quy trình của ca:

| Nợ | Có | Số tiền |
|---|---|---:|
| B_IN | CUS620/phải thu | 80 |

Khoản phải thu được giảm 80 theo chứng từ thu. B_IN mang số Nợ 80; B_MAIN chưa đổi do bước này của ca.

Đây không phải doanh thu mới 80. Doanh thu thuộc hóa đơn đã có; bước này giải quyết công nợ và quan hệ tiền nhận.

Sau hai chứng từ thu/chi trước sao kê:

| G/L | Số dư có dấu: Nợ dương, Có âm |
|---|---:|
| B_MAIN | +1.000 |
| B_OUT | -120 |
| B_IN | +80 |

Tổng có dấu của bộ tài khoản là 960, nhưng chưa thể gọi riêng con số này là số dư khả dụng ngân hàng. Nó phản ánh mô hình kế toán và các khoản đang chuyển trong ca; phải đối chiếu với dữ liệu ngân hàng và thời điểm thực hiện.

### 8.5. Post sao kê: ngân hàng đã ghi Nợ khoản chi 120

Dòng STMT-01:

| Nợ | Có | Số tiền |
|---|---|---:|
| B_OUT | B_MAIN | 120 |

B_MAIN giảm từ 1.000 xuống 880. B_OUT có khoản Có 120 từ PAY-OUT-01 và Nợ 120 từ sao kê, được clearing đúng reference; sau đó không còn khoản chờ chi của giao dịch.

“Debit” trên sao kê ngân hàng thường được diễn giải theo góc nhìn của ngân hàng và format. Trong ca này tiền công ty giảm nên journal ghi Có B_MAIN. Không sao chép chữ debit trên file thành Nợ B_MAIN một cách máy móc.

### 8.6. Post sao kê: ngân hàng ghi Có khoản thu 80

Dòng STMT-02:

| Nợ | Có | Số tiền |
|---|---|---:|
| B_MAIN | B_IN | 80 |

B_MAIN tăng từ 880 lên 960. B_IN có Nợ 80 từ PAY-IN-01 và Có 80 từ sao kê, được clearing đúng reference.

Nếu hệ thống dùng luồng nhận tiền trực tiếp từ sao kê thay cho ghi trước PAY-IN-01, cấu trúc chứng từ có thể khác. Không làm đồng thời hai luồng để ghi CUS620 giảm thêm 80 lần nữa.

### 8.7. Phí ngân hàng 2

Dòng STMT-03:

| Nợ | Có | Số tiền |
|---|---|---:|
| BANK_FEE | B_MAIN | 2 |

B_MAIN còn 958. Đây là chi phí ngân hàng của ca, không phải khoản phải trả nhà cung cấp SUP620 thêm lần nữa và không phải phần thiếu của khách CUS620.

Nếu nghiệp vụ thực có thuế hoặc phân loại phí khác, cần dòng đối ứng theo thiết kế; bài không suy thuế từ số phí 2.

### 8.8. Bảng vận động và kết quả

| Sau sự kiện | B_MAIN Nợ | B_OUT có dấu | B_IN có dấu | Phí lũy kế |
|---|---:|---:|---:|---:|
| Đầu ca | 1.000 | 0 | 0 | 0 |
| Ghi chi FI 120 | 1.000 | -120 | 0 | 0 |
| Ghi thu FI 80 | 1.000 | -120 | +80 | 0 |
| Sao kê khoản chi | 880 | 0 | +80 | 0 |
| Sao kê khoản thu | 960 | 0 | 0 | 0 |
| Sao kê phí | 958 | 0 | 0 | 2 |

Đối chiếu số dư ngân hàng cuối:

~~~text
1.000 - 120 + 80 - 2 = 958 triệu VND
~~~

Điều kiện cuối ca:

- B_MAIN bằng 958 và khớp sao kê cùng tài khoản, currency, ngày chốt.
- B_OUT và B_IN không còn open item của các giao dịch đã xác nhận hoàn tất.
- SUP620 và CUS620 được clearing đúng chứng từ tương ứng.
- Không ghi lại chi phí mua hàng hoặc doanh thu bán hàng chỉ từ bước thanh toán.
- Có chứng từ/log nối từ reference ngân hàng tới các bút toán và clearing.

Số dư clearing bằng 0 chưa đủ chứng minh mọi item đã clearing: có thể vẫn có các dòng Nợ/Có mở bù nhau. Cần đọc trạng thái từng dòng, clearing document và ngày clearing.

## 9. Nhánh thay thế: nhiều tài khoản thực dùng chung một bộ G/L

### 9.1. Ma trận vẫn phải giữ từng tài khoản thực

Đây là nhánh thiết kế khác, không ghi chồng lên ca balance sheet approach ở trên. Giả sử C620 có hai tài khoản VND:

| Tài khoản thực | House bank/account ID | Số dư đầu |
|---|---|---:|
| Tài khoản A | C620/HB01/VND01 | 600 |
| Tài khoản B | C620/HB02/VND02 | 400 |

Cả hai đáp ứng điều kiện dùng cùng bank reconciliation account B_SHARED và các subaccount theo thiết kế. Dữ liệu bank master, holder và số tài khoản của A/B vẫn được duy trì riêng. Dùng chung G/L không gộp hai tài khoản tại ngân hàng thành một tài khoản thực.

Trong kỳ, A chi 120 và chịu phí 2; B thu 80. Sau khi mọi nghiệp vụ đã hoàn tất theo quy trình:

| Tài khoản | Tính số dư | Số dư cuối |
|---|---|---:|
| A | 600 - 120 - 2 | 478 |
| B | 400 + 80 | 480 |
| Tổng B_SHARED | 478 + 480 | 958 |

B_SHARED có tổng 958 không có nghĩa A có 958 và B cũng có 958. Phải có báo cáo hoặc phân tích giữ đúng định danh từng house bank/account, company code, currency và ngày chốt.

### 9.2. Điều kiện để tái sử dụng bộ G/L

Không phải mọi tài khoản đều được gom chung chỉ vì muốn ít G/L. Cần kiểm tra:

- Account type/subtype và liên kết subaccount về bank reconciliation account.
- Company code extension và các thiết lập phải tương thích.
- Currency, payment methods, account symbols và reporting requirements.
- House bank/account ID được xác định đúng khi post.
- Sao kê của A không được đưa thành giao dịch của B.
- Quyền sử dụng và phạm vi báo cáo phù hợp với dữ liệu thực.

Sự phù hợp của bộ account với house bank kết nối là điều kiện của cách tiếp cận được SAP mô tả trong [Define G/L Accounts for Payment Processes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/5c1eb2ea64bb425abd373c98c96db0c1.html?locale=en-US).

Nếu journal thiếu hoặc sai định danh tài khoản thực, tổng G/L vẫn có thể đúng trong khi đối chiếu từng ngân hàng sai. Không dùng kết quả tổng 958 làm bằng chứng duy nhất.

### 9.3. Không cộng hai nguồn báo cáo trùng cùng số tiền

Báo cáo bank account có A 478 và B 480; báo cáo G/L có B_SHARED 958. Đây là hai cách nhìn cùng bộ tiền, không phải tổng 1.916.

Tương tự, bank account master và G/L assignment không tạo hai nguồn tiền độc lập. Một phép cộng chỉ hợp lệ khi các hàng là những thành phần không trùng phạm vi và cùng đơn vị đo.

## 10. Vòng đời tài khoản và thay đổi dữ liệu

### 10.1. Tạo master không thay việc ghi số dư đầu

Lưu bank master, house bank hoặc bank account không tự tạo số dư 1.000 của ca chính. Số dư đầu phải đến từ nghiệp vụ kế toán hoặc chuyển dữ liệu hợp lệ đã được đối chiếu.

Không nhập số dư đầu một lần trên luồng chuyển dữ liệu rồi lại post thêm journal chỉ vì bank account mới được activate. Cần ghi rõ nguồn số dư, ngày chốt và các bút toán đã mang vào hệ thống.

Nếu có ngoại tệ, đối chiếu cả document currency và currency type liên quan theo quy trình. Không thay số tiền tài khoản thực để bù một chênh lệch chuyển đổi nội tệ.

### 10.2. Thay số tài khoản, holder hoặc bank key

Trước thay, xác định đang sửa lỗi của hồ sơ hiện có hay chuyển sang tài khoản ngân hàng mới. Số tài khoản mới có thể cần bank account/house bank account mới để giữ lịch sử rõ ràng.

Xem tác động tới:

| Nguồn đang dùng | Rủi ro sai quan hệ cần kiểm chứng |
|---|---|
| Payment proposal/run | Có thể còn tham chiếu dữ liệu trước thay đổi |
| Payment medium đã tạo | Không tự được chứng minh đã đổi theo master |
| Sao kê đang chờ | Có thể vẫn mang số tài khoản cũ |
| G/L và open item | Lịch sử không tự đổi bản chất theo tên master mới |
| Cash reporting | Có thể tách/gộp sai tài khoản nếu connectivity không đúng |
| BP bank data | Không được sửa nhầm tài khoản đối tác khi đang sửa tài khoản công ty |

Trong môi trường có revision/approval, đọc dữ liệu active và lịch sử thay đổi. Một bản sửa đang chờ không chứng minh nghiệp vụ đã dùng dữ liệu mới.

### 10.3. Chuyển từ G/L riêng sang bank reconciliation account

Đây là một thay đổi mô hình, không chỉ sửa ô G/L ở connectivity. Cần lập kế hoạch cho số dư, dữ liệu báo cáo và những clearing item còn mở.

SAP nêu rằng khi chuyển balance sang bank reconciliation account mới, open item trên các subaccount cũ không tự chuyển sang subaccount mới. Các item cũ còn cần được xử lý theo giai đoạn phù hợp; xem [Expiry Phase for Existing Subaccounts](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/651d8af3ea974ad1a4d74449122c620e/29a8c7497aad49c99fd5999d87235e20.html).

Ví dụ main balance 800 đã chuyển đúng nhưng clearing chi cũ vẫn còn Có 20. Subaccount mới bằng 0 không chứng minh khoản 20 đã được ngân hàng thực hiện và đối chiếu. Cần theo cả phạm vi cũ và mới cho tới khi giải quyết xong.

Không dùng một journal chung để triệt mọi open item mà thiếu reference của từng khoản. Cách đó làm khó chứng minh khoản nào đã được thực hiện, hủy hoặc hoàn.

### 10.4. Đóng tài khoản

Trước khi kết thúc sử dụng tài khoản, xác định các giao dịch còn chờ: lệnh chưa hoàn tất, check chưa được thanh toán, khoản thu chưa xác định, phí/lãi cuối cùng và sao kê chưa xử lý.

Đóng tại ngân hàng, đổi trạng thái trong BAM, chặn lựa chọn thanh toán và xử lý G/L là các bước có liên quan nhưng không đồng nghĩa. Không xóa master đã có lịch sử để làm tài khoản biến mất khỏi danh sách.

Nếu tiền thực đã bằng 0 nhưng B_OUT còn open item, cần hiểu đó là giao dịch chưa thực hiện, bị trả lại, ghi sai hay còn thiếu bước đối chiếu. Không kết luận đã đóng đầy đủ chỉ từ số dư main bằng 0.

## 11. Đối chiếu dữ liệu, chứng từ và số dư

### 11.1. Ba lớp kiểm tra

**Lớp định danh:** bank country/key, chủ tài khoản, số tài khoản, currency và connectivity đúng. Sai lớp này có thể đưa giao dịch hợp lệ vào nhầm hồ sơ.

**Lớp hạch toán:** từng nghiệp vụ đi vào đúng main, clearing, customer/vendor và expense. Đúng tổng tiền nhưng sai đối ứng vẫn cần sửa.

**Lớp hoàn tất:** trạng thái payment/bank statement, open item, clearing document và ngày clearing nhất quán. Post thành công không tự chứng minh tiền đã được thực hiện hoặc khoản đã clearing.

### 11.2. Phạm vi phải thống nhất

| Chiều so sánh | Điều cần khóa |
|---|---|
| Company code | Cùng pháp nhân và phạm vi kế toán |
| Tài khoản thực | Đúng bank account, house bank và account ID |
| Currency | Cùng đồng tiền/currency type |
| Ngày chốt | Cùng statement date/key date và các ngày post có hiệu lực |
| Nguồn số dư | Bank statement, G/L main, clearing hay cash forecast |
| Trạng thái | Đã post, test/draft, còn lỗi, reversed hoặc đã clearing |
| Phạm vi G/L | Main riêng hay shared reconciliation account |
| Open item | Mở tại ngày chốt khác với chỉ còn mở hiện tại |
| Giá trị | Số dư, doanh số thu/chi hoặc số tiền đang chuyển |

Số dư statement và available balance có thể khác vì những yếu tố ngân hàng đang giữ hoặc chưa hạch toán vào statement. Không gọi hai số bằng cùng một tên khi chưa xác định ý nghĩa.

### 11.3. Cầu nối main theo ca

~~~text
Số dư cuối main
= Số dư đầu
+ Các khoản tăng tiền đã ghi main
- Các khoản giảm tiền đã ghi main
~~~

Với ca chính:

~~~text
958 = 1.000 + 80 - 120 - 2
~~~

Nếu main 960 nhưng statement 958, phần lệch 2 có thể là phí chưa post trong tình huống tương tự ca. Tuy nhiên phải tìm dòng statement và document thực tế; không tự post expense 2 chỉ từ phép trừ khi nguyên nhân có thể là khác ngày hoặc thiếu một giao dịch khác.

### 11.4. Cầu nối clearing

Với B_OUT:

~~~text
Số Có chờ chi đầu
+ Khoản chi FI ghi mới
- Khoản ngân hàng đã đối ứng/được xử lý hợp lệ
= Số Có chờ xử lý cuối
~~~

Với B_IN, theo mô hình ca, theo dõi các khoản Nợ đã ghi thu và các khoản Có từ bước ngân hàng đối ứng. Nếu phát sinh thứ tự ngược trong luồng khác, dấu và trạng thái phải được đọc theo chứng từ.

Không ép clearing balance về 0 bằng một bút toán không có giao dịch gốc. Số dư khác 0 có thể là tiền đang chuyển hợp lệ, hoặc là lỗi cần xử lý; cần tuổi khoản, reference và trạng thái thực tế để phân loại.

### 11.5. Số dư 0 nhưng item chưa clearing

Giả sử B_OUT có Có 100 từ khoản chi P1 và Nợ 100 từ sao kê S1. Tổng bằng 0 nhưng cả hai vẫn open vì thiếu reference hoặc chưa thực hiện clearing. Đây là việc ghép các item, không phải thiếu thêm một khoản tiền.

Ngược lại, không clearing hai dòng bất kỳ chỉ vì cùng số tiền nếu chúng thuộc hai bank account hoặc hai giao dịch khác nhau. Trong mô hình shared G/L, phải giữ đủ house bank/account identity khi phân tích.

## 12. Chẩn đoán lỗi thường gặp

| Hiện tượng | Bằng chứng xem trước | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy ngân hàng | Country/key và danh mục | Sai country, sai quy tắc key hoặc chưa có master |
| Bank key bị từ chối | Country checks và dữ liệu ngân hàng | Không tắt check chỉ để nhận chuỗi nhập sai |
| Account active nhưng payment không chọn | Payment method/currency, bank determination và trạng thái | Thiếu điều kiện chọn hoặc phạm vi chưa đúng |
| Account ID đúng tên nhưng sai tiền tệ | Number/currency/holder và connectivity | Tên mã không chứng minh dữ liệu gốc |
| Payment dùng sai clearing G/L | Account determination, symbol/mask và approach | Sai nguồn derive hoặc mapping |
| Trường subaccount bị khóa | Loại account và derive logic | Có thể là hành vi tự xác định, không chỉ quyền |
| File import được nhưng account không nhận diện | Raw identifier, format mapping và master | Số tài khoản/IBAN/country hoặc normalization không khớp |
| Statement post sai main | Connectivity, account symbol và rule | Gắn nhầm tài khoản hoặc đích G/L |
| Main khớp nhưng AR/AP sai | Dòng subledger và reference | Nhận/chi sai đối tác hoặc ghi trùng bước clearing |
| Main bị tăng/giảm hai lần | Receipt/payment thủ công và statement documents | Trùng nghiệp vụ hoặc trộn hai luồng |
| Clearing dư lâu | Open items, payment status, statement và log | Chưa thực hiện, bị trả, thiếu đối ứng hoặc match sai |
| Clearing balance 0 nhưng vẫn còn open | Từng dòng và clearing document/date | Cần ghép đúng item, không thêm journal tiền |
| Shared G/L đúng tổng nhưng sai từng ngân hàng | House bank/account dimensions | Sai định danh hoặc báo cáo mất chiều |
| Đổi master nhưng giao dịch vẫn dùng dữ liệu cũ | Active revision, thời điểm proposal/file | Bản sửa chưa có hiệu lực hoặc dữ liệu giao dịch đã được tạo trước |
| Chuyển mô hình nhưng còn item cũ | G/L cũ/mới và migration log | Không giả định số dư chuyển kéo theo mọi open item |

Thứ tự chẩn đoán hữu ích là: xác nhận tiền thật và tài khoản thực, xác nhận định danh, đọc chứng từ, rồi kiểm tra master và cấu hình. Không đổi nhiều mapping cùng lúc để thử tới khi hết lỗi.

### 12.1. Sai tài khoản thực nhưng G/L đúng tổng

Nếu A và B dùng chung G/L, một khoản thu 80 vào B nhưng mang account ID của A có thể giữ tổng 958 đúng. Báo cáo từng ngân hàng và đối chiếu sao kê vẫn sai.

Cần sửa quan hệ hoặc chứng từ theo quy trình được hỗ trợ, giữ dấu vết. Không chuyển 80 giữa hai tài khoản thực ngoài ngân hàng chỉ để làm báo cáo khớp với dữ liệu đã nhập sai.

### 12.2. Ghi trực tiếp main rồi sao kê lại qua clearing

Một dòng main được ghi thủ công có thể hợp lệ trong một luồng, nhưng nếu sao kê sau đó tiếp tục tăng main như một nghiệp vụ mới thì phải kiểm tra trùng.

Không giải quyết bằng cách ghi thêm dòng tiền giả đối ứng clearing. Phải xác định luồng đúng, chứng từ nào ghi sai hoặc bước nào cần post/clear khác. Sửa theo nguồn và trạng thái, không chỉ triệt tổng.

### 12.3. Phân biệt lỗi dữ liệu với lỗi xử lý

Dữ liệu account có thể đúng nhưng statement rule sai. Rule có thể đúng nhưng file trả reference khác dự kiến. Cả hai có thể đúng nhưng chương trình chưa post do kỳ hoặc quyền.

Báo cáo lỗi cần đủ company code, house bank/account ID, format, statement/item, currency, amount, reference, thông báo và số document hiện có. Dữ liệu tài khoản nhạy cảm nên được che khi không cần toàn bộ số để khoanh vùng.

## 13. Tổ chức công việc thiết lập và kiểm chứng

| Bên tham gia | Kết quả cần cung cấp |
|---|---|
| Treasury/quản lý tài khoản | Chủ tài khoản, mục đích, hồ sơ ngân hàng và trạng thái vòng đời |
| FI-GL | Approach, G/L master, currency/open item và cách đối chiếu |
| FI-AP/FI-AR | Payment/receipt flow, đối tác và reference cần clearing |
| Người cấu hình payment/EBS | Bank selection, account determination, format và rules |
| Người quản lý quyền/workflow | Quyền sử dụng và dữ liệu active theo cơ chế áp dụng |
| Người kiểm chứng nghiệp vụ | Kỳ vọng số học, chứng từ và kết quả từng phạm vi |

Một hồ sơ bàn giao tốt cần có ma trận dữ liệu thực — company code/house bank/account ID — G/L main/clearing — payment method — statement rule. Không chỉ gửi ảnh master mà thiếu luồng bút toán.

Các ca kiểm chứng nên bao gồm:

- Tạo/readback master và connectivity đúng phạm vi.
- Khoản chi và khoản thu đi qua G/L đúng theo approach.
- Sao kê nhận diện đúng tài khoản, post đúng dấu và account.
- Clearing theo reference, kể cả trường hợp balance 0 nhưng chưa match.
- Currency hoặc account ID sai bị phát hiện trước khi kết luận hoàn tất.
- Một tài khoản thực khác dùng chung G/L vẫn được phân tích riêng.
- Thay dữ liệu hoặc chuyển mô hình không làm mất open item và lịch sử.

Bằng chứng cần là dữ liệu có hiệu lực, simulation khi cần, documents, log, số dư và clearing. Các bước kiểm chứng trong bài là nội dung học tập, không thay quy trình vận hành đầy đủ của doanh nghiệp.

## 14. Bài tập thực hành

Mỗi bài độc lập. Đơn vị triệu VND, không thuế/tỷ giá trừ khi nêu khác. Không cộng các nhánh.

### Bài 1 — Nhận diện đối tượng

Đánh giá đúng/sai và giải thích:

1. Bank key là số tài khoản tiền gửi của công ty.
2. C620/HB01/VND01 và C630/HB01/VND01 chắc chắn là cùng tài khoản.
3. Tạo bank account active tự tạo số dư đầu trong G/L.
4. House bank của công ty và bank details của nhà cung cấp là cùng phía dữ liệu.
5. Mỗi tài khoản thực luôn bắt buộc một G/L riêng trong mọi mô hình S/4HANA.
6. Số dư clearing bằng 0 chứng minh mọi item đã clearing.
7. Dùng chung G/L cho nhiều tài khoản làm mất nhu cầu theo dõi từng tài khoản thực.

### Bài 2 — Thu chi qua trung gian

Tài khoản có main đầu kỳ Nợ 800; B_OUT và B_IN đầu kỳ 0. Ghi chi FI 150 qua B_OUT, thu FI 60 qua B_IN. Sau đó sao kê xác nhận chi 150, thu 60 và phí 1,5.

Yêu cầu:

- Lập các bút toán.
- Tính main, B_OUT và B_IN sau hai chứng từ FI trước sao kê.
- Tính main sau từng dòng sao kê và cuối kỳ.
- Nêu các reference/clearing cần chứng minh để kết luận hoàn tất.
- Giải thích vì sao không ghi chi phí mua hàng 150 và doanh thu 60 thêm lần nữa từ bước thu/chi.

### Bài 3 — Shared bank reconciliation account

A và B cùng VND, đầu kỳ lần lượt 600 và 400, dùng B_SHARED theo thiết kế đã được xác nhận. A chi 120, chịu phí 2; B thu 80. Mọi nghiệp vụ đã post và hoàn tất.

Tính số dư từng tài khoản và tổng G/L. Một báo cáo chỉ có B_SHARED 958 có đủ để khẳng định A và B đúng riêng không? Nếu báo cáo bank account cũng có A/B, có cộng thêm tổng G/L 958 vào để tính tổng tiền không?

### Bài 4 — Mã dễ đọc nhưng mapping sai

Master của account ID VND01 trong C620/HB01 trỏ tới số tài khoản thực USD, currency USD, trong khi G/L balance sheet main được thiết kế cho tài khoản VND. Hồ sơ đã active nhưng chưa có giao dịch.

Nêu các mâu thuẫn cần xác minh và hướng chỉnh đúng nguồn trước kiểm chứng posting. Có được chỉ đổi tên account ID thành USD01 rồi kết luận toàn bộ cấu hình đúng không?

### Bài 5 — Clearing balance bằng 0

B_OUT có hai dòng Có: P1 100, P2 80; hai dòng Nợ từ sao kê: S1 100, S2 80. Tất cả cùng phạm vi tài khoản và có bằng chứng P1↔S1, P2↔S2. Tổng bằng 0 nhưng cả bốn dòng chưa có clearing document/date.

Yêu cầu giải thích trạng thái và việc cần làm. Có cần post thêm một journal tiền để đưa balance về 0 không? Nếu hai dòng cùng số tiền nhưng khác tài khoản thực trong shared G/L, có được ghép chỉ theo amount không?

### Bài 6 — Tổng nhìn đúng nhưng main bị ghi hai lần

Main đầu kỳ 100. Khách trả thật 50. Người dùng ghi tay Nợ main 50/Có customer 50 và clearing đúng customer. Sau đó statement rule tiếp tục post Nợ main 50/Có B_IN 50. B_IN đầu kỳ 0, không có dòng thu qua B_IN trước đó.

Tính main, B_IN và tổng có dấu main+B_IN. So với ngân hàng thực, phần nào sai? Vì sao tổng có dấu đúng chưa đủ kết luận không có lỗi? Nêu điều cần kiểm tra trước sửa.

### Bài 7 — Chuyển mô hình và item cũ

Main cũ 800 đã được chuyển đúng sang bank reconciliation account mới theo quy trình. Clearing chi cũ còn một open item Có 20; subaccount mới bằng 0. Chưa có dữ kiện chứng minh khoản 20 đã được thực hiện hoặc hủy.

Yêu cầu đánh giá câu “subaccount mới 0 nên không còn khoản chờ xử lý”. Nêu phạm vi và bằng chứng cần theo dõi. Có được xóa G/L cũ hoặc ghi triệt 20 mà không theo chứng từ gốc không?

## 15. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Bank key nhận diện ngân hàng theo country, khác bank account number |
| 2 | Sai | Company code là một phần của phạm vi nhận diện |
| 3 | Sai | Master active chưa tạo journal hay số dư |
| 4 | Sai | Một phía là tài khoản công ty, một phía là tài khoản đối tác |
| 5 | Sai | Shared bank reconciliation account có thể phục vụ nhiều house bank account phù hợp |
| 6 | Sai | Các dòng mở có thể bù tổng nhưng chưa clearing |
| 7 | Sai | Vẫn phải đối chiếu từng tài khoản thực và sao kê của nó |

### Đối chiếu Bài 2

Bút toán:

| Sự kiện | Nợ | Có | Số tiền |
|---|---|---|---:|
| Chi FI | Nhà cung cấp | B_OUT | 150 |
| Thu FI | B_IN | Khách hàng | 60 |
| Statement chi | B_OUT | Main | 150 |
| Statement thu | Main | B_IN | 60 |
| Phí | Chi phí ngân hàng | Main | 1,5 |

Sau hai chứng từ FI, main 800, B_OUT Có 150, B_IN Nợ 60. Tổng có dấu 800 - 150 + 60 = 710 phản ánh bộ tài khoản theo mô hình, chưa thay số dư ngân hàng thực cần xác nhận.

Sau statement chi, main 650; sau statement thu, main 710; sau phí, main 708,5. B_OUT và B_IN về 0 và cần clearing đúng từng cặp.

~~~text
800 - 150 + 60 - 1,5 = 708,5
~~~

Cần reference của payment/receipt và statement, chứng từ post, clearing document/date, đúng tài khoản thực, currency và ngày chốt. Hóa đơn đã ghi nhận chi phí/doanh thu trước đó; thanh toán giải quyết công nợ, không ghi lại giá trị bán/mua lần hai.

### Đối chiếu Bài 3

A còn 600 - 120 - 2 = 478. B còn 400 + 80 = 480. B_SHARED tổng 958.

Một dòng tổng 958 không đủ chứng minh phân bổ A/B đúng. Cần chiều tài khoản và bằng chứng từng statement. Không cộng thêm 958 vào A+B vì đó là cùng số tiền nhìn từ G/L.

### Đối chiếu Bài 4

Cần xác minh số tài khoản thực, chủ tài khoản, currency, mục đích, company code, connectivity và G/L assignment. Tên VND01 gợi VND nhưng không thay dữ liệu currency USD đang có; đồng thời G/L được thiết kế cho VND không phù hợp giả định tài khoản USD của đề.

Đổi tên ID có thể chỉ sửa mô tả/định danh, không tự sửa mọi assignment, payment method, format hoặc account currency. Chốt tài khoản nào cần tạo/sửa rồi cập nhật đầy đủ quan hệ được hỗ trợ và đọc lại dữ liệu có hiệu lực trước kiểm chứng posting.

### Đối chiếu Bài 5

Balance bằng -100 - 80 + 100 + 80 = 0, nhưng open item chưa clearing. Nếu bằng chứng đã xác nhận đúng cặp, thực hiện clearing theo chức năng phù hợp và kiểm tra document/date; không cần tạo một khoản tiền mới chỉ để đạt số dư vốn đã bằng 0.

Trong shared G/L không được ghép chỉ theo amount khi khác tài khoản thực hoặc reference. Cần giữ đủ phạm vi và quan hệ nghiệp vụ.

### Đối chiếu Bài 6

~~~text
Main = 100 + 50 + 50 = 200
B_IN = -50
Tổng có dấu = 200 - 50 = 150
Ngân hàng thực = 100 + 50 = 150
~~~

Main bị tăng hai lần cho cùng khoản 50 trong chuỗi đã cho; B_IN còn số Có không có dòng thu gốc đối ứng. Tổng có dấu 150 khớp ngân hàng không làm main 200 và clearing treo trở thành đúng.

Cần đọc receipt thủ công, statement rule, journal, customer clearing, reference và luồng được chọn. Sau đó sửa theo nguồn/trạng thái phù hợp; không tạo receipt 50 thứ ba hoặc một dòng ngân hàng giả để triệt B_IN.

### Đối chiếu Bài 7

Kết luận không còn khoản chờ là sai. Item Có 20 vẫn nằm trên clearing cũ; subaccount mới 0 chỉ nói phạm vi mới chưa có số dư đó.

Theo dõi G/L cũ/mới, migration log, payment gốc, trạng thái thực hiện, statement/return/cancellation và clearing. Không xóa lịch sử hoặc ghi triệt 20 mà không xác định cách giải quyết hợp lệ.

## 16. Tiêu chí hoàn thành

Thiết lập được kiểm chứng khi có thể đi từ hồ sơ tài khoản thực tới company code/house bank/account ID, G/L main/clearing và chứng từ thu chi bằng quan hệ rõ ràng. Dữ liệu active, lựa chọn thanh toán, nhận diện sao kê và bút toán phải nhất quán.

Với ca chính, main cuối 958 khớp statement, clearing thu/chi không còn item của các giao dịch đã hoàn tất, phí 2 được ghi đúng và AR/AP không bị xử lý trùng. Với mô hình shared G/L, cần chứng minh thêm từng tài khoản thực đúng, không chỉ tổng G/L. Hồ sơ phải giữ được khoản đang chuyển và lịch sử thay đổi để người vận hành tiếp theo đối chiếu đúng phạm vi.

