# Xác định đối tượng dữ liệu chủ theo phiên bản và mô hình đối tác đang sử dụng

## Mục tiêu học tập

Trước khi tạo một mã mới hoặc thiết kế file nạp dữ liệu, người làm SAP Functional cần biết đối tượng nào thật sự phải có trong hệ thống đích. “Nhà cung cấp”, “khách hàng”, “Business Partner”, “vật tư” và “tài khoản” có thể được quản lý bằng các mô hình khác nhau theo sản phẩm và phiên bản. Tên trên biểu mẫu cũ hoặc tên ứng dụng đang mở chưa đủ để xác định cấu trúc dữ liệu cần chuẩn bị.

Nhận diện sai đối tượng có thể dẫn tới tạo trùng đối tác, bỏ sót dữ liệu kế toán, dùng nhầm mã trên giao diện hoặc duy trì dữ liệu vật tư ở sai cấp tổ chức. Lỗi thường chỉ lộ ra khi quy trình mua, bán, sản xuất hoặc logistics đi tới hóa đơn và bút toán.

Sau bài học, bạn có thể:

- Xác định mô hình dữ liệu chủ từ nền tảng và phạm vi nghiệp vụ đã xác minh.
- Phân biệt BP, customer và supplier cùng các vai trò, phạm vi tổ chức và định danh liên quan.
- Xây danh mục dữ liệu chủ cần thiết cho FI, CO, MM, SD, PP và logistics.
- Phân biệt tạo đối tượng mới, bổ sung vai trò, mở rộng cấp tổ chức và cập nhật thuộc tính.
- Kiểm chứng dữ liệu qua chứng từ và kết quả nghiệp vụ thay vì chỉ kiểm tra thông báo lưu thành công.

Các mã và dữ kiện ví dụ là giả lập. Tên công cụ, trường bắt buộc, cơ chế đồng bộ và khả năng được phép thay đổi phải được kiểm tra theo SAP ECC hoặc SAP S/4HANA, release, edition và mô hình quản trị dữ liệu thực tế.

## 1. Xác định ba lớp trước khi lập danh mục dữ liệu chủ

### 1.1. Lớp sản phẩm và phiên bản

Cần có tên sản phẩm ERP, release, edition khi liên quan và những thành phần ảnh hưởng phạm vi. SAP HANA là cơ sở dữ liệu; SAP Fiori là kênh và trải nghiệm ứng dụng. Hai nhãn này không thay thế kết luận hệ thống là ECC hay S/4HANA.

Nếu thiết kế cho dự án chuyển đổi, ghi riêng nguồn và đích. Dữ liệu có sẵn ở nguồn có thể cần ánh xạ hoặc chuyển đổi sang mô hình đích; không vì nguồn có trường tương tự mà coi việc nạp trực tiếp đã hợp lệ.

### 1.2. Lớp mô hình ứng dụng và đối tác

Cần xác định:

- Hệ thống đang quản lý customer/vendor truyền thống, BP làm đối tượng dẫn đầu, hay có thêm giải pháp quản trị dữ liệu liên quan.
- Dữ liệu được tạo hoặc thay đổi ở hệ thống nào, rồi phân phối đến đâu.
- Đối tượng nào là nguồn có thẩm quyền cho từng nhóm thuộc tính.
- Công cụ hoặc giao diện nào được phép dùng trong hệ thống đích.

Có màn hình BP không tự chứng minh mọi customer/vendor trong landscape đã được quản lý đúng theo mô hình S/4HANA. Ngược lại, tên “supplier” trong một ứng dụng không đủ để bỏ qua việc xác nhận BP và quan hệ customer/supplier ở backend.

### 1.3. Lớp quy trình và tổ chức

Một đối tác có thể dùng được cho mua hàng ở tổ chức P100 nhưng thiếu dữ liệu công nợ tại company code VN01. Một vật tư có thể có dữ liệu ở plant HN01 nhưng chưa dùng được cho sản xuất hoặc bán ở phạm vi khác.

Do đó, một dòng danh mục nên được hiểu là:

> Đối tượng nào, phục vụ bước nào, trong hệ thống và phạm vi tổ chức nào, có định danh gì, cần những nhóm thuộc tính nào?

Không chỉ ghi “cần 100 nhà cung cấp và 500 vật tư”. Số lượng đối tượng không cho biết số phạm vi tổ chức cần duy trì hoặc mức sẵn sàng cho quy trình.

## 2. Dữ liệu chủ khác cấu hình và chứng từ

| Loại thông tin | Bản chất | Ví dụ |
|---|---|---|
| Cấu hình | Quy tắc hoặc lựa chọn hệ thống hỗ trợ để vận hành nghiệp vụ | Nhóm tài khoản, khoảng số, loại dữ liệu và quy tắc xác định phù hợp |
| Dữ liệu chủ | Thông tin được dùng lại để thực hiện và kiểm soát giao dịch | Đối tác, vật tư, tài khoản, cost center, BOM |
| Dữ liệu giao dịch | Ghi nhận yêu cầu, cam kết hoặc sự kiện trong quy trình | Đơn mua, đơn bán, nhận hàng, hóa đơn, lệnh sản xuất |
| Dữ liệu số dư hoặc trạng thái | Kết quả được xác định từ các nghiệp vụ và cơ chế lưu giữ liên quan | Tồn kho, khoản mở, số dư tài khoản |
| Danh mục/ánh xạ quản trị | Thông tin giúp nhận diện và liên kết các mô hình | Mã nguồn–đích, chủ dữ liệu, trạng thái xác minh |

Các đối tượng có quan hệ với nhau. Cấu hình quyết định nhóm thuộc tính hoặc hành vi, dữ liệu chủ cung cấp đầu vào, chứng từ ghi nhận giao dịch và báo cáo phản ánh kết quả. Một số loại dữ liệu có cách phân loại chuyên biệt theo ứng dụng; cần giữ mục đích quản lý rõ thay vì tranh luận tên gọi tách khỏi quy trình.

Không dùng tên bảng kỹ thuật làm toàn bộ định nghĩa nghiệp vụ. Một đối tượng có thể có nhiều phần dữ liệu; một ứng dụng có thể hiển thị nhiều đối tượng liên kết trong cùng màn hình.

## 3. Customer và vendor trong mô hình ECC truyền thống

### 3.1. Vendor/supplier

Trong mô hình vendor truyền thống, cần phân biệt:

| Nhóm dữ liệu | Phạm vi chính | Ví dụ mục đích |
|---|---|---|
| Dữ liệu chung | Phạm vi dùng chung của đối tác trong hệ thống | Tên, địa chỉ, thông tin liên hệ |
| Dữ liệu company code | Từng company code | Tài khoản đối chiếu và thông tin xử lý kế toán liên quan |
| Dữ liệu mua | Từng purchasing organization và các phần chi tiết khi áp dụng | Tiền tệ đơn mua, điều kiện giao dịch và kiểm soát mua |

SAP mô tả rõ dữ liệu mua phải sẵn sàng trước khi đặt hàng với vendor, còn dữ liệu kế toán cần cho xử lý hóa đơn và thanh toán. Vì vậy, tìm thấy mã vendor ở cấp chung không đủ kết luận toàn bộ quy trình mua đã có dữ liệu. [SAP Help — Vendor Master Data](https://help.sap.com/docs/SAP_ERP/a58165ba587b4a7ebd5930c381a11649/437eb65334e6b54ce10000000a174cb4.html).

Nếu vendor đã tồn tại nhưng thiếu company code, cần đánh giá mở rộng dữ liệu cho company code đó. Không tự tạo vendor mới chỉ để có một bản ghi “của kế toán”.

### 3.2. Customer

Dữ liệu customer thường có phần chung, company code và sales area. Sales area kết hợp sales organization, distribution channel và division theo mô hình bán hàng liên quan.

Một customer dùng được ở một sales area chưa tự dùng được ở sales area khác. Tương tự, dữ liệu bán không tự thay thế dữ liệu tài chính cho đối tác phải thu có liên quan.

Các chức năng hiển thị hoặc duy trì dữ liệu customer có thể yêu cầu company code hoặc sales area; nếu không chọn phạm vi, người dùng có thể chỉ đang nhìn phần dữ liệu chung. [SAP Help — Processing Customer Master Records](https://help.sap.com/docs/SAP_ERP/3d9b4e6529de433bac82328613bca800/1500be532789b44ce10000000a174cb4.html).

### 3.3. Không suy rằng mọi ECC giống nhau

Một landscape ECC có thể có thêm BP, CVI, MDG hoặc giải pháp ngành. Phải kiểm tra mô hình đang vận hành và công cụ được cho phép. Tài liệu cho một hệ thống ECC tối giản không đủ để kết luận một giải pháp bổ sung trong doanh nghiệp không tồn tại hoặc không quan trọng.

## 4. Business Partner trong S/4HANA: dẫn đầu không có nghĩa mọi đối tượng biến thành một mã

### 4.1. BP là đối tượng dẫn đầu cho customer/supplier

Trong S/4HANA, BP là đối tượng dẫn đầu khi tạo và quản lý customer/supplier. Customer/Vendor Integration, thường viết CVI, liên kết những phần dữ liệu tương ứng. Khi chuyển đổi từ SAP ERP, đây là phần cần phân tích và chuẩn bị theo hướng dẫn chuyển đổi đúng phiên bản. [SAP Help — Business Partner Approach (Customer/Supplier Integration)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/25b46c8241fd4852bf7876d87bed8fd0.html).

Không nên diễn giải thành “customer và supplier không còn tồn tại về mặt dữ liệu”. SAP mô tả BP, customer và supplier là những bản ghi kỹ thuật riêng có quan hệ; số hiệu có thể cùng hoặc khác nhau theo thiết kế khoảng số và tích hợp. [SAP Learning — Maintaining Business Partner Master Data](https://learning.sap.com/courses/establishing-core-supply-chain-processes-in-sap-s-4hana-cloud-public-edition/maintaining-business-partner-master-data_c2bba12f-25e4-4ebb-8fc7-590eab92c621).

Hệ quả với functional:

- Phải biết mã nào là BP, mã nào là customer và mã nào là supplier.
- Phải xác nhận vai trò và dữ liệu tổ chức phục vụ nghiệp vụ.
- Phải kiểm tra quan hệ đồng bộ được hệ thống hỗ trợ.
- File nạp và giao diện phải dùng đúng loại khóa; không suy từ việc các mã giống nhau trong môi trường mẫu.

### 4.2. Phân biệt các khái niệm quanh BP

| Khái niệm | Trả lời câu hỏi | Không đồng nghĩa với |
|---|---|---|
| BP category | Thực thể là person, organization hay group theo mô hình BP? | Nhóm tài khoản hoặc quyền người dùng |
| BP grouping | Cách phân nhóm và gán số BP theo cấu hình | Vai trò mua/bán hoặc danh sách người được truy cập |
| BP role | Đối tác có dữ liệu phục vụ ngữ cảnh nghiệp vụ nào? | Người dùng được quyền làm chức năng nào |
| Customer/supplier account group | Phân loại và kiểm soát dữ liệu customer/supplier theo mô hình liên quan | Tự động cùng nghĩa với BP grouping |
| Partner function | Đối tác thực hiện trách nhiệm gì trên một giao dịch cụ thể? | Toàn bộ vai trò dữ liệu chủ BP |
| Business role/authorization của người dùng | Người đăng nhập được xem hoặc làm gì? | Vai trò customer/supplier của đối tác |

Nhầm BP role với quyền người dùng có thể làm sai hướng xử lý: cấp thêm quyền cho người nhập không tạo ra dữ liệu supplier/company code còn thiếu của đối tác.

### 4.3. Vai trò thường gặp phải được đọc cùng phạm vi

Các mã sau là vai trò chuẩn thường gặp trong mô hình S/4HANA; cần đối chiếu tên và khả năng của hệ thống đích:

| Vai trò minh họa | Nhóm dữ liệu phục vụ |
|---|---|
| General Business Partner, thường là 000000 | Dữ liệu chung của BP |
| FLVN00 — Supplier (Financial Accounting)/FI Vendor | Dữ liệu supplier phục vụ tài chính theo company code |
| FLVN01 — Supplier | Dữ liệu mua theo purchasing organization |
| FLCU00 — Customer (Financial Accounting)/FI Customer | Dữ liệu customer phục vụ tài chính theo company code |
| FLCU01 — Customer | Dữ liệu bán theo sales area |

Có nhãn role không tự chứng minh mọi cấp tổ chức trong role đã được duy trì. Cần mở và đối chiếu đúng company code, purchasing organization hoặc sales area.

Tài liệu SAP về tạo customer phân biệt vai trò tài chính và vai trò bán hàng với phần company code và sales area tương ứng. Đây là cách đọc dựa trên mục đích dữ liệu, thay vì chỉ đếm số role trên BP. [SAP Help — Customers: Creating a Customer Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/eda80453348d2851e10000000a44538d.html).

### 4.4. BP role khác partner function trên giao dịch

Một đối tác có thể là khách hàng, nhưng người đặt hàng, người nhận hàng, người nhận hóa đơn và người thanh toán trong một đơn bán có thể là các đối tác khác nhau.

Tương tự, trong mua hàng có thể có các trách nhiệm đối tác khác nhau theo mô hình. Đừng mặc định đối tác có supplier role thì mọi địa chỉ và trách nhiệm trên đơn đều phải trỏ cùng một đối tượng.

Partner function diễn tả vai trò cụ thể trong quy trình giao dịch. Cần kiểm tra đối tác được xác định trên chứng từ thực tế, không chỉ nhìn danh sách role trong dữ liệu chủ. [SAP Learning — Applying the Partner Function Concept](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/applying-the-partner-function-concept_aeb6130b-532f-422d-8202-e9a8c1fa9966).

## 5. Một thực thể vừa là khách hàng vừa là nhà cung cấp

### 5.1. Xác minh thực thể trước khi quyết định gom hoặc tách

Cùng tên gần giống không chứng minh hai bản ghi đại diện cùng một thực thể. Khác địa chỉ cũng không tự chứng minh phải có một BP mới. Cần xác minh định danh nghiệp vụ, tổ chức, quan hệ và mục đích giao dịch.

Những câu hỏi cần làm rõ:

- Các bản ghi có đại diện cùng tổ chức hoặc cá nhân theo quy tắc dữ liệu đã chốt không?
- Có chi nhánh, địa điểm nhận hoặc đơn vị có tư cách khác cần phân biệt không?
- Khác biệt là thuộc tính chung, phạm vi tổ chức hay trách nhiệm trên giao dịch?
- Có đối tượng đang mở và dữ liệu lịch sử cần giữ quan hệ không?
- Chính sách chống trùng và nguồn dữ liệu có thẩm quyền quy định thế nào?

Nếu đã xác nhận cùng một thực thể và mô hình cho phép, một BP có thể có các vai trò customer và supplier phù hợp. Nhưng không dùng điều này làm lệnh tự hợp nhất mọi mã cũ có tên giống nhau.

### 5.2. Quan hệ đối tác không tự thực hiện bù trừ công nợ

Một BP có cả customer và supplier không có nghĩa phải thu và phải trả tự triệt tiêu. Các khoản vẫn cần được quản lý trong company code, tài khoản và quy trình tương ứng. Nếu doanh nghiệp muốn bù trừ hoặc xử lý thanh toán đặc thù, đó là yêu cầu nghiệp vụ và cấu hình riêng phải được xác minh.

Không cộng số dư customer và supplier rồi tuyên bố nghĩa vụ ròng đã được thanh toán nếu chưa có cơ chế và bằng chứng xử lý phù hợp.

## 6. Xác định các đối tượng dữ liệu chủ khác trong phạm vi functional

### 6.1. Material/product master

Dữ liệu vật tư phục vụ nhiều chức năng: mua, tồn, định giá, bán, hoạch định và sản xuất. Cần xác định từng phần dữ liệu theo bộ phận và cấp tổ chức, không tạo một dòng “vật tư đã có” làm điều kiện chung cho mọi quy trình.

| Phần cần xác định | Ví dụ phạm vi hoặc mục đích |
|---|---|
| Dữ liệu chung | Mã, mô tả, đơn vị cơ sở và thuộc tính nền tảng |
| Mua/hoạch định/sản xuất | Plant và các cấp liên quan theo chức năng |
| Định giá | Mức định giá và dữ liệu kế toán theo cấu hình sản phẩm |
| Bán | Sales organization, distribution channel và dữ liệu plant khi áp dụng |
| Kho chi tiết | Mô hình dữ liệu của giải pháp kho đang dùng |

Các view khác nhau có yêu cầu cấp tổ chức khác nhau. SAP nêu cụ thể sự phụ thuộc giữa bộ phận dữ liệu vật tư với plant, sales organization, distribution channel và các cấp khác. Vì vậy, phần kế toán của vật tư không được mặc định luôn thuộc một cấp giống hệt trong mọi mô hình nguồn. [SAP Help — Interdependency of User Department and Organizational Levels](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f7fddfe4caca43dd967ac4c9ce6a70e4/b714c453f57eb44ce10000000a174cb4.html?version=2023.latest).

Có vật tư không đồng nghĩa có tồn; có tồn không đồng nghĩa lượng được phép sử dụng cho mọi mục đích. Tồn và khả năng đáp ứng cần kiểm tra theo giao dịch và loại tồn liên quan.

### 6.2. Tài khoản và cost element

Với tài khoản sổ cái, cần phân biệt dữ liệu ở chart of accounts với phần theo company code và những phần điều khiển liên quan.

Trong S/4HANA, cost element là một phần của mô hình tài khoản sổ cái, thay cho việc duy trì master cost element riêng như mô hình ERP trước đó. Loại tài khoản và cost element category cần phù hợp cách sử dụng. Không chuyển nguyên danh mục tạo cost element riêng của ECC thành yêu cầu tạo cùng đối tượng trong S/4HANA. [SAP Help — Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html).

Việc hợp nhất mô hình không xóa nhu cầu kiểm tra CO: tài khoản, đối tượng nhận chi phí và loại giao dịch vẫn phải đúng.

### 6.3. Đối tượng CO và dữ liệu sản xuất

Cost center, profit center, activity type và các đối tượng quản trị khác có phạm vi và hiệu lực riêng. Mã có tên đúng nhưng hết hiệu lực tại ngày giao dịch vẫn chưa sẵn sàng dùng.

Với sản xuất, xác định vật tư, BOM, routing hoặc dữ liệu công đoạn, work center/nguồn lực và phương án lựa chọn dữ liệu theo mô hình đích. Một dữ kiện “1 thành phẩm dùng 2 linh kiện” phải có đơn vị, hiệu lực và điều kiện sử dụng phù hợp, không chỉ là một tỷ lệ trong file.

### 6.4. Điều kiện và nguồn cung

Purchasing info record, hợp đồng hoặc dữ liệu xác định nguồn cung cần được nhận diện theo nhà cung cấp, vật tư/nhóm, tổ chức mua và plant khi áp dụng. Đây là những đối tượng liên quan, không phải các thuộc tính có thể gộp tùy ý vào BP.

Tương tự, điều kiện bán và các dữ liệu thương mại có quy tắc tổ chức, hiệu lực và xác định riêng. Một giá trong file cũ chưa đủ để kết luận nó phải được nạp vào trường “giá” của vật tư.

## 7. Lập danh mục đối tượng theo quy trình

Có thể dùng một ma trận đầu vào như sau:

| Quy trình | Đối tượng dữ liệu chủ chính cần nhận diện | Phạm vi cần làm rõ |
|---|---|---|
| Mua tồn kho | Supplier/vendor hoặc BP, vật tư, tài khoản, điều kiện và nguồn cung cần thiết | Tổ chức mua, company code, plant, định giá |
| Mua tiêu dùng | Đối tác, dữ liệu hàng/dịch vụ, tài khoản, cost center/order hoặc đối tượng nhận | Tổ chức mua, company code, controlling area, hiệu lực |
| Bán tồn kho | Customer hoặc BP, vật tư, điều kiện bán, dữ liệu kế toán liên quan | Sales area, company code, plant giao, trách nhiệm đối tác |
| Sản xuất | Vật tư, BOM, công đoạn, nguồn lực, dữ liệu chi phí và phương án sản xuất | Plant, hiệu lực, đơn vị, đối tượng CO |
| Logistics kho | Vật tư và dữ liệu của giải pháp kho, đối tác liên quan nếu có | Plant/kho, warehouse number, vị trí và tích hợp theo mô hình |
| Tài chính/CO | Tài khoản, đối tác, cost/profit center, đối tượng và cấu trúc quản trị liên quan | Chart, company code, controlling area, kỳ và tiền tệ |

Ma trận phải được tinh chỉnh theo loại nghiệp vụ. Không đòi mọi quy trình đều có mọi đối tượng trong bảng; cũng không bỏ một đối tượng bắt buộc chỉ vì nó thuộc nhóm chức năng khác.

## 8. Khóa định danh, khoảng số và ánh xạ nguồn–đích

### 8.1. Luôn ghi loại mã và hệ thống

Một mã `100001` không đủ để biết đó là BP, supplier, customer hay vật tư. Cần giữ loại đối tượng và hệ thống nguồn/đích.

| Hệ thống | Loại đối tượng | Mã | Quan hệ |
|---|---|---|---|
| ERP đích | BP | BP1001 | Thực thể đối tác theo định nghĩa đã xác nhận |
| ERP đích | Supplier | SUP2001 | Supplier được liên kết với BP1001 |
| ERP đích | Customer | CUS3001 | Customer được liên kết với BP1001 |
| Nguồn cũ | Vendor | V090 | Ánh xạ tới SUP2001 theo quyết định dữ liệu |
| Nguồn cũ | Customer | C450 | Ánh xạ tới CUS3001 theo quyết định dữ liệu |

Các mã giả lập cố ý khác nhau để nhấn mạnh rằng một thực thể có thể có nhiều định danh theo loại đối tượng. Trong hệ thống thực tế, khoảng số có thể được thiết kế để một số mã giống nhau, nhưng phải có bằng chứng cấu hình và quan hệ tương ứng.

### 8.2. Những điều không được suy từ tên hoặc số

- Hai tên giống nhau chưa chắc cùng thực thể.
- Một supplier và một customer cùng số chưa chắc đã liên kết đúng.
- Một BP có dữ liệu chung chưa chắc đã có supplier/customer tương ứng.
- Một loại vai trò xuất hiện chưa chắc mọi company code hoặc sales area đã có dữ liệu.
- Một mã trong nguồn không chắc được giữ nguyên ở đích.
- Một mã có thể cần company code, controlling area hoặc ngữ cảnh khác để nhận diện đúng phần dữ liệu.

Khóa và quy tắc ánh xạ phải được kiểm tra trên giao diện nạp hoặc tích hợp cụ thể. Không tự bỏ số 0 đầu hoặc chuyển mọi mã thành số khi xử lý file nếu hệ thống sử dụng mã ký tự có quy tắc định dạng riêng.

### 8.3. Chống trùng và đối tượng đã tồn tại

Trước khi tạo, tìm theo mã, tên và các dấu hiệu định danh phù hợp chính sách dữ liệu. Nếu thấy ứng viên, kiểm tra cùng thực thể, phạm vi và trạng thái.

Việc cần làm có thể là:

| Tình trạng | Hành động cần đánh giá |
|---|---|
| Chưa có thực thể tương ứng | Tạo mới theo quy tắc được hỗ trợ |
| Có BP nhưng thiếu vai trò | Bổ sung vai trò và dữ liệu cần thiết nếu đúng mô hình |
| Có role nhưng thiếu cấp tổ chức | Mở rộng dữ liệu cho company code/tổ chức mua/sales area liên quan |
| Có dữ liệu nhưng sai thuộc tính | Cập nhật có kiểm soát và đánh giá tác động |
| Có bản ghi trùng hoặc quan hệ sai | Phân tích và xử lý theo quy trình dữ liệu; không tự xóa/gộp tùy ý |
| Có mã nhưng bị chặn hoặc hết hiệu lực | Xác minh lý do và người có thẩm quyền xử lý |

## 9. Ví dụ: một đối tác tham gia cả mua và bán

### 9.1. Dữ kiện học tập

Hệ thống đích là S/4HANA sử dụng BP làm đối tượng dẫn đầu cho customer/supplier. Đơn vị kế toán VN01 dùng tổ chức mua P100 và sales area S100/10/00. Plant HN01 dùng trong các giao dịch của ca.

Doanh nghiệp đã xác minh “Cơ khí An Phát” trong hai danh mục cũ là cùng một thực thể theo quy tắc dữ liệu đã chốt. Phương án được chọn là một BP với dữ liệu supplier và customer liên quan:

- BP: **BP1001**.
- Supplier: **SUP2001**.
- Customer: **CUS3001**.
- Vendor nguồn V090 ánh xạ tới SUP2001; customer nguồn C450 ánh xạ tới CUS3001.

Tại đầu ca, BP1001 có dữ liệu chung và supplier mua hàng cho P100. Chưa có dữ liệu supplier kế toán tại VN01; chưa có customer phục vụ bán và kế toán trong phạm vi ca. Các mã nêu trên là phương án ánh xạ học tập, không phải kết quả tự động mà mọi hệ thống phải cấp ra.

### 9.2. Xác định phần thiếu

| Nhu cầu | Phần phải kiểm tra/bổ sung theo mô hình |
|---|---|
| Đặt mua với P100 | Dữ liệu supplier cho tổ chức mua P100, partner function và điều kiện cần thiết |
| Ghi nhận hóa đơn mua ở VN01 | Supplier financial role và dữ liệu company code VN01, liên kết tới đúng supplier |
| Tạo đơn bán trong S100/10/00 | Customer role và dữ liệu sales area, xác định các trách nhiệm đối tác phù hợp |
| Chuyển hóa đơn bán sang phải thu VN01 | Customer financial role và dữ liệu VN01 của đối tác chịu khoản phải thu |
| Giao diện từ nguồn cũ | Ánh xạ V090/C450 tới đúng loại mã, không dùng BP1001 thay cho mọi trường |

Không tạo thêm “BP cho kế toán” hoặc “BP cho bán hàng” chỉ vì phần hiện tại thiếu. Trước hết kiểm tra đúng thực thể và khả năng mở rộng đối tượng hiện có theo thiết kế.

### 9.3. Vật tư cũng phải được nhận diện theo phạm vi

Vật tư R phục vụ mua tồn kho tại HN01 cần dữ liệu chung, mua và định giá cần thiết. Thành phẩm F phục vụ bán tồn kho cần dữ liệu bán trong phạm vi liên quan, dữ liệu plant giao và định giá; nếu tự sản xuất thì còn cần dữ liệu sản xuất theo mô hình.

Tên R hoặc F trong một file không chứng minh các view tương ứng đã có. Cần ghi đúng mã, đơn vị cơ sở, quy cách và những cấp tổ chức liên quan.

### 9.4. Kiểm chứng bằng hai ca độc lập

**Ca mua:** mua và nhận đủ 10 cái R × 100.000 VND/cái, rồi ghi đủ hóa đơn. Không có thuế, phụ phí, tỷ giá, chênh lệch, trả hàng hoặc đảo; chưa thanh toán. Kết quả cần đối chiếu gồm tăng 10 R trị giá 1.000.000 VND, nhận hàng và hóa đơn tham chiếu đúng, phải trả 1.000.000 VND vào SUP2001 tại VN01.

**Ca bán độc lập:** có sẵn 5 cái F được chuẩn bị riêng làm điều kiện đầu vào; bán và xuất 5 cái với giá 300.000 VND/cái, lập hóa đơn đủ, chưa thu tiền. Không có thuế, chiết khấu hoặc chênh lệch khác. Kết quả phải thu là 1.500.000 VND vào CUS3001 tại VN01, với dữ liệu sales area và trách nhiệm đối tác đúng. Giá vốn không được yêu cầu tính trong ca này vì đề chưa cung cấp giá trị định giá F; nếu cần nghiệm thu giá vốn thì phải bổ sung dữ kiện và tiêu chí trước khi chạy.

Hai ca phục vụ kiểm chứng hai cách sử dụng cùng thực thể, không phải một chuỗi chuyển R thành F và không được cộng dồn lượng của hai vật tư.

Sau ca, phải trả 1.000.000 và phải thu 1.500.000 vẫn là những khoản riêng theo dữ kiện. Không kết luận đã thanh toán ròng 500.000 chỉ vì cùng BP1001; chưa có nghiệp vụ thanh toán hoặc bù trừ nào trong ca.

## 10. Kiểm tra mô hình trước khi tạo hoặc nạp dữ liệu

### Bước 1 — Chốt danh tính nền tảng

Lưu sản phẩm, release, edition và hệ thống xử lý từng phần quy trình. Với chuyển đổi, giữ cả mô hình nguồn lẫn mô hình đích.

### Bước 2 — Vẽ quan hệ đối tượng

Với đối tác, chỉ rõ BP/customer/supplier, role và cấp tổ chức. Với vật tư, chỉ rõ phần chung, các view và cấp cần dùng. Với tài chính/CO, chỉ rõ tài khoản và đối tượng quản trị theo mô hình đích.

Không cần đi sâu mọi bảng kỹ thuật, nhưng sơ đồ phải đủ để biết dữ liệu nào phụ thuộc dữ liệu nào.

### Bước 3 — Tìm và đánh giá dữ liệu đang có

Phân loại thành dùng lại, mở rộng vai trò, mở rộng tổ chức, cập nhật thuộc tính, tạo mới hoặc cần làm rõ. Ghi bằng chứng cho các trường hợp có khả năng trùng.

### Bước 4 — Chốt khóa và quy tắc nạp/tích hợp

Xác định số do hệ thống cấp hay do nguồn cung cấp, quan hệ grouping/account group khi cần và ánh xạ mã. Đối chiếu công cụ nạp với release đích; tên trường giống nhau không đủ bảo đảm cùng ngữ nghĩa.

### Bước 5 — Phân trách nhiệm dữ liệu

Chủ dữ liệu xác nhận danh tính và ngữ nghĩa; các nhóm mua/bán/tài chính/sản xuất xác nhận phần thuộc chức năng; nhóm kỹ thuật xác nhận giao diện và quan hệ tích hợp; người kiểm thử xác nhận tiêu chí có thể thực hiện.

Nếu có MDG hoặc hệ thống quản trị tập trung, phải xác định điểm tạo và phê duyệt theo mô hình đó. Không tự duy trì trực tiếp ERP để vượt qua quy trình dữ liệu đã được doanh nghiệp chọn.

### Bước 6 — Nạp thử và đọc lại

Sau khi tạo hoặc nạp trên môi trường được giao, đọc lại đúng đối tượng, role và từng cấp tổ chức. Kiểm tra thông báo lỗi, quan hệ customer/supplier với BP và trạng thái sử dụng.

Thông báo lưu BP thành công chưa chứng minh mọi bản ghi liên quan đã sẵn sàng. Nếu có lỗi hoặc trạng thái đồng bộ chưa hoàn tất, phải ghi rõ và xử lý trước khi đánh dấu dữ liệu đạt cho bước phụ thuộc.

### Bước 7 — Chạy giao dịch và đối chiếu kết quả

Chạy các bước đại diện phù hợp phạm vi: mua, nhận, hóa đơn; bán, giao, hóa đơn; xuất dùng, sản xuất và ghi nhận hoạt động. Đối chiếu mã, tổ chức, lượng, đơn vị, giá trị, đối tác công nợ và đối tượng chi phí.

Dữ liệu chủ đạt về cấu trúc là điều kiện cần. Khả năng hoàn thành quy trình với đầu ra đúng mới chứng minh mức sẵn sàng nghiệp vụ của tập dữ liệu đã thử.

## 11. Những lỗi nhận diện thường gặp

| Hiện tượng | Nguyên nhân cần xem xét | Hướng xác minh |
|---|---|---|
| BP tìm thấy nhưng không tạo được đơn mua | Thiếu supplier hoặc dữ liệu mua đúng tổ chức; trạng thái hoặc điều kiện khác | Kiểm tra role, phần tổ chức và thông báo cụ thể |
| Tạo đơn mua được nhưng hóa đơn không đi đúng kế toán | Thiếu hoặc sai dữ liệu company code, đối tác hoặc tài khoản | Theo từ đơn tới hóa đơn và dòng phải trả |
| Supplier và BP cùng tên nhưng giao diện gắn sai | Nhầm loại mã hoặc ánh xạ | Đọc khóa nguồn–đích và quan hệ được hệ thống xác nhận |
| Customer có sales area nhưng thiếu điều kiện phải thu | Chưa có dữ liệu FI cho đối tác chịu công nợ | Kiểm tra vai trò, company code và partner function trên chứng từ |
| Vật tư tồn tại nhưng không dùng tại plant | Thiếu view/phạm vi hoặc trạng thái không phù hợp | Đọc dữ liệu ở đúng plant và chức năng |
| File nạp S/4HANA đòi tạo cost element riêng theo quy trình ECC | Sao chép mô hình nguồn mà chưa đánh giá thay đổi | Xác nhận mô hình tài khoản và cost element category đích |
| Đổi dữ liệu chủ nhưng chứng từ cũ vẫn giữ giá trị trước | Dữ liệu đã sao chép hoặc xác định ở bước trước | Kiểm tra quy tắc cập nhật cho chứng từ mới/đang mở/đã ghi |
| Hai hệ thống hiển thị khác thuộc tính | Khác nguồn có thẩm quyền, phạm vi hoặc trạng thái phân phối | Đối chiếu hệ thống, thời điểm, phạm vi và log liên quan |

Không sửa dữ liệu trực tiếp ở nhiều hệ thống chỉ để màn hình giống nhau khi chưa biết đâu là nguồn có thẩm quyền. Thao tác đó có thể bị đồng bộ ghi đè và làm mất dấu nguyên nhân.

## 12. Mẫu hồ sơ đối tượng dữ liệu chủ

```text
Mục đích nghiệp vụ và bước sử dụng:
Hệ thống nguồn/đích, sản phẩm, release, edition:
Đối tượng dẫn đầu và các đối tượng liên quan:
Loại mã, định danh nguồn và định danh đích:
Vai trò và cấp tổ chức cần có:
Dữ liệu đã tồn tại và bằng chứng tìm kiếm:
Hành động: dùng lại / mở rộng / cập nhật / tạo mới / làm rõ:
Nguồn có thẩm quyền và người chịu trách nhiệm:
Cấu hình, dữ liệu và quan hệ phụ thuộc:
Công cụ nạp hoặc tích hợp được hỗ trợ:
Kiểm tra đọc lại và trạng thái đồng bộ:
Kịch bản nghiệp vụ, kết quả mong đợi và bằng chứng:
Vấn đề còn mở, giới hạn và ngày xác nhận:
```

Hồ sơ giúp người nhận biết “đã có dữ liệu” nghĩa là có đối tượng nào, ở đâu và cho bước nào. Nó cũng làm rõ phạm vi chưa được chứng minh thay vì để một trạng thái hoàn tất chung che những phần còn thiếu.

## 13. Bài tập tự đối chiếu

### Đề bài

Bạn nhận bốn yêu cầu độc lập:

1. Trong ECC, một vendor đã có dữ liệu chung và mua ở P100 nhưng chưa có dữ liệu company code VN01. Kế toán đề nghị tạo vendor mới để ghi hóa đơn.
2. Trong S/4HANA, một BP có dữ liệu chung và customer FI ở VN01. Kinh doanh muốn dùng cho sales area S100/10/00 nhưng chưa có dữ liệu bán.
3. Giao diện yêu cầu supplier number, còn file chỉ có BP number. Nhóm dự án cho rằng hai số luôn giống vì dữ liệu mẫu trước đây như vậy.
4. Một vật tư có dữ liệu chung và mua ở HN01; người dùng muốn sản xuất ở DN01 và bán ở một sales area mới.

Hãy xác định hành động cần đánh giá trước khi tạo mới hoặc nạp. Nêu vì sao thông báo “lưu thành công” chưa đủ nghiệm thu dữ liệu.

### Tự đối chiếu

**Trường hợp 1:** Xác minh cùng thực thể và vendor hiện có, rồi đánh giá mở rộng dữ liệu company code VN01 theo mô hình được dùng. Tạo vendor mới chỉ vì thiếu dữ liệu FI có thể làm trùng đối tác và phân tán công nợ.

**Trường hợp 2:** Đánh giá bổ sung customer role/phần dữ liệu bán cần thiết trên BP/customer liên quan và mở đúng sales area. Không tạo thêm BP chỉ vì người dùng chưa thấy phần bán. Kiểm tra cả các partner function và dữ liệu FI của đối tác chịu công nợ trong quy trình.

**Trường hợp 3:** Cần quan hệ hoặc ánh xạ BP–supplier đã được xác nhận cùng quy tắc khoảng số. Dữ liệu mẫu có cùng số không phải bằng chứng cho toàn bộ tập dữ liệu. Giao diện phải nhận đúng loại định danh.

**Trường hợp 4:** Kiểm tra mở rộng vật tư tới DN01, dữ liệu hoạch định/sản xuất, định giá và các đối tượng sản xuất cần thiết, cùng dữ liệu bán trong phạm vi mới. Một mã tồn tại không tự có mọi view, plant và sales area.

“Lưu thành công” chỉ xác nhận một thao tác theo phạm vi của công cụ tại thời điểm đó. Cần đọc lại đối tượng và các phần tổ chức, xác nhận quan hệ/tích hợp, rồi chạy giao dịch đại diện để chứng minh dữ liệu dẫn tới đúng chứng từ, lượng, giá trị, công nợ và chi phí.

Xác định dữ liệu chủ theo đúng phiên bản và mô hình đối tác giúp nhóm functional chọn đúng đối tượng để dùng lại, mở rộng hoặc tạo mới. Chất lượng phải được kiểm tra ở cả danh tính đối tượng, phạm vi tổ chức và kết quả nghiệp vụ, để các phân hệ cùng làm việc trên dữ liệu nhất quán.