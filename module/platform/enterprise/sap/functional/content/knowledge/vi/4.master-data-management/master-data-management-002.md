# Business Partner, vai trò khách hàng hoặc nhà cung cấp và yêu cầu chuyển đổi khi phù hợp

## 1. Business Partner là điểm quản lý đối tác theo nhiều chức năng

Trong SAP S/4HANA, **Business Partner**, viết tắt là BP, là đối tượng trung tâm để quản lý thông tin đối tác và mở rộng theo các chức năng nghiệp vụ như khách hàng hoặc nhà cung cấp. Một thực thể có thể vừa mua hàng của doanh nghiệp vừa bán hàng cho doanh nghiệp; không cần mặc định tạo hai BP chỉ vì có hai quan hệ kinh doanh.

Tuy nhiên, tạo được BP với tên và địa chỉ chưa chứng minh đối tác đã dùng được để bán hàng, mua hàng, ghi công nợ hoặc thanh toán. Functional cần chọn vai trò đúng, duy trì dữ liệu ở đúng phạm vi tổ chức và kiểm tra sự nhất quán với đối tượng khách hàng hoặc nhà cung cấp liên quan.

Trong **SAP_FUNCTIONAL**, dữ liệu này đi qua tài chính, mua hàng, bán hàng và logistics; còn các giao dịch liên quan có thể ảnh hưởng sản xuất và kiểm soát chi phí. Vì vậy, bài tập trung vào cách nối thông tin BP với dữ liệu tổ chức, chứng từ và bút toán, đồng thời xác định khi nào cần xử lý chuyển đổi hoặc di chuyển dữ liệu.

Sau bài này, người học có thể:

- Phân biệt category, grouping, BP role và account group.
- Chọn đúng vai trò khách hàng hoặc nhà cung cấp theo mục tiêu nghiệp vụ.
- Nhận diện dữ liệu chung và dữ liệu theo company code, sales area hoặc purchasing organization.
- Phân biệt BP role với chức năng đối tác trên chứng từ và quyền của người dùng.
- Xác định phạm vi Customer/Vendor Integration khi chuyển hệ thống và phạm vi migration khi triển khai mới.
- Lập phép đối chiếu số lượng, ánh xạ và giao dịch sau chuyển đổi.

## 2. Bốn khái niệm cần phân biệt ngay khi tạo dữ liệu

### 2.1. BP category: bản chất của đối tác

BP category phân loại đối tác là Person, Organization hoặc Group. Nó ảnh hưởng những trường và cấu trúc dữ liệu có thể nhập, chẳng hạn tên cá nhân khác tên tổ chức.

Category không phải “khách hàng” hay “nhà cung cấp”. Một tổ chức có thể có cả hai chức năng đó. Cũng không dùng category để thay vai trò kế toán hoặc bán hàng.

SAP mô tả category cần được chọn khi tạo và không thay đổi sau khi BP đã được tạo. Vì vậy, cần kiểm tra đúng loại đối tượng trước khi lưu, thay vì coi đó là lựa chọn có thể sửa tùy ý sau này. [SAP Learning — Creating Business Partners](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-business-partners).

### 2.2. BP grouping: quy tắc cấp số và tổ chức mã

Grouping gắn BP với dải số và phương thức cấp số được cấu hình. Có thể là hệ thống cấp số nội bộ hoặc nhập số theo quy tắc bên ngoài trong phạm vi được hỗ trợ.

Grouping không đồng nghĩa ngành nghề hoặc nhóm giá của khách hàng. Không chọn grouping chỉ vì tên nghe giống nhóm kinh doanh cần phân tích.

Cần xác định grouping ngay từ đầu; SAP lưu ý không thay đổi gán grouping sau khi tạo. Mã BP thực tế phải theo quy tắc của hệ thống, không tự dùng số khách hàng cũ nếu chưa kiểm tra thiết kế cấp số. [SAP Learning — BP Groupings and Number Ranges](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-business-partners).

### 2.3. BP role: chức năng nghiệp vụ của đối tác

BP role cho biết BP được sử dụng trong chức năng nào và cho phép duy trì dữ liệu liên quan. Một BP có thể được bổ sung nhiều vai trò theo nhu cầu thực tế.

Ví dụ, cùng một tổ chức có vai trò khách hàng tài chính để ghi nhận phải thu và vai trò nhà cung cấp tài chính để ghi nhận phải trả. Dữ liệu chung được quản lý trong cùng BP, nhưng dữ liệu của từng chức năng và phạm vi tổ chức vẫn cần được duy trì.

### 2.4. Customer hoặc supplier account group

Account group của khách hàng hoặc nhà cung cấp phục vụ các quy tắc của đối tượng ứng dụng tương ứng, bao gồm các nội dung như cấp số và kiểm soát dữ liệu theo cấu hình.

BP grouping và account group không phải hai tên gọi của cùng một trường. Khi sử dụng tích hợp BP với customer/supplier, cần ánh xạ phù hợp giữa chúng và giữa các dải số. Một mã BP đẹp hoặc dải số không trùng chưa đủ chứng minh đồng bộ dữ liệu sẽ thành công.

| Khái niệm | Trả lời câu hỏi nào? | Không thay thế cho |
|---|---|---|
| Category | Đối tác là người, tổ chức hay nhóm? | Vai trò khách hàng/nhà cung cấp |
| Grouping | BP được cấp số theo quy tắc nào? | Account group hoặc nhóm kinh doanh tùy ý |
| BP role | Đối tác được dùng cho chức năng nào? | Quyền truy cập của người dùng |
| Account group | Đối tượng customer/supplier chịu quy tắc nào trong ứng dụng? | BP category hoặc grouping |

## 3. Các vai trò chuẩn cần nhận diện chính xác

| Vai trò chuẩn | Ý nghĩa | Phạm vi dữ liệu nghiệp vụ chính |
|---|---|---|
| FLCU00 | Customer (Financial Accounting), khách hàng tài chính | Company code |
| FLCU01 | Customer, khách hàng phục vụ bán hàng | Sales area |
| FLVN00 | Supplier (Financial Accounting), nhà cung cấp tài chính | Company code |
| FLVN01 | Supplier, nhà cung cấp phục vụ mua hàng | Purchasing organization |

SAP xác nhận vai trò khách hàng theo company code là FLCU00, còn vai trò bán hàng là FLCU01. Không đảo hai mã này trong hướng dẫn. [SAP KBA 2736246 — Appropriate Customer Roles](https://userapps.support.sap.com/sap/support/knowledge/en/2736246).

Đối với nhà cung cấp, FLVN00 phục vụ quan hệ phải trả; FLVN01 phục vụ cung cấp vật tư hoặc dịch vụ trong phạm vi mua hàng. [SAP Help — Supplier Roles](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/62d92bc3cc464ea7864dfcf5af57c3e6.html?locale=en-US).

Hệ thống có thể có vai trò hoặc nhóm vai trò được cấu hình riêng. Khi đó, cần đối chiếu role category và cách tích hợp thực tế, không chỉ tên mô tả. Bảng này dùng các mã chuẩn để định hướng người học.

### 3.1. Chọn vai trò theo nhu cầu, không gán tất cả theo thói quen

| Nhu cầu giả định | Phần dữ liệu cần xem xét |
|---|---|
| Chỉ ghi hóa đơn phải trả trực tiếp cho một đối tác tại C100 | Vai trò nhà cung cấp tài chính và dữ liệu C100 phù hợp |
| Tạo đơn mua và thực hiện chuỗi hóa đơn, thanh toán | Dữ liệu mua theo purchasing organization cùng dữ liệu tài chính cần cho chuỗi |
| Tạo đơn bán rồi hóa đơn và thu tiền | Dữ liệu bán theo sales area cùng dữ liệu tài chính cần cho chuỗi |
| Một đối tác vừa là khách vừa là nhà cung cấp | Hai nhóm chức năng trên cùng BP khi định danh và thiết kế cho phép |

Không khẳng định mọi BP phải có đủ bốn vai trò. Các vai trò được chọn theo quy trình và mô hình của dự án. Cũng không khẳng định một bước đầu chuỗi đã đòi hỏi mọi dữ liệu của tất cả bước sau; cần phân biệt điều kiện của riêng thao tác với điều kiện sẵn sàng đầu cuối.

## 4. Dữ liệu được duy trì ở những mức nào?

### 4.1. Dữ liệu chung

Các thông tin như tên, địa chỉ, cách liên hệ, định danh hoặc dữ liệu ngân hàng được quản lý theo cấu trúc BP và khả năng của hệ thống. Khi một BP có nhiều vai trò, thay đổi dữ liệu chung có thể được sử dụng bởi nhiều chức năng.

Đây vừa là lợi ích vừa là điểm cần quản trị: sửa địa chỉ của một BP dùng cả bán và mua có thể ảnh hưởng nhiều chứng từ hoặc đầu ra theo quy tắc ứng dụng. Không tạo bản sao chỉ để tránh phối hợp khi thực chất là cùng một đối tác.

Dữ liệu tên giống nhau chưa chứng minh cùng thực thể. Phải dùng tiêu chí định danh đã được doanh nghiệp thống nhất và nguồn dữ liệu có thẩm quyền.

### 4.2. Dữ liệu tài chính theo company code

Một khách hàng hoặc nhà cung cấp có thể được dùng tại nhiều company code. Cần duy trì dữ liệu cho từng phạm vi cần thiết, ví dụ tài khoản đối chiếu, điều kiện thanh toán, quy tắc thu hoặc trả tiền và trạng thái theo thiết kế.

Tồn tại BP ở mức chung hoặc có dữ liệu ở C100 không chứng minh đã được chuẩn bị cho C200. Tài khoản đối chiếu và các thiết lập tài chính phải phù hợp với hệ thống tài khoản và quy trình của từng đơn vị.

Không tạo bút toán số dư đầu kỳ chỉ bằng việc nhập số tiền vào dữ liệu BP. Số dư và khoản mục mở là phạm vi chuyển giao dịch kế toán riêng cần được đối chiếu.

### 4.3. Dữ liệu khách hàng theo sales area

Sales area gồm sales organization, distribution channel và division. Phần dữ liệu khách hàng tại mức này phục vụ các quy tắc bán hàng, giao hàng và hóa đơn theo phạm vi ứng dụng.

Một khách hàng có thể dùng nhiều sales area với các giá trị khác nhau hoặc có cơ chế tham chiếu theo thiết kế. Cần kiểm tra đúng bộ ba, không chỉ tên sales organization.

### 4.4. Dữ liệu nhà cung cấp theo purchasing organization

Phần dữ liệu mua hàng gắn với purchasing organization tương ứng. Tùy nghiệp vụ, có thể có các dữ liệu hoặc quan hệ bổ sung cần kiểm tra ở phạm vi khác.

Không lấy plant thay cho purchasing organization trong bước xác định thiếu dữ liệu. Một plant có nhu cầu mua không tự tạo dữ liệu mua của nhà cung cấp tại tổ chức mua đang sử dụng.

### 4.5. Sơ đồ dữ liệu của một BP dùng nhiều chức năng

```mermaid
flowchart TD
    BP[BP của một tổ chức được định danh] --> G[Dữ liệu chung]
    BP --> C[Chức năng khách hàng]
    BP --> V[Chức năng nhà cung cấp]
    C --> CF[FLCU00: dữ liệu theo company code]
    C --> CS[FLCU01: dữ liệu theo sales area]
    V --> VF[FLVN00: dữ liệu theo company code]
    V --> VP[FLVN01: dữ liệu theo purchasing organization]
```

Sơ đồ minh họa mức tổ chức, không khẳng định các phần dữ liệu tự được tạo đầy đủ chỉ bằng thêm vai trò.

## 5. Phân biệt BP role, partner function và quyền người dùng

### 5.1. BP role khác chức năng đối tác trên chứng từ

Trong bán hàng, một giao dịch có thể phân biệt bên đặt hàng, bên nhận hàng, bên nhận hóa đơn và bên trả tiền. Trong mua hàng cũng có các chức năng như nhà cung cấp, bên xuất hóa đơn hoặc bên được thanh toán theo quy trình.

Các chức năng đối tác này mô tả ai làm gì trong một quan hệ hoặc giao dịch. Chúng không đồng nghĩa các mã BP role FLCU00, FLCU01, FLVN00 hoặc FLVN01.

Ví dụ, có FLCU01 không tự chứng minh quy tắc xác định bên nhận hàng trên đơn bán đã đúng. Cần kiểm tra chức năng đối tác, quan hệ và dữ liệu chứng từ tương ứng.

### 5.2. BP role khác business role của người dùng

Thêm FLVN00 cho đối tác không cấp quyền kế toán công nợ cho người đang đăng nhập. BP role thuộc dữ liệu đối tác; business role hoặc quyền truy cập thuộc tài khoản người dùng theo mô hình hệ thống.

Nếu người dùng không thấy ứng dụng hoặc không sửa được một phần dữ liệu, cần kiểm tra quyền và phạm vi bên cạnh dữ liệu BP. Không thêm vai trò đối tác để xử lý một lỗi quyền người dùng.

### 5.3. Một BP có hai phía công nợ không tự bù trừ

Giả sử cùng một BP có phải thu 200.000.000 VND và phải trả 150.000.000 VND trong các giao dịch độc lập. Có thể tính chênh số học 50.000.000 VND, nhưng không được kết luận hệ thống đã tự tất toán 150.000.000 VND.

Cần xem quy trình, dữ liệu liên kết, điều kiện và quyền xử lý bù trừ được thiết kế. Hai vai trò cùng tồn tại giúp quản lý định danh; chúng không tự thay thế bước clearing, thanh toán hoặc quyết định nghiệp vụ.

## 6. Customer/Vendor Integration và quan hệ dữ liệu ứng dụng

### 6.1. CVI giải quyết điều gì?

**Customer/Vendor Integration**, thường viết tắt là CVI và cũng được gọi là Customer/Supplier Integration trong tài liệu mới, kết nối dữ liệu BP với customer hoặc supplier tương ứng.

BP là đối tượng dẫn dắt khi tạo hoặc duy trì dữ liệu khách hàng/nhà cung cấp theo cách tiếp cận SAP S/4HANA. Điều đó không có nghĩa dữ liệu ứng dụng customer/supplier không còn tồn tại hoặc không cần kiểm tra. Khi lỗi đồng bộ, BP có thể chưa đủ các phần để nghiệp vụ sử dụng đúng.

SAP nêu CVI là điều kiện cần cho chuyển đổi SAP ERP sang SAP S/4HANA trong kịch bản tương ứng. [SAP Help — Business Partner Approach](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/25b46c8241fd4852bf7876d87bed8fd0.html).

### 6.2. Những nội dung cần đồng bộ về thiết kế

- BP grouping và account group tương ứng.
- Dải số, cấp số và quy tắc giữ hoặc đổi mã.
- Vai trò hoặc role category cần cho customer/supplier.
- Thuộc tính trường, dữ liệu bắt buộc và ánh xạ giá trị.
- Dữ liệu định danh, địa chỉ, liên hệ và quan hệ liên quan.
- Phạm vi tổ chức và trạng thái.
- Chiều đồng bộ và cách theo dõi lỗi phù hợp từng giai đoạn.

Một trường bắt buộc ở phía đích nhưng không có dữ liệu nguồn phải được xử lý bằng quy tắc nghiệp vụ và ánh xạ đúng. Không điền một giá trị tùy ý chỉ để làm hết lỗi kỹ thuật.

### 6.3. BP number không bắt buộc bằng customer hoặc supplier number

SAP cho phép thiết kế cấp số có hoặc không dùng cùng số giữa BP và customer/supplier trong các phạm vi tương ứng. Lựa chọn same number cần các điều kiện dải số và cấp số phù hợp. [SAP Learning — CVI Number Assignment](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s4hana/managing-business-partners).

Cần lưu ánh xạ rõ ràng, ví dụ:

| Loại khóa | Giá trị minh họa |
|---|---|
| Khóa BP đích | BP được hệ thống cấp theo thiết kế |
| Customer number liên quan | Số customer thực tế |
| Supplier number liên quan | Số supplier thực tế nếu có |
| Khóa nguồn | Hệ thống nguồn, loại đối tượng và số nguồn |

Không so chuỗi số rồi kết luận cùng hoặc khác thực thể. Hai loại đối tượng có thể dùng trùng số mà là hai tổ chức khác nhau; cùng một tổ chức cũng có thể có số customer và supplier khác nhau.

## 7. Khi nào cần xử lý chuyển đổi?

### 7.1. System conversion từ SAP ERP sang SAP S/4HANA

Đây là trường hợp cần xác định yêu cầu CVI theo conversion guide của release đích. Công việc gồm khảo sát dữ liệu hiện hữu, chuẩn bị cấu hình, xử lý lỗi, đồng bộ và xác minh các đối tượng cùng liên kết.

Không giới hạn phạm vi bằng cách chỉ lấy các đối tác đang phát sinh giao dịch gần đây nếu hướng dẫn chuyển đổi yêu cầu rộng hơn. SAP nêu cả các đối tượng và liên hệ liên quan có cờ xóa trong phạm vi chuyển đổi tương ứng. Quy tắc chọn và trường hợp ngoại lệ phải theo hướng dẫn chính thức của hệ thống đích.

Các hoạt động kỹ thuật hoặc công cụ kiểm tra cần được chọn theo release và môi trường. Bài này trình bày trách nhiệm và tiêu chí, không đưa một danh sách transaction áp dụng cho mọi dự án.

### 7.2. Triển khai mới với dữ liệu từ hệ thống nguồn

Một triển khai mới có thể cần nạp BP, customer, supplier, liên hệ và dữ liệu tổ chức bằng các migration object được hỗ trợ. Đây không phải cùng công việc với chuyển đổi kỹ thuật toàn bộ một hệ thống ERP hiện hữu.

Cần đọc tài liệu migration object đúng edition và release để biết đối tượng nào tạo mới, đối tượng nào mở rộng, phụ thuộc, giới hạn và trình tự. Không mặc định một tệp BP chung đã bao phủ mọi phần khách hàng và nhà cung cấp.

Tài liệu SAP cho migration object Customer có bước xác minh dữ liệu sau tải bằng các ứng dụng tương ứng. Điều này nhấn mạnh tải thành công cần được bổ sung bằng kiểm tra dữ liệu đích. [SAP Help — Customer Migration Object](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/b251af240d9c41e9b9baf94603b9491a.html?locale=en-US&state=PRODUCTION&version=2608.500).

### 7.3. Mở rộng BP đã có trong SAP S/4HANA

Nếu đối tác đã tồn tại đúng định danh, công việc có thể chỉ là bổ sung vai trò hoặc mức tổ chức. Không tạo BP mới chỉ vì thiếu sales area hoặc purchasing organization.

Trước khi mở rộng, kiểm tra liên kết, phạm vi đã có và quyền. Nếu dữ liệu nguồn về cùng thực thể mâu thuẫn, cần chủ dữ liệu quyết định giá trị có thẩm quyền trước khi cập nhật phần chung.

| Tình huống | Hướng xử lý chính |
|---|---|
| Chuyển toàn hệ thống ERP hiện hữu | Kiểm tra CVI và điều kiện system conversion |
| Đưa dữ liệu chọn lọc vào hệ thống triển khai mới | Thiết kế migration và đối chiếu theo object được hỗ trợ |
| Đối tác đã có, cần thêm chức năng hoặc phạm vi | Mở rộng đối tượng hiện hữu theo thiết kế |
| Có hai bản ghi nghi là trùng | Xác minh định danh và quy trình xử lý trùng; không tự gộp bằng tên hoặc số |

## 8. Trình tự chuẩn bị dữ liệu chuyển đổi hoặc migration

### Bước 1: Chốt phạm vi và nguồn có thẩm quyền

Liệt kê hệ thống nguồn, loại đối tượng, mức tổ chức, liên hệ, dữ liệu ngân hàng, định danh, trạng thái và các nội dung bổ sung cần chuyển. Ghi rõ phần không nằm trong BP, như số dư hoặc khoản mục mở phải được xử lý theo phạm vi riêng.

### Bước 2: Phân tích định danh và dữ liệu trùng

So sánh bằng tiêu chí được phê duyệt: định danh pháp lý, địa chỉ, quan hệ và bằng chứng phù hợp. Các giá trị giống nhau chỉ là dấu hiệu cần kiểm tra, không phải lệnh tự động gộp.

Nếu cùng một nguồn customer và supplier đại diện cho cùng thực thể, cần quyết định phương án BP đích theo khả năng công cụ và quy tắc dự án. Nếu là hai thực thể khác nhau nhưng cùng số nguồn, phải giữ phân biệt bằng loại đối tượng và hệ thống nguồn.

### Bước 3: Thiết kế ánh xạ và cấp số

Lập ánh xạ category, grouping, account group, vai trò, mã tổ chức và các giá trị danh mục. Đánh giá va chạm số trước khi chọn same number. Không thay mã nguồn đã dùng trong tích hợp mà không có kế hoạch cập nhật tham chiếu.

### Bước 4: Làm sạch và hoàn thiện dữ liệu

Xử lý trường bắt buộc, địa chỉ, mã quốc gia/ngôn ngữ, dữ liệu tổ chức, tài khoản và trạng thái theo tiêu chí của dự án. Không sử dụng giá trị giả như phương án lấp thiếu nếu bài yêu cầu dữ liệu có nghĩa nghiệp vụ.

### Bước 5: Chạy thử và phân loại lỗi

Kiểm tra dữ liệu, thực hiện mô phỏng hoặc chạy thử theo công cụ, ghi lỗi và người phụ trách. Tách lỗi ánh xạ, cấp số, thiếu dữ liệu, phạm vi tổ chức và đồng bộ khỏi lỗi quyền hoặc môi trường.

### Bước 6: Xác minh dữ liệu đích và nghiệp vụ

Đọc BP, vai trò, phạm vi, liên kết customer/supplier và thuộc tính trọng yếu. Sau đó chạy các giao dịch mẫu tương ứng với mục tiêu. Không chỉ xem số lượng bản ghi đã tải.

### Bước 7: Quản lý thay đổi đến thời điểm chuyển

Nếu nguồn vẫn thay đổi sau lần thử, cần quy tắc delta, chốt dữ liệu và xử lý lại. Khi chạy lại, kiểm tra khóa nguồn và kết quả đã có để tránh tạo BP trùng. Chỉ giữ dấu “thành công” của công cụ không đủ thay thế bảng ánh xạ cuối cùng.

## 9. Tình huống ánh xạ: bốn khách hàng và ba nhà cung cấp

### 9.1. Dữ kiện học tập

Một dự án mới có bốn bản ghi customer và ba bản ghi supplier từ cùng hệ thống nguồn. Không có BP đích sẵn, không có liên hệ hoặc đối tượng bổ sung trong phạm vi đếm. Mọi tên trong bảng đều là tên giả định.

| Khóa nguồn đầy đủ | Tên giả định | Kết luận định danh đã được chủ dữ liệu xác nhận |
|---|---|---|
| CUST:100000 | Công ty An Phát | Cùng thực thể với SUPP:800000 |
| CUST:200000 | Công ty Bình Minh | Khác thực thể với SUPP:200000 |
| CUST:300000 | Công ty Nam Sơn | Chỉ là khách hàng trong phạm vi |
| CUST:400000 | Công ty Hoàng Long | Chỉ là khách hàng trong phạm vi |
| SUPP:800000 | Công ty An Phát | Cùng thực thể với CUST:100000 |
| SUPP:200000 | Công ty Đại Dương | Khác thực thể với CUST:200000 |
| SUPP:900000 | Công ty Đông Phương | Chỉ là nhà cung cấp trong phạm vi |

Phương án của dự án là một BP cho cặp An Phát đã được xác nhận cùng thực thể; mỗi thực thể khác có BP riêng. Công cụ và quy trình đích được xác nhận hỗ trợ phương án. Không tự gán số BP đích trong bài; hệ thống cấp theo thiết kế phù hợp.

Giả định cả bốn customer cần dữ liệu FI tại C100 và dữ liệu bán tại sales area S1AB/D1/P1. Cả ba supplier cần dữ liệu FI tại C100 và dữ liệu mua tại purchasing organization P100. Không có phạm vi tổ chức nào khác.

### 9.2. Số lượng mong đợi

```text
Tổng bản ghi vai trò nguồn = 4 customer + 3 supplier = 7
Một cặp customer/supplier đã xác nhận cùng thực thể
BP đích theo phương án = 4 + 3 − 1 = 6
```

Số lượng phạm vi chức năng mong đợi:

| Chỉ tiêu | Kỳ vọng theo dữ kiện |
|---|---:|
| BP theo thực thể | 6 |
| Customer được ánh xạ | 4 |
| Supplier được ánh xạ | 3 |
| Phần customer FI tại C100 | 4 |
| Phần customer sales tại S1AB/D1/P1 | 4 |
| Phần supplier FI tại C100 | 3 |
| Phần supplier purchasing tại P100 | 3 |
| BP có cả chức năng customer và supplier | 1 |

Các chỉ tiêu mô tả số đối tượng/phạm vi trong tình huống, không phải phép đếm tùy ý các dòng kỹ thuật ở mọi bảng. Khi dùng báo cáo công cụ, phải xác định báo cáo đang đếm BP, object nguồn, vai trò hay mức tổ chức.

### 9.3. Hai sai lầm cần tránh

**Gộp theo số:** CUST:200000 và SUPP:200000 có cùng phần số nhưng là hai thực thể khác nhau. Gộp chúng làm một BP sẽ sai định danh và có thể trộn thông tin thanh toán, địa chỉ hoặc công nợ.

**Tách theo loại đối tượng:** CUST:100000 và SUPP:800000 là cùng An Phát theo dữ kiện đã xác nhận. Tạo hai BP chỉ vì mã khác nhau sẽ trái phương án và có thể làm dư một BP.

Nếu hệ thống ra 7 BP, cần kiểm tra cặp An Phát có bị tách không. Nếu ra 5, cần kiểm tra có gộp nhầm hai thực thể không. Tuy vậy, tổng số đúng 6 vẫn chưa chứng minh ánh xạ đúng: một gộp sai và một tách sai có thể bù nhau về số lượng.

## 10. Kiểm thử nghiệp vụ sau khi có vai trò

### 10.1. Kiểm tra tĩnh

Đối chiếu từng khóa nguồn với BP đích và mã customer/supplier thực tế. Kiểm tra category, grouping, dữ liệu chung, vai trò, phạm vi và trạng thái. Với An Phát, xác nhận có đủ hai nhóm chức năng trên đúng BP theo thiết kế.

### 10.2. Kiểm tra chuỗi mua hàng mẫu

Chọn một supplier có FLVN01 tại P100 và FLVN00 tại C100 theo dữ kiện. Tạo đơn mua hoặc kiểm tra khả năng sử dụng theo bài; tiếp tục các bước nhận hàng, hóa đơn và thanh toán chỉ khi chúng nằm trong phạm vi thực hành đã chuẩn bị.

Bằng chứng cần nối supplier, purchasing organization, company code, chứng từ và bút toán liên quan. Nếu tạo được đơn mua nhưng không ghi được hóa đơn, kiểm tra dữ liệu FI, quyền và các điều kiện kế toán; không kết luận vai trò mua hàng tự bao phủ phần công nợ.

### 10.3. Kiểm tra chuỗi bán hàng mẫu

Chọn customer có FLCU01 tại S1AB/D1/P1 và FLCU00 tại C100 theo dữ kiện. Kiểm tra đối tác trên đơn bán, chức năng đối tác, điều kiện và phạm vi. Nếu bài đến hóa đơn, đối chiếu customer ghi công nợ và tài khoản liên quan.

Có tên khách trên đơn không chứng minh bên trả tiền, nhận hóa đơn hoặc nhận hàng đã đúng. Những chức năng này cần được kiểm tra trên dữ liệu và chứng từ.

### 10.4. Ca âm cần có

| Ca | Mục tiêu |
|---|---|
| BP chỉ có dữ liệu chung | Chứng minh không tự sẵn sàng cho mọi nghiệp vụ |
| Thiếu company code cần dùng | Nhận diện thiếu mở rộng tài chính đúng phạm vi |
| Thiếu sales area hoặc purchasing organization | Phân biệt lỗi phạm vi với thiếu BP |
| Vai trò đúng nhưng trường bắt buộc thiếu | Kiểm tra chất lượng dữ liệu và quy tắc đồng bộ |
| Cùng số nguồn nhưng khác loại/thực thể | Chứng minh không ánh xạ nhầm |
| Chạy lại cùng khóa nguồn | Kiểm tra không tạo thêm đối tượng ngoài ý định |
| BP có cả AR và AP | Chứng minh không tự coi các khoản đã được bù trừ |

Các ca thiếu dữ liệu phải dùng bộ thử được giao, không xóa vai trò hoặc dữ liệu của đối tác đang dùng chung chỉ để tạo lỗi.

## 11. Chẩn đoán vấn đề theo đúng lớp

| Hiện tượng | Hướng kiểm tra |
|---|---|
| BP đã có nhưng không mua được | Vai trò supplier, purchasing organization, trạng thái và điều kiện giao dịch |
| Mua được nhưng chưa ghi công nợ được | Phần FI ở company code, tài khoản đối chiếu, kỳ, quyền và lỗi cụ thể |
| Không bán được tại kênh mới | Sales area, phần khách hàng, tham chiếu dùng chung và trạng thái |
| Không tạo hoặc mở rộng được vai trò | Quy tắc dữ liệu, category, account group, mapping, trường bắt buộc và quyền |
| BP number khác customer/supplier number | Kiểm tra thiết kế cấp số và liên kết; khác số chưa phải lỗi |
| Có hai BP tên giống nhau | Xác minh định danh, nguồn và quyết định dữ liệu; không tự gộp |
| Công cụ báo lỗi đồng bộ | Kiểm tra object nguồn/đích, thông báo và dữ liệu/ánh xạ; không chỉ thử lưu lại |
| Nạp đủ số dòng nhưng nghiệp vụ sai | Đối chiếu tổ chức, trường quan trọng, quan hệ và giao dịch mẫu |

Không sửa trực tiếp các liên kết kỹ thuật hoặc dữ liệu bảng để làm báo cáo số lượng khớp. Cần dùng cách bảo trì, công cụ chuyển đổi hoặc migration được hỗ trợ và giữ bằng chứng thay đổi.

## 12. Bài tập tự kiểm tra

### Đề bài

Dùng bộ dữ kiện bảy bản ghi ở mục 9. Sau lần thử, nhóm báo cáo:

- Có 6 BP nên kết luận ánh xạ đã đúng.
- BP An Phát chỉ có FLVN01, nhưng nhóm cho rằng đủ cho cả đơn mua lẫn mọi bước công nợ.
- Khách Bình Minh có FLCU00 tại C100 nên được coi là dùng được ở mọi sales area.
- Nhóm muốn bật same number cho tất cả đối tượng mà chưa phân tích trùng số.
- Công nợ phải thu và phải trả của An Phát được cộng bù trên Excel rồi ghi trạng thái “đã clearing”.

Hãy sửa các nhận định, nêu số phạm vi chức năng cần kiểm tra và đề xuất bằng chứng để chấp nhận dữ liệu.

### Gợi ý tự đối chiếu

**Số lượng:** 6 BP là điều kiện đếm theo phương án, chưa đủ chứng minh ánh xạ. Phải kiểm tra An Phát được gộp đúng và hai nguồn 200000 vẫn là hai thực thể riêng; sau đó đối chiếu mọi nguồn với đích.

**Nhà cung cấp:** FLVN01 phục vụ phần mua hàng; chuỗi có ghi công nợ ở C100 cần dữ liệu supplier FI phù hợp, thường qua FLVN00 theo vai trò chuẩn, cùng các điều kiện khác. Tạo đơn mua thành công không thay kiểm chứng hóa đơn và bút toán.

**Khách hàng:** FLCU00 là phần FI theo company code. Phần bán hàng chuẩn là FLCU01 theo sales area; không suy mọi sales area đã có dữ liệu chỉ từ C100.

**Cấp số:** Same number cần thiết kế dải số, phương thức cấp và mapping phù hợp. Hai nguồn cùng số có thể là hai thực thể khác nhau. Nếu không cùng số, vẫn cần liên kết chính xác và bảng ánh xạ.

**Clearing:** Bù số trên Excel không thực hiện clearing trong SAP. Cần quy trình và chứng từ phù hợp để xác nhận trạng thái. Một BP có cả vai trò không tự xóa nghĩa vụ hai phía.

**Phạm vi cần kiểm tra:** Bốn customer FI tại C100, bốn customer sales tại S1AB/D1/P1, ba supplier FI tại C100 và ba supplier purchasing tại P100, theo dữ kiện. Giữ bảng nguồn/đích, vai trò, dữ liệu trọng yếu, kết quả công cụ và giao dịch mẫu cùng bằng chứng kế toán nếu có.

## 13. Tiêu chí chấp nhận

Dữ liệu BP đạt mục tiêu khi định danh đúng, vai trò đúng chức năng, phạm vi tổ chức đủ cho quy trình và liên kết customer/supplier nhất quán. Với chuyển đổi hoặc migration, còn cần đối chiếu ánh xạ, số lượng theo đúng định nghĩa, lỗi còn mở và khả năng sử dụng dữ liệu trong giao dịch mẫu.

BP không chỉ là một mã đối tác mới. Đây là điểm quản lý thông tin chung cùng các chức năng nghiệp vụ cần được thiết kế, chuẩn bị và kiểm chứng xuyên phân hệ.
