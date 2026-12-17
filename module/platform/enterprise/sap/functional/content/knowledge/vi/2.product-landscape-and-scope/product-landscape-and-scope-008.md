# Thiết lập từ điển thuật ngữ để thống nhất tên nghiệp vụ và đối tượng SAP

## Mục tiêu học tập

Trong một cuộc họp SAP, từ “đơn hàng” có thể chỉ đơn mua của bộ phận mua sắm, đơn bán của kinh doanh hoặc lệnh sản xuất của nhà máy. “Đã xuất kho” có thể là đã lấy hàng khỏi ô kệ, đã bàn giao cho vận tải hoặc đã ghi nhận goods issue trên hệ thống. Nếu những người tham gia dùng cùng từ nhưng hiểu khác đối tượng hoặc trạng thái, yêu cầu, cấu hình và kiểm thử có thể đi sai hướng ngay từ đầu.

Từ điển thuật ngữ giúp nhóm SAP Functional thống nhất khái niệm nghiệp vụ và cách ánh xạ sang SAP trong phạm vi cụ thể. Nó phải hỗ trợ trao đổi giữa tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời giúp đối chiếu dữ liệu chủ, chứng từ, trạng thái và bút toán một cách nhất quán.

Sau bài học, bạn có thể:

- Phân biệt từ điển nghiệp vụ với danh sách dịch từ, danh mục mã và từ điển kỹ thuật.
- Thiết kế một mục thuật ngữ có định nghĩa, phạm vi, quan hệ, ví dụ và người chịu trách nhiệm.
- Xử lý trường hợp nhiều tên cùng chỉ một khái niệm hoặc một tên đang chỉ nhiều khái niệm.
- Dùng thuật ngữ đã thống nhất trong quy trình, yêu cầu, cấu hình, dữ liệu và nghiệm thu.
- Quản lý cập nhật để tránh tài liệu và người dùng quay lại cách hiểu khác nhau.

Các định nghĩa minh họa cần được đối chiếu với sản phẩm, phiên bản, edition và mô hình tổ chức SAP thực tế. Từ điển của dự án không được dùng để đổi nghĩa chuẩn của đối tượng SAP chỉ vì doanh nghiệp quen một tên gọi khác.

## 1. Từ điển thuật ngữ giải quyết vấn đề gì?

### 1.1. Chuẩn hóa nghĩa trước khi chuẩn hóa chữ

Một bảng “nhập kho = goods receipt, xuất kho = goods issue” mới là bản dịch sơ bộ. Nó chưa xác định nhập từ mua hàng hay sản xuất, đã xử lý vật lý hay đã ghi sổ, có định giá hay không, và chứng từ nào chứng minh sự kiện.

Từ điển cần làm rõ **khái niệm** và **ngữ cảnh sử dụng**. Tên gọi được chuẩn hóa sau khi những điểm này đã được thống nhất.

Ví dụ, nếu kinh doanh gọi đơn bán là “PO khách hàng”, từ điển nên ghi đó là cách gọi nội bộ liên quan đơn đặt hàng của khách, đồng thời phân biệt:

- Đơn đặt hàng do khách hàng phát hành bên ngoài.
- Thông tin số đơn đặt hàng của khách được lưu làm tham chiếu.
- Sales order mà doanh nghiệp tạo trong SAP.
- Purchase order mà doanh nghiệp tạo để mua từ nhà cung cấp.

Bốn đối tượng trên có thể liên quan trong một quy trình, nhưng không phải cùng một chứng từ và không nhất thiết có cùng số hiệu.

### 1.2. Một nguồn định nghĩa được tái sử dụng

Nếu cùng thuật ngữ xuất hiện trong sơ đồ, yêu cầu, dữ liệu chuyển đổi và test case, nên liên kết về cùng một mục thay vì chép định nghĩa rồi sửa riêng từng nơi.

SAP Signavio Process Manager có Dictionary làm kho đối tượng trung tâm để tái sử dụng và quản lý nội dung liên kết trong các mô hình. Một dự án có thể dùng công cụ khác, nhưng vẫn cần nguyên tắc có nguồn định nghĩa chung và theo dõi nơi sử dụng. [SAP Learning — Using the Dictionary](https://learning.sap.com/courses/managing-business-processes-with-sap-signavio-solutions/the-dictionary-central-object-repository_da036bdc-3fea-48dd-a989-60ae8cc23950).

## 2. Phân biệt các loại từ điển và danh mục

| Loại hồ sơ | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Từ điển thuật ngữ nghiệp vụ | Khái niệm này nghĩa là gì trong phạm vi đang xét? | “Khoản phải trả” khác “hóa đơn mua” như thế nào |
| Danh mục mã | Những giá trị định danh nào đang tồn tại hoặc được phép dùng? | Danh sách company code, plant, kho hoặc phương thức thanh toán |
| Từ điển dữ liệu | Trường dữ liệu nghĩa gì, kiểu gì, đơn vị gì và lấy từ đâu? | Trường số lượng nhận, đơn vị cơ sở, nguồn và quy tắc quy đổi |
| Ánh xạ dữ liệu | Giá trị hoặc trường ở nguồn tương ứng gì ở đích? | Mã nhà cung cấp cũ liên hệ với BP/supplier đích ra sao |
| Từ điển kỹ thuật | Đối tượng, kiểu và cấu trúc dữ liệu được mô tả về mặt kỹ thuật thế nào? | Data element, structure hoặc table type trong môi trường ABAP |
| Danh mục ứng dụng/giao dịch | Người dùng thực hiện chức năng bằng công cụ nào? | Ứng dụng hoặc giao dịch dùng để xem chứng từ theo release |

ABAP Dictionary là công cụ quản lý định nghĩa dữ liệu kỹ thuật như kiểu, cấu trúc và đối tượng liên quan phát triển. Nó không tự thay thế sự thống nhất nghĩa nghiệp vụ giữa các phòng ban. [SAP Help — ABAP Dictionary](https://help.sap.com/docs/SAP_NETWEAVER_AS_ABAP_752/ec1c9c8191b74de98feb94001a95dd76/cf21ea0b446011d189700000e8322d00.html).

Các hồ sơ có thể liên kết, nhưng không nên gộp thành một bảng khổng lồ thiếu phân loại. Một thuật ngữ “storage location” có thể dẫn tới định nghĩa tổ chức, danh mục mã đang dùng, trường dữ liệu tương ứng và ứng dụng tra cứu; từng phần trả lời một câu hỏi khác nhau.

## 3. Lấy khái niệm làm trung tâm

### 3.1. Phân loại trước khi viết định nghĩa

Một danh mục hữu ích thường có các nhóm sau:

- **Khái niệm nghiệp vụ:** phải thu, phải trả, chi phí, giá vốn, thanh toán.
- **Đơn vị tổ chức:** company code, plant, storage location, purchasing organization.
- **Dữ liệu chủ:** vật tư, đối tác, tài khoản, cost center, BOM.
- **Chứng từ hoặc đối tượng giao dịch:** đơn mua, đơn bán, delivery, production order, journal entry.
- **Sự kiện hoặc hoạt động:** nhận hàng, xuất dùng, xác nhận, lập hóa đơn, bù trừ.
- **Trạng thái:** đã phát hành, đã ghi sổ, bị chặn, đã hoàn tất theo đúng đối tượng.
- **Chỉ tiêu và đại lượng:** lượng tồn, giá trị tồn, doanh thu, giá vốn, thời gian xử lý.

Dữ liệu chủ, dữ liệu giao dịch và đơn vị tổ chức có quan hệ nhưng không đồng nhất. Chứng từ nghiệp vụ sử dụng dữ liệu chủ trong phạm vi tổ chức phù hợp; cùng một vật tư có thể cần dữ liệu khác nhau theo plant hoặc phạm vi bán. [SAP Learning — Relating Enterprise Structures, Master Data, Transaction Data, and Documents](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/explaining-the-impact-of-enterprise-structures-to-master-data-and-documents_a541b8fe-074d-4379-b54b-d7d6c803716b).

### 3.2. Một tên có thể có nhiều nghĩa

Không nên ép mọi cách dùng của từ “đơn” vào một định nghĩa. Hãy tạo các mục riêng cho purchase order, sales order và production order, rồi ghi “đơn” là từ mơ hồ cần bổ sung ngữ cảnh.

Tương tự, “lệnh” có thể là lệnh sản xuất, lệnh nội bộ, lệnh bảo trì hoặc đơn vận tải. Tên chuẩn nên đủ cụ thể trong câu đang sử dụng. Chỉ dùng dạng rút gọn khi phạm vi đã rõ và không gây nhầm.

### 3.3. Nhiều tên có thể cùng chỉ một khái niệm

Một doanh nghiệp có thể dùng “nhà cung cấp”, “NCC” và “vendor” cho cùng khái niệm trong một ngữ cảnh. Chọn một tên ưu tiên, lưu các tên còn lại là bí danh để người dùng vẫn tìm được.

Không xóa ngay từ quen thuộc khỏi mọi tài liệu mà không có liên kết thay thế. Mục tiêu là giúp người dùng tra được nghĩa chuẩn và chuyển dần cách gọi, không làm họ mất khả năng tìm kiếm.

### 3.4. Quan hệ giữa hai mục không phải lúc nào cũng là đồng nghĩa

Nên phân biệt:

| Quan hệ | Ví dụ |
|---|---|
| Đồng nghĩa trong ngữ cảnh đã chốt | “Đơn mua” và “purchase order” trong phạm vi mua sắm của dự án |
| Rộng hơn/hẹp hơn | Billing document là một nhóm rộng hơn một loại hóa đơn bán cụ thể |
| Thành phần của | Dòng hàng là thành phần của một chứng từ |
| Tham chiếu tới | Chứng từ nhận hàng tham chiếu dòng đơn mua theo tình huống |
| Tạo tác động liên quan | Hóa đơn nghiệp vụ được chuyển kế toán tạo ghi nhận tài chính tương ứng |
| Khác nhau cần phân biệt | Picking và ghi nhận goods issue |
| Tương ứng theo ánh xạ | Mã đối tác hệ thống ngoài với mã BP/supplier trong SAP |

Gọi hai đối tượng “liên quan” là chưa đủ để khẳng định chúng cùng số, cùng trạng thái hoặc có quan hệ một-một. Một đơn mua có thể có nhiều lần nhận và nhiều hóa đơn.

## 4. Cấu trúc một mục thuật ngữ

| Trường | Nội dung nên ghi |
|---|---|
| Mã thuật ngữ | Định danh ổn định để liên kết, không phụ thuộc tên đang hiển thị |
| Tên tiếng Việt ưu tiên | Cách gọi dùng trong tài liệu dự án |
| Tên SAP/tiếng Anh | Tên đối tượng hoặc khái niệm tương ứng khi đã xác minh |
| Bí danh và viết tắt | Những cách gọi người dùng thường tìm |
| Nhóm | Tổ chức, dữ liệu chủ, chứng từ, sự kiện, trạng thái hoặc chỉ tiêu |
| Định nghĩa | Ý nghĩa nghiệp vụ, đặc tính phân biệt và điều kiện áp dụng |
| Phạm vi | Sản phẩm, phiên bản khi cần, quy trình và tổ chức liên quan |
| Không đồng nghĩa với | Những mục dễ nhầm nhưng có nghĩa khác |
| Quan hệ | Đối tượng trước/sau, thành phần, tham chiếu hoặc tác động |
| Định danh đối tượng | Ngữ cảnh cần có để truy đúng bản ghi, không chỉ tên trường số chứng từ |
| Ví dụ và phản ví dụ | Một trường hợp đúng nghĩa và một trường hợp cần phân biệt |
| Người phụ trách và nguồn | Ai chịu trách nhiệm nghĩa nghiệp vụ; tài liệu hoặc bằng chứng nào hỗ trợ |
| Trạng thái và phiên bản | Nháp, đã thống nhất hoặc ngừng dùng theo quy tắc quản lý của dự án |
| Nơi sử dụng | Quy trình, yêu cầu, dữ liệu và test case liên quan |

Không phải mục nào cũng cần điền dài như nhau. Tuy vậy, các từ dễ gây sai lượng, tiền hoặc đối tượng cần đủ phạm vi và phản ví dụ. Định nghĩa không nên vòng tròn như “đơn mua là chứng từ mua hàng dùng cho việc mua hàng” mà thiếu điểm phân biệt.

## 5. Những nhóm thuật ngữ cần thống nhất sớm

### 5.1. “Hóa đơn” có thể chỉ nhiều lớp đối tượng

| Tên ưu tiên đề xuất | Ý nghĩa cần làm rõ | Không nên mặc định |
|---|---|---|
| Hóa đơn nhà cung cấp bên ngoài | Chứng từ nhà cung cấp phát hành mà doanh nghiệp nhận | Tự có cùng số với chứng từ ghi trong SAP |
| Chứng từ hóa đơn mua | Đối tượng ghi nhận hoặc kiểm tra hóa đơn mua theo quy trình SAP đang dùng | Đồng nhất với đơn mua hoặc chứng từ nhận hàng |
| Billing document | Đối tượng lập hóa đơn/phát sinh chứng từ billing trong phạm vi SAP liên quan | Mọi billing document đều là cùng một loại hóa đơn và đều có tác động kế toán giống nhau |
| Chứng từ kế toán/journal entry liên quan | Ghi nhận tài chính của sự kiện theo hệ thống | Luôn có số giống hóa đơn nghiệp vụ hoặc biểu diễn hoàn toàn giống nó |
| Hóa đơn điện tử hoặc chứng từ thuế | Đầu ra và định danh phục vụ nghiệp vụ pháp lý đã được xác nhận | Tự đồng nhất với billing document, số journal entry hoặc tệp in |

Mục cuối chỉ nhắc nhu cầu phân biệt đối tượng. Định nghĩa và quy tắc sử dụng trong dự án phải được xác nhận theo yêu cầu địa phương và giải pháp cụ thể; không tự suy ra tính hợp lệ từ việc một chứng từ SAP đã được lưu.

Đối với mỗi loại số, từ điển nên ghi đó là số nội bộ, số tham chiếu bên ngoài hay định danh của hệ thống khác. Trong phiếu lỗi, câu “sai hóa đơn 12345” phải được bổ sung loại đối tượng, hệ thống và ngữ cảnh để người nhận tìm đúng.

### 5.2. “Kho” cần tách đơn vị tổ chức và vị trí

| Thuật ngữ | Cách hiểu ở mức khái niệm | Điểm phân biệt |
|---|---|---|
| Plant | Đơn vị tổ chức được dùng trong các quy trình tồn, mua, sản xuất hoặc giao hàng theo thiết kế | Không luôn đồng nghĩa một nhà máy vật lý |
| Storage location | Phân chia tồn kho trong plant | Không phải một ô kệ |
| Warehouse number | Định danh phạm vi kho trong giải pháp quản lý kho liên quan | Không mặc định tương ứng một-một với mọi storage location |
| Storage type | Khu vực theo cấu trúc giải pháp kho | Không thay cho plant hoặc storage location |
| Storage bin | Vị trí lưu trữ chi tiết theo mô hình quản lý kho | Không dùng làm tên thay thế chung cho mọi loại “kho” |

SAP định nghĩa storage location là đơn vị phân biệt tồn vật tư trong một plant, còn cấu trúc quản lý kho có các cấp như warehouse number, storage type và storage bin. Từ điển cần ghi theo đúng giải pháp kho đang dùng, không lấy mô hình của một sản phẩm áp cho sản phẩm khác. [SAP Help — Storage Location, Warehouse Number, and Storage Type](https://help.sap.com/docs/SAP_ERP_SPV/cb7b96d71e9c486e897c8fb57d5669a8/a914c453f57eb44ce10000000a174cb4.html?version=6.06.33).

### 5.3. Hoạt động vật lý khác sự kiện ghi nhận hệ thống

| Cách nói thường gặp | Cần chốt nghĩa |
|---|---|
| Đã nhận hàng | Đã nhận vật lý, đã xác nhận kho hay đã ghi nhận goods receipt? |
| Đã nhập kho | Hàng đến khu nhận, đã cất vào vị trí hay đã cập nhật tồn ERP? |
| Đã xuất kho | Đã lấy hàng, đã rời cổng hay đã ghi nhận goods issue? |
| Đã giao | Đã bàn giao vận tải, tới địa điểm khách hay khách xác nhận nhận? |
| Đã hoàn thành sản xuất | Đã xác nhận lượng, đã nhận thành phẩm, đã hoàn tất kỹ thuật hay đã xử lý chi phí? |

Các thời điểm có thể khác nhau. Từ điển phải đặt tên trạng thái theo sự kiện quan sát được và đối tượng chịu trạng thái, không dùng “xong” làm trạng thái chung cho cả chuỗi.

### 5.4. Đối tác, vai trò dữ liệu chủ và vai trò giao dịch

Trong S/4HANA, BP quản lý dữ liệu đối tác với các vai trò phù hợp cho customer hoặc supplier. Một BP có thể liên quan nhiều ngữ cảnh nghiệp vụ; số BP, customer và supplier không được mặc định luôn giống nhau. [SAP Learning — Maintaining Business Partner Master Data](https://learning.sap.com/courses/establishing-core-supply-chain-processes-in-sap-s-4hana-cloud-public-edition/maintaining-business-partner-master-data_c2bba12f-25e4-4ebb-8fc7-590eab92c621).

Trong từ điển cần tách:

- **Đối tác:** thực thể có quan hệ kinh doanh.
- **BP role:** ngữ cảnh dữ liệu chủ để đối tác được sử dụng theo chức năng.
- **Partner function trên giao dịch:** trách nhiệm như bên mua, bên nhận hàng, bên nhận hóa đơn hoặc bên thanh toán theo quy trình.
- **Business role của người dùng:** tập trách nhiệm và quyền sử dụng hệ thống, không phải vai trò customer/supplier của BP.

Nếu dùng chung từ “role”, phải thêm loại. Câu “thiếu role nhà cung cấp” không đồng nghĩa người dùng cần được cấp thêm quyền.

### 5.5. Tài chính và quản trị: tên giống nhau chưa chắc cùng nghĩa

| Thuật ngữ | Điều nên ghi trong định nghĩa |
|---|---|
| Tài khoản sổ cái | Đối tượng phân loại ghi nhận tài chính trong phạm vi kế toán thích hợp |
| Cost center | Đối tượng hoặc đơn vị trách nhiệm quản lý chi phí, không phải tài khoản sổ cái |
| Production order | Lệnh thực hiện sản xuất và đối tượng liên quan tập hợp chi phí theo thiết kế |
| Profit center | Góc nhìn trách nhiệm quản trị, không đồng nhất với cost center |
| Doanh thu | Giá trị được ghi nhận theo mô hình nghiệp vụ/kế toán; phải nêu nguồn và phạm vi khi dùng làm chỉ tiêu |
| Giá bán | Điều kiện thương mại của giao dịch, không phải giá vốn |
| Giá vốn | Giá trị chi phí của phần hàng bán theo mô hình đang xét; phải nêu thời điểm và nguồn |
| Thanh toán | Sự kiện xử lý tiền hoặc nghĩa vụ theo định nghĩa đã chọn |
| Bù trừ/clearing | Xử lý quan hệ các khoản mở theo cơ chế kế toán; không luôn chứng minh có tiền ngân hàng |

Cụm “đã thanh toán” cần nói rõ đã ghi nhận chứng từ thanh toán, đã phát hành lệnh, đã nhận xác nhận ngân hàng hay đã đối chiếu sao kê. Nếu mục tiêu là kiểm tra dòng tiền, một trạng thái bù trừ riêng lẻ có thể chưa đủ bằng chứng.

### 5.6. Các loại ngày phải có tên riêng

“Ngày hóa đơn” hoặc “ngày giao dịch” có thể bị dùng cho nhiều trường. Với nghiệp vụ kế toán, cần phân biệt document date, posting date và entry date theo đối tượng và ứng dụng liên quan.

Trong ví dụ kế toán FI, posting date xác định kỳ ghi sổ; nó có thể khác document date và ngày nhập hệ thống. Vì vậy, báo cáo theo tháng cần ghi rõ dùng ngày nào. [SAP Help — Entering Document Headers](https://help.sap.com/docs/SAP_ERP/34e83d3c59844048bb8289f00ce23ddd/fe4ad953189a424de10000000a174cb4.html?version=6.17.latest).

Từ điển cho từng chỉ tiêu nên ghi trường ngày và quy tắc chốt. Không mặc định mọi trường có chữ “date” trên hóa đơn, delivery và journal entry mang cùng nghĩa.

## 6. Ví dụ một mục từ điển đầy đủ

### TERM-GR-01 — Ghi nhận nhận hàng theo đơn mua

| Thuộc tính | Nội dung minh họa |
|---|---|
| Tên ưu tiên | Ghi nhận nhận hàng theo đơn mua |
| Tên SAP/tiếng Anh | Goods receipt with reference to purchase order, trong phạm vi đã xác minh |
| Nhóm | Sự kiện giao dịch |
| Bí danh | Nhập hàng mua; nhập kho mua, khi ngữ cảnh đã rõ |
| Định nghĩa | Ghi nhận sự kiện nhận vật tư theo dòng đơn mua trong hệ thống; cập nhật lượng và thông tin chứng từ theo thiết kế. Nếu nhận hàng có định giá, có tác động giá trị và kế toán liên quan |
| Phạm vi ví dụ | Mua tồn kho có định giá; không áp nguyên xi cho mọi loại dịch vụ, tài sản hoặc nhận không định giá |
| Đầu vào | Đơn mua/dòng, vật tư, lượng, đơn vị, plant, kho, ngày và dữ liệu liên quan |
| Quan hệ | Tham chiếu đơn mua; liên hệ chứng từ vật tư, chứng từ kế toán nếu có và lịch sử mua hàng |
| Không đồng nghĩa | Tạo inbound delivery; xe đến cổng; hoàn tất cất hàng; nhận hóa đơn nhà cung cấp |
| Bằng chứng | Chứng từ vật tư cùng ngữ cảnh, lượng, đơn vị, tổ chức, ngày; kết quả tồn và bút toán khi áp dụng |
| Người phụ trách nghĩa | Chủ quy trình nhận hàng cùng MM; FI xác nhận phần định giá/hạch toán |
| Trạng thái hồ sơ | Minh họa; phải được xác nhận cho hệ thống thực tế trước khi dùng làm định nghĩa dự án |

Định nghĩa không gắn một mã giao dịch làm bản chất của khái niệm. Người dùng có thể thực hiện bằng các ứng dụng khác nhau, trong khi ý nghĩa nghiệp vụ cần được giữ ổn định.

Nếu cần thông tin kỹ thuật, liên kết tới phần thực hiện đã xác minh theo release. Không chép tên bảng, trường hoặc movement type vào định nghĩa như một quy tắc cho mọi biến thể.

## 7. Quy trình xây dựng từ điển có thể dùng được

### Bước 1 — Chốt phạm vi và người sử dụng

Bắt đầu từ những quy trình đang triển khai hoặc đang gây hiểu nhầm. Xác định các nhóm dùng chung: nghiệp vụ, functional, dữ liệu, tích hợp, phát triển, kiểm thử và hỗ trợ.

Không cần chép toàn bộ thuật ngữ SAP vào dự án. Ưu tiên các từ ảnh hưởng tới đối tượng, lượng, tiền, thời điểm, trạng thái hoặc trách nhiệm bàn giao.

### Bước 2 — Thu thập cách gọi thực tế và ví dụ

Ghi từ người dùng nói trong cuộc họp, biểu mẫu, báo cáo, yêu cầu và phiếu lỗi. Với mỗi từ, yêu cầu chỉ ra một đối tượng hoặc tình huống cụ thể để xác định nghĩa.

Ví dụ, với “kho tổng”, cần biết người dùng đang chỉ một tòa nhà, plant, storage location, warehouse number hay một nhóm báo cáo. Không quyết định ánh xạ chỉ từ tên gọi.

### Bước 3 — Tách khái niệm, hợp nhất bí danh

Nếu một từ chỉ nhiều đối tượng, tạo các mục riêng có ngữ cảnh rõ. Nếu nhiều từ cùng nghĩa, chọn tên ưu tiên và giữ bí danh tìm kiếm. Kiểm tra mục đã tồn tại trước khi tạo mới.

Không gộp “production order” với “internal order” vì cả hai đều là order. Cũng không tạo hai định nghĩa giống nhau chỉ vì một nhóm nói tiếng Việt và nhóm khác dùng tiếng Anh.

### Bước 4 — Xác minh đối tượng và phạm vi SAP

Dùng tài liệu đúng sản phẩm/release và dữ liệu mẫu trong hệ thống đích. Chỉ rõ phần nào là tên chuẩn, phần nào là quy ước của doanh nghiệp và phần nào chưa xác minh.

Khi có khác biệt giữa ECC và S/4HANA hoặc giữa các giải pháp kho, giữ phạm vi trong mục hoặc tạo phần ánh xạ phù hợp. Không thay toàn bộ từ cũ bằng từ mới nếu ý nghĩa hoặc cấu trúc đối tượng khác nhau.

### Bước 5 — Rà soát xuyên phân hệ

Một thuật ngữ liên quan nhiều nhóm cần được các nhóm đó cùng kiểm tra. Với “hóa đơn mua đã hoàn tất”, mua hàng có thể nghĩ đủ số lượng, kế toán nghĩ đã ghi công nợ, còn người thanh toán nghĩ khoản mở đã được xử lý. Cần tách những kết quả ấy thành các trạng thái riêng.

Chủ quy trình xác nhận nghĩa nghiệp vụ; chuyên gia SAP xác nhận cách ánh xạ; chủ dữ liệu xác nhận định danh và quy tắc; kiểm thử xác nhận rằng định nghĩa đủ rõ để tạo kết quả mong đợi.

### Bước 6 — Phát hành và dùng trong tài liệu

Cấp mã ổn định, phiên bản, trạng thái và người chịu trách nhiệm. Liên kết các mục từ sơ đồ, yêu cầu, quy tắc dữ liệu và test case. Với từ dễ nhầm, ghi tên ưu tiên kèm tên SAP ở lần xuất hiện đầu.

Không coi việc lưu một bảng thuật ngữ là hoàn tất nếu các tài liệu thực thi vẫn dùng tên mơ hồ và không có tham chiếu.

### Bước 7 — Quản lý thay đổi và nơi sử dụng

Khi định nghĩa đổi, xác định những quy trình, trường dữ liệu, báo cáo, tiêu chí và kịch bản chịu ảnh hưởng. Giữ lịch sử và lý do; nếu mục được thay thế, lưu liên kết sang mục mới thay vì xóa làm đứt tham chiếu.

Ví dụ, nếu “đã giao” được thống nhất lại là khách hàng xác nhận nhận thay vì hàng rời kho, chỉ tiêu thời gian giao và điều kiện kết thúc quy trình đều phải được xem lại. Đây là thay đổi ngữ nghĩa, không chỉ sửa tên cột.

## 8. Dùng từ điển để viết lại một yêu cầu mơ hồ

### Yêu cầu ban đầu

> Khi đơn xong thì khóa hóa đơn và báo cáo kho theo ngày nhận phải khớp tiền.

Câu này chưa xác định được “đơn”, “xong”, “hóa đơn”, “khóa”, “kho”, “ngày nhận” và “tiền”. Không nên chuyển ngay sang cấu hình vì mỗi cách hiểu có thể tạo giải pháp khác.

### Những câu hỏi cần giải quyết qua từ điển và yêu cầu

| Từ | Nội dung phải chốt |
|---|---|
| Đơn | Purchase order, sales order, production order hay chứng từ ngoài SAP? |
| Xong | Đủ lượng nhận, đủ hóa đơn, đã thanh toán hay trạng thái nghiệp vụ khác? |
| Khóa hóa đơn | Ngăn tạo, ngăn ghi sổ, ngăn sửa hay chặn thanh toán? |
| Kho | Phạm vi plant/storage location hay kho chi tiết nào? |
| Ngày nhận | Ngày hàng đến thực tế, ngày nhận ghi trên chứng từ hay posting date? |
| Khớp tiền | Giá trị tồn, GR/IR, công nợ hay giá trị hóa đơn; tiền tệ và phạm vi nào? |

Sau khi các bên xác nhận, có thể có một yêu cầu cụ thể như:

> Với đơn mua tồn kho trong phạm vi đã chọn, báo cáo đối chiếu nhận hàng và hóa đơn phải hiển thị lượng cùng giá trị theo dòng đơn mua, các chứng từ nhận và hóa đơn liên quan, và bộ lọc ngày đã thống nhất. Trạng thái đủ nhận, đủ hóa đơn và thanh toán được phân biệt. Quy tắc chặn thanh toán được mô tả riêng bằng điều kiện và hành vi đã xác nhận.

Đây là cách phân rã câu ban đầu thành nội dung có thể làm rõ và kiểm thử; nó chưa tự quyết định quy tắc chặn hoặc mức dung sai nếu người nghiệp vụ chưa chốt.

## 9. Ví dụ số liệu cho thấy tên trạng thái quan trọng thế nào

Doanh nghiệp mua tồn kho 10 cái vật tư A, đơn giá 100.000 VND/cái, tổng 1.000.000 VND. Nhận đủ hàng, mới ghi nhận hóa đơn 6 cái cùng đơn giá, chưa thanh toán. Không có tồn đầu, thuế, chênh lệch, xuất dùng hoặc đảo; cùng tiền tệ và thời điểm chốt.

| Nội dung cần nói chính xác | Kết quả |
|---|---|
| Đơn mua đã nhận đủ theo dữ kiện | 10 cái đã nhận |
| Đã ghi nhận hóa đơn đủ đơn mua chưa? | Chưa; mới 6 cái, 600.000 VND |
| Tồn của ca | 10 cái, giá trị 1.000.000 VND |
| Phải trả từ hóa đơn đã ghi nhận | 600.000 VND |
| GR/IR của ca sau nhận và hóa đơn | Dư Có 400.000 VND trong mô hình đơn giản này |
| Đã thanh toán chưa? | Chưa |

Nếu người dùng gọi đơn này là “đã hoàn tất” chỉ vì nhận đủ 10 cái, kế toán có thể hiểu nhầm không còn gì cần xử lý. Từ điển nên phân biệt “đủ nhận”, “đủ hóa đơn”, “khoản phải trả đã được xử lý” và “quy trình đạt điều kiện kết thúc”.

Không dùng một nhãn “hoàn tất” tự định nghĩa trong bảng để suy ra trạng thái kỹ thuật SAP phải có cùng tên và tự động thay đổi. Cần ánh xạ trạng thái nghiệp vụ mong muốn tới dữ liệu và trạng thái hệ thống thực tế.

## 10. Tiêu chí đánh giá chất lượng từ điển

Một từ điển sẵn sàng dùng trong công việc khi người thuộc nhóm khác có thể:

1. Tìm bằng tên ưu tiên, bí danh hoặc tên SAP.
2. Hiểu định nghĩa mà không phải đoán đối tượng hoặc quy trình.
3. Biết phạm vi sản phẩm, tổ chức và trường hợp không áp dụng.
4. Phân biệt được với các mục dễ nhầm.
5. Xác định cần bằng chứng nào để nhận diện đối tượng hoặc trạng thái.
6. Biết người phụ trách, nguồn và phiên bản đang hiệu lực.
7. Nối thuật ngữ tới yêu cầu, dữ liệu, quy trình và kiểm thử liên quan.

Cũng nên kiểm tra những câu trong tài liệu: có còn “đơn”, “xong”, “đúng tiền”, “kho tổng” hoặc “role” không kèm ngữ cảnh ở nơi dễ gây nhầm không. Không phải mọi dạng rút gọn đều sai, nhưng nơi ra quyết định hoặc viết tiêu chí phải đủ rõ.

## 11. Bài tập tự đối chiếu

### Đề bài

Một người dùng ghi phiếu lỗi:

> PO 12345 đã giao đủ nhưng invoice chưa xong. Kho có 50, finance nói chưa lên tiền. Nhờ cấp thêm role cho khách.

Hãy xác định ít nhất sáu điểm mơ hồ và đề xuất cách ghi để người tiếp nhận truy được đúng đối tượng. Sau đó phân loại các mục sau: company code, cost center, sales order, goods issue, posting date và “đã thanh toán”.

### Tự đối chiếu

Những điểm mơ hồ gồm:

- PO là purchase order trong SAP hay đơn đặt hàng của khách bên ngoài.
- 12345 thuộc loại đối tượng, hệ thống và ngữ cảnh định danh nào.
- “Đã giao đủ” là đủ theo số lượng nào và sự kiện nào.
- Invoice là hóa đơn nhà cung cấp, billing document, chứng từ kế toán hay đầu ra khác.
- “Chưa xong” là chưa tạo, chưa ghi sổ, bị chặn hay chưa bù trừ.
- “Kho có 50” thiếu vật tư, đơn vị, plant/kho, loại tồn và thời điểm.
- “Chưa lên tiền” thiếu chỉ tiêu, tiền tệ, tài khoản, đối tác, ngày và nguồn xem.
- “Role cho khách” có thể là vai trò BP/partner function hoặc quyền của người dùng; cần tách rõ.

Một phiếu rõ nên ghi hệ thống/môi trường, loại và định danh chứng từ, dòng hàng, dữ kiện mong đợi, trạng thái thực tế, lượng/đơn vị, phạm vi tổ chức, trường ngày dùng để so sánh và bằng chứng liên quan. Yêu cầu quyền người dùng hoặc bổ sung dữ liệu vai trò đối tác nên được mô tả đúng loại thay vì gộp vào một câu.

Phân loại khái niệm:

| Mục | Nhóm phù hợp |
|---|---|
| Company code | Đơn vị tổ chức |
| Cost center | Đối tượng dữ liệu chủ/trách nhiệm quản trị trong ngữ cảnh CO |
| Sales order | Chứng từ hoặc đối tượng giao dịch |
| Goods issue | Sự kiện ghi nhận biến động vật tư theo ngữ cảnh |
| Posting date | Thuộc tính ngày dùng cho ghi sổ ở đối tượng liên quan |
| Đã thanh toán | Trạng thái nghiệp vụ cần định nghĩa cụ thể bằng sự kiện và bằng chứng |

Từ điển thuật ngữ có ích khi giúp các bên dùng cùng một khái niệm và kiểm tra cùng một đối tượng. Với SAP Functional, sự thống nhất đó phải đi đến được dữ liệu chủ, chứng từ, trạng thái và tác động kế toán, thay vì dừng ở việc dịch tên màn hình.