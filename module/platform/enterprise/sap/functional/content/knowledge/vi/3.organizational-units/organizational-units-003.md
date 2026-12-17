# Thiết lập purchasing organization, purchasing group và trách nhiệm mua hàng

## Mục tiêu học tập

Một đơn mua cần thể hiện rõ ai đứng ra mua, mua cho đơn vị và plant nào, ai theo dõi công việc hằng ngày và ai kiểm tra hoặc phê duyệt. Trong SAP, purchasing organization và purchasing group giải quyết những phần khác nhau của bài toán này. Nhầm hai đối tượng có thể dẫn tới cấu trúc quá nhiều mã, dữ liệu nhà cung cấp không đúng phạm vi, đơn mua không hợp lệ hoặc trách nhiệm xử lý không rõ.

Bài học đặt việc thiết lập tổ chức mua trong chuỗi đầu cuối: nhu cầu từ sản xuất hoặc bộ phận sử dụng, mua hàng, nhận hàng, kiểm tra hóa đơn và ghi nhận công nợ. Người làm SAP Functional cần kiểm chứng cả quan hệ tổ chức lẫn dữ liệu chủ, chứng từ và bút toán liên quan.

Sau bài học, bạn có thể:

- Phân biệt purchasing organization với purchasing group và vai trò người dùng.
- Chọn mô hình mua theo plant, theo company code hoặc xuyên company code khi hệ thống hỗ trợ.
- Thiết lập các quan hệ tổ chức cần thiết và dữ liệu phụ thuộc.
- Xây ma trận trách nhiệm giữa người yêu cầu, người mua, kho, người phê duyệt và kế toán.
- Kiểm thử các tổ hợp hợp lệ, không hợp lệ và đầu ra tài chính của quy trình.

Cơ chế cấu hình phụ thuộc SAP ECC, SAP S/4HANA, release và edition. Các mã trong ví dụ là giả lập. Trước khi thực hiện, phải xác nhận nền tảng và công cụ cấu hình được hỗ trợ của hệ thống đích.

## 1. Hai đối tượng trả lời hai câu hỏi khác nhau

### 1.1. Purchasing organization: đơn vị tổ chức chịu trách nhiệm mua

Purchasing organization là đơn vị tổ chức theo yêu cầu mua sắm: mua vật tư hoặc dịch vụ, đàm phán điều kiện và chịu trách nhiệm cho các giao dịch mua thuộc phạm vi được thiết kế. Quan hệ với company code và plant xác định nó phục vụ đơn vị nào.

Nó không chỉ là tên phòng mua hàng. Một nhóm nhân sự tập trung có thể làm việc cho nhiều purchasing organization, hoặc một purchasing organization có nhiều nhóm người mua phụ trách các danh mục khác nhau.

### 1.2. Purchasing group: người mua hoặc nhóm người mua phụ trách công việc

Purchasing group đại diện một người mua hoặc nhóm người mua chịu trách nhiệm hoạt động mua nhất định, chẳng hạn nguyên liệu, phụ tùng hoặc dịch vụ. Nó hỗ trợ phân công, liên hệ với nhà cung cấp, xử lý nhu cầu và phân tích theo trách nhiệm.

Trong cấu trúc mua của ERP được trình bày ở bài này, purchasing group không có quan hệ gán tổ chức trực tiếp vào purchasing organization, company code hoặc plant như purchasing organization có với plant. Ma trận nội bộ “G01 phụ trách PCTR” là quy tắc trách nhiệm của doanh nghiệp, không tự trở thành một quan hệ gán kỹ thuật như PCTR–plant. [SAP Learning — Identifying the Organizational Units in Procurement](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/identifying-the-organizational-units-in-procurement).

### 1.3. Bảng phân biệt

| Tiêu chí | Purchasing organization | Purchasing group |
|---|---|---|
| Câu hỏi chính | Đơn vị tổ chức nào thực hiện và chịu trách nhiệm mua? | Người mua hoặc nhóm nào theo dõi công việc? |
| Quan hệ cấu trúc | Có quan hệ với plant và có thể với company code theo mô hình | Không được gán trực tiếp vào các đơn vị tổ chức ấy trong mô hình ERP này |
| Dữ liệu liên quan | Dữ liệu mua của nhà cung cấp, điều kiện, hợp đồng và chứng từ theo phạm vi tổ chức mua | Thông tin người mua, liên hệ, dữ liệu trách nhiệm trên nhu cầu/chứng từ |
| Ví dụ | PCTR — mua tập trung cho các plant được gán | G01 — nhóm nguyên liệu; G02 — nhóm phụ tùng |
| Không thay thế | Company code chịu kế toán, plant nhận hàng | Tài khoản người dùng, quyền truy cập hoặc người phê duyệt |

Một purchasing group có thể được dùng trong công việc cho nhiều tổ chức mua nếu quy trình và quyền cho phép. Điều đó không làm các purchasing organization trở thành một đơn vị duy nhất.

### 1.4. Không áp mô hình của sản phẩm khác một cách máy móc

Các giải pháp như SRM, hệ thống mua tập trung hoặc nền tảng ngoài ERP có thể có mô hình tổ chức và ánh xạ riêng. Nếu thông báo ở một hệ thống nói purchasing group chưa được gán cho purchasing organization, cần xác định đúng sản phẩm và lớp phát sinh thông báo trước khi kết luận cấu trúc ERP phải có quan hệ tương tự.

Bài này không thiết kế mô hình tổ chức cho mọi sản phẩm mua sắm SAP. Khi tích hợp, phải giữ rõ đối tượng nào ở hệ thống nào và quan hệ nào là ánh xạ giữa hệ thống.

## 2. Chọn mô hình tổ chức mua

### 2.1. Mua riêng cho một plant

Một purchasing organization phục vụ một plant trong một company code. Mô hình có thể phù hợp khi plant có trách nhiệm mua riêng theo yêu cầu đã xác nhận.

Quan hệ cốt lõi trong mô hình này:

- Purchasing organization gán vào company code liên quan.
- Purchasing organization gán vào plant cần phục vụ.
- Plant thuộc company code đó.

Không nhất thiết mỗi plant phải có một purchasing organization riêng. Nếu điều kiện, dữ liệu và trách nhiệm mua tương đồng, có thể đánh giá mô hình dùng chung.

### 2.2. Mua cho nhiều plant trong cùng company code

Một purchasing organization gán vào một company code và nhiều plant thuộc company code đó. Đây là lựa chọn khác với việc tạo một tổ chức mua cho từng kho hoặc địa điểm.

Gán purchasing organization vào company code không tự làm nó phục vụ mọi plant của company code. Quan hệ purchasing organization–plant vẫn phải có cho các plant cần mua.

### 2.3. Mua xuyên company code

Trong mô hình cross-company-code purchasing organization được hỗ trợ, purchasing organization không gán vào một company code và được gán tới các plant của những company code cần phục vụ. Mô hình này hỗ trợ trách nhiệm mua chung trong khi kế toán của các company code vẫn được phân biệt.

SAP mô tả ba nhóm chính: plant-specific, cross-plant trong một company code và cross-company-code. Lựa chọn được thể hiện qua quan hệ gán, không chỉ qua tên gọi “mua tập trung”. [SAP Help — Purchasing Organizations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/1db9f3924d8d41888cf6908d60c6e368.html).

### 2.4. Những quan hệ phải kiểm tra

| Quan hệ | Nguyên tắc cần xác minh |
|---|---|
| Plant–company code | Plant có company code xác định trong cấu trúc tiêu chuẩn |
| Purchasing organization–company code | Có thể gán một company code hoặc không gán theo mô hình được hỗ trợ |
| Purchasing organization–plant | Gán rõ các plant được phục vụ; không suy từ company code |
| Nhiều purchasing organization–một plant | Có thể có theo mô hình được thiết kế; cần phân biệt mục đích và dữ liệu |
| Purchasing group–tổ chức mua/plant | Ma trận trách nhiệm không mặc nhiên là quan hệ gán cấu trúc ERP |

Tổ chức mua xuyên company code không tự biến một đơn mua thông thường thành chứng từ gom mọi plant và công nợ của nhiều company code. Cần xác minh loại quy trình và quy tắc chứng từ cụ thể; trong thiết kế đơn giản, tạo chứng từ riêng theo company code chịu trách nhiệm tương ứng.

## 3. Mua tập trung, tổ chức mua tham chiếu và hệ thống mua tập trung khác nhau

### 3.1. Một purchasing organization thực hiện mua cho nhiều đơn vị

Đây là thiết kế tổ chức vận hành trong ERP: cùng purchasing organization được dùng trên chứng từ của các plant trong phạm vi hợp lệ. Nó yêu cầu quan hệ gán và dữ liệu chủ phù hợp.

### 3.2. Reference purchasing organization để dùng điều kiện hoặc hợp đồng chung

Doanh nghiệp có thể giữ các tổ chức mua vận hành riêng nhưng dùng điều kiện hoặc hợp đồng được một tổ chức mua tham chiếu đàm phán, theo cơ chế hệ thống hỗ trợ.

Tổ chức mua tham chiếu không tự thay tổ chức mua vận hành trên mọi chứng từ. Cần xác định quan hệ tham chiếu, điều kiện truy cập và dữ liệu hợp đồng. Tài liệu SAP mô tả việc cho các purchasing organization sử dụng điều kiện hoặc hợp đồng của reference purchasing organization khi cấu hình thích hợp. [SAP Help — Conditions for Several Purchasing Organizations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/d87fb65334e6b54ce10000000a174cb4.html).

### 3.3. Giải pháp central procurement hoặc hub là một phạm vi kiến trúc khác

Một purchasing organization đặt tên PCTR trong cùng ERP không đồng nghĩa đã triển khai giải pháp hub mua sắm kết nối nhiều backend. Nếu có hệ thống mua tập trung, cần phân tích thêm đối tượng nguồn/đích, ánh xạ tổ chức, dữ liệu đối tác, chứng từ, trạng thái và lỗi tích hợp.

Không dùng cấu hình reference purchasing organization để tuyên bố đã hoàn thành một thiết kế central procurement xuyên hệ thống. Cũng không triển khai thêm một sản phẩm chỉ vì doanh nghiệp dùng cụm từ “mua tập trung” trước khi hiểu mục tiêu thực tế.

## 4. Thiết kế purchasing group theo trách nhiệm bền vững

### 4.1. Chọn cách phân nhóm

Có thể phân nhóm theo danh mục, chuyên môn, phạm vi địa điểm hoặc trách nhiệm xử lý. Nên ưu tiên cách mà người dùng có thể nhận diện và duy trì lâu dài.

Ví dụ:

| Mã giả lập | Tên nhóm | Trách nhiệm chính |
|---|---|---|
| G01 | Nguyên liệu | Theo dõi nhu cầu và mua nguyên liệu sản xuất |
| G02 | Phụ tùng | Mua phụ tùng, vật tư bảo trì theo phạm vi đã chốt |
| G03 | Dịch vụ | Phối hợp mua dịch vụ với người xác nhận thực hiện và kế toán |

Purchasing group trong mô hình chuẩn thường có mã ba ký tự chữ/số cùng mô tả và thông tin liên hệ. SAP cung cấp hoạt động Create Purchasing Groups để duy trì. [SAP Learning — Maintaining Purchasing Groups](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-purchasing-groups_c51a624b-a7e8-4b4e-a4a0-9e06417e8232).

Không cần tạo mã mới cho mọi nhân viên nếu trách nhiệm thực chất thuộc cùng nhóm. Ngược lại, một nhóm quá rộng có thể làm báo cáo và xử lý tồn đọng không còn xác định được ai phụ trách.

### 4.2. Tách nhóm trách nhiệm khỏi tài khoản đăng nhập

Purchasing group là mã nghiệp vụ; tài khoản người dùng là danh tính đăng nhập. Hai người có thể cùng xử lý công việc của G01; một người có thể được giao làm thay cho nhóm khác theo quy trình và quyền được thiết kế.

Cần ghi rõ:

- Ai là người phụ trách chính của nhóm.
- Ai có thể thay thế và trong trường hợp nào.
- Ai duy trì thông tin liên hệ.
- Ai tiếp nhận nhu cầu mới và xử lý giao dịch đang mở khi nhân sự đổi.
- Ai xem báo cáo tồn đọng và quyết định chuyển trách nhiệm.

Email nhóm không tự làm mọi thông báo đi đúng người. Cần kiểm tra cơ chế thông báo của ứng dụng hoặc workflow đang sử dụng.

### 4.3. Định nghĩa nguồn đề xuất purchasing group

Purchasing group có thể được đề xuất từ dữ liệu vật tư, thiết lập người dùng, cấu hình xác định hoặc dữ liệu chứng từ nguồn tùy ứng dụng và quy trình. Phải kiểm tra đường đi cụ thể thay vì ghi “hệ thống tự lấy nhóm mua” mà không chỉ rõ nguồn.

Dữ liệu mua của vật tư có thể ghi người hoặc nhóm chịu trách nhiệm mua; đây là một nguồn thông tin nghiệp vụ quan trọng. [SAP Help — Maintaining Purchasing Data in Material Master Record](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/407eb65334e6b54ce10000000a174cb4.html).

Với mỗi luồng tạo nhu cầu, cần thử riêng: tạo thủ công, từ hoạch định, từ chứng từ trước hoặc từ giao diện. Cùng vật tư không bảo đảm mọi đường tạo có cùng thứ tự ưu tiên mặc định.

## 5. Dữ liệu chủ phụ thuộc vào tổ chức mua

### 5.1. Nhà cung cấp hoặc Business Partner

Trong S/4HANA, cần phân biệt dữ liệu chung của BP, dữ liệu kế toán ở company code và dữ liệu mua theo purchasing organization. Các phần có trách nhiệm và mục đích khác nhau.

Dữ liệu mua có thể gồm tiền tệ đơn mua, Incoterms, thông tin đối tác và các kiểm soát mua. Dữ liệu kế toán phục vụ những việc như tài khoản đối chiếu, phương thức thanh toán hoặc các thông tin liên quan. Có dữ liệu ở một phần không tự chứng minh đã đủ phần còn lại. [SAP Learning — Creating Business Partners](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-business-partners).

Với ECC, cần kiểm tra mô hình vendor đang dùng. Không tạo thêm một nhà cung cấp trùng chỉ vì chưa có dữ liệu mua ở purchasing organization mới; phải xác định nhu cầu mở rộng dữ liệu của đối tác hiện có.

### 5.2. Vật tư, điều kiện và nguồn cung

Dữ liệu vật tư theo plant phải hỗ trợ bước mua và nhận/định giá theo bản chất giao dịch. Nếu thay đổi tổ chức mua, cần đánh giá lại purchasing info record, hợp đồng và dữ liệu nguồn cung có liên quan.

Purchasing info record có thể giữ điều kiện ở mức purchasing organization hoặc purchasing organization/plant. Vì vậy, một giá tồn tại cho tổ chức mua cũ không có nghĩa sẽ được áp cho tổ chức mua mới. [SAP Learning — Working With Purchasing Info Records](https://learning.sap.com/courses/sourcing-in-sap-s4hana/working-with-purchasing-info-records).

Những kiểm tra cần có:

- Đúng supplier, vật tư, tổ chức mua và plant nếu áp dụng.
- Đơn vị mua và đơn vị cơ sở có quy đổi đúng không.
- Giá, điều kiện, tiền tệ và hiệu lực có phù hợp không.
- Dữ liệu nguồn cung có đủ để xác định theo đường xử lý đã chọn không.
- Đối với mua tiêu dùng hoặc dịch vụ, đối tượng chịu phí và cách xác nhận có đúng không.

### 5.3. Tổ chức mua không thay cho company code chịu công nợ

Dù một purchasing organization phục vụ nhiều company code, hóa đơn phải ghi vào đúng phạm vi kế toán và đối tác tương ứng. Không đối chiếu công nợ chỉ bằng purchasing group hoặc tên người mua.

Khi nhận hàng có định giá, cần kiểm tra lượng và giá trị tại đúng plant, cùng tác động tài chính theo thiết kế. Khi ghi hóa đơn, cần đối chiếu đơn mua, nhận hàng và công nợ. Đây là trách nhiệm phối hợp MM–kho–FI, có CO khi giao dịch ghi vào đối tượng chi phí.

## 6. Thiết lập cấu hình theo một trình tự có thể kiểm tra

### Bước 1 — Xác nhận thiết kế tổ chức

Chốt sản phẩm, release, edition và mô hình mua. Chuẩn bị ma trận company code, plant và purchasing organization, cùng danh mục purchasing group và trách nhiệm.

Với mỗi tổ chức mua, phải trả lời: phục vụ plant nào, có gán company code không, dữ liệu đối tác/điều kiện nằm ở đâu và ai chịu trách nhiệm vận hành.

### Bước 2 — Tạo hoặc kiểm tra purchasing organization

Trong hệ thống có IMG phù hợp, sử dụng hoạt động duy trì purchasing organization trong Enterprise Structure. Trong Public Edition, dùng công cụ tổ chức và cấu hình được cung cấp theo môi trường triển khai.

Ghi mã, tên và phạm vi nghiệp vụ. Không suy ra mô hình gán từ tên “central” hoặc từ việc sao chép một tổ chức mẫu.

### Bước 3 — Thiết lập quan hệ với company code và plant

- Mô hình theo company code: gán đúng company code và các plant thuộc phạm vi.
- Mô hình xuyên company code: giữ purchasing organization không gán vào company code, gán các plant cần phục vụ theo khả năng sản phẩm.
- Nếu một plant có nhiều tổ chức mua, ghi rõ khi nào dùng từng tổ chức.

Đọc lại quan hệ sau lưu để xác nhận đúng. Một purchasing organization tồn tại nhưng chưa gán plant có thể chưa thực hiện được mua cho plant đó.

### Bước 4 — Duy trì purchasing group

Sử dụng hoạt động **Create Purchasing Groups** hoặc chức năng tương ứng. Trong hệ thống IMG, thường nằm trong phạm vi Materials Management → Purchasing; Public Edition có hoạt động cấu hình tương ứng qua môi trường được hỗ trợ.

Nhập mã, mô tả và thông tin liên hệ được yêu cầu. Thông tin này phải phản ánh trách nhiệm đã chốt. Không tìm một quan hệ gán purchasing group–purchasing organization trong cấu trúc ERP chỉ để mô phỏng sơ đồ phòng ban.

### Bước 5 — Hoàn thiện dữ liệu và các quy tắc đề xuất

Chuẩn bị dữ liệu đối tác, vật tư, info record/hợp đồng và nguồn đề xuất purchasing group. Chốt người được thay đổi các giá trị trên chứng từ và trường hợp cần kiểm tra thêm.

Không giả định đổi mã nhóm trong dữ liệu chủ sẽ cập nhật tự động mọi chứng từ đang mở. Phải đánh giá quy tắc đề xuất khi tạo mới, cách sao chép và cách xử lý giao dịch hiện có.

### Bước 6 — Thiết lập quyền, workflow và liên hệ

Phối hợp với nhóm phân quyền và chủ quy trình để xác định người được tạo/sửa/xem theo tổ chức, plant, nhóm mua và loại chứng từ phù hợp. Chốt người duyệt, người thay thế, điều kiện và hành vi sau thay đổi nếu yêu cầu có phê duyệt.

Tạo G01 không tự cấp quyền cho các thành viên và không tự chỉ định ai là người phê duyệt. Cấu trúc, quyền và workflow là các thành phần liên quan nhưng phải được thiết kế riêng.

### Bước 7 — Chạy thử và đối chiếu

Dùng tài khoản đại diện, dữ liệu đúng phạm vi và những tổ hợp có/không được phép. Chạy tiếp tới nhận hàng và hóa đơn cho luồng đại diện để kiểm chứng tổ chức mua không chỉ tạo được đơn mà còn đi đúng lượng, giá trị và công nợ.

## 7. Ma trận trách nhiệm mua hàng

Một ma trận hữu ích phải nói rõ ai làm, ai quyết định và ai tiếp nhận đầu ra. Các vai trò dưới đây minh họa phân công; doanh nghiệp cần xác nhận chi tiết theo mô hình của mình.

| Hoạt động | Người thực hiện chính | Bên phối hợp hoặc kiểm tra | Đầu ra bàn giao |
|---|---|---|---|
| Xác định nhu cầu | Bộ phận sử dụng hoặc hoạch định | Sản xuất, kho, CO khi cần đối tượng phí | Nhu cầu có vật tư/dịch vụ, lượng, thời điểm và phạm vi |
| Rà soát và tìm nguồn | Purchasing group phụ trách | Chủ dữ liệu, người yêu cầu, nhóm tìm nguồn | Nguồn cung và điều kiện có cơ sở |
| Tạo và theo dõi đơn mua | Người mua được phân công | Chủ tổ chức mua và người phê duyệt theo quy tắc | Đơn đúng tổ chức, plant, đối tác và điều kiện |
| Phê duyệt | Người được chỉ định theo workflow/chính sách | Người mua hoặc người yêu cầu xử lý thiếu sót | Quyết định và trạng thái đủ điều kiện bước tiếp |
| Nhận vật tư/xác nhận dịch vụ | Kho hoặc người xác nhận thực hiện | Người mua xử lý giao thiếu, sai hoặc tranh chấp | Bằng chứng nhận/thực hiện và chứng từ liên quan |
| Kiểm tra hóa đơn | Kế toán cùng chức năng kiểm tra hóa đơn phù hợp | Kho, người mua, người xác nhận dịch vụ | Hóa đơn/công nợ và chênh lệch được xử lý |
| Thanh toán | Kế toán phải trả và nhóm xử lý tiền | Người có trách nhiệm phê duyệt thanh toán | Kết quả theo điều kiện thanh toán đã chốt |
| Theo dõi tồn đọng | Chủ quy trình và nhóm mua liên quan | Kho, kế toán, bộ phận sử dụng | Danh sách vấn đề có người nhận và hạn xử lý |

Purchasing group không nhất thiết là người thực hiện mọi dòng trong bảng. Người mua có thể theo dõi vấn đề hóa đơn nhưng không có quyền tự xác nhận hàng thực nhận hoặc tự thanh toán.

## 8. Quyền và phê duyệt cần được kiểm chứng riêng

### 8.1. Mã nhóm là dữ liệu, quyền là cơ chế kiểm soát

Một hệ thống có thể kiểm tra quyền theo tổ chức mua, nhóm mua, plant hoặc loại chứng từ tùy hoạt động. Cần phối hợp với chuyên gia phân quyền xác định cơ chế thực sự được kiểm tra ở từng ứng dụng và bước xử lý.

Tài liệu SAP cho thấy các authorization object mua hàng có thể phân biệt purchasing organization, purchasing group và plant trên đơn mua. Tuy nhiên, không được suy ra cùng một object chặn được mọi hoạt động nhận hàng hoặc hóa đơn. [SAP Help — Purchase Order Item](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/33192c1211354eed9e40fac66e55fcc1.html?version=2023.latest).

Các phép kiểm cần đặt đúng mục tiêu: người mua có được đổi tổ chức không; người ngoài nhóm có được sửa chứng từ không; người kho có quyền nhận hàng trong phạm vi của họ không. Không chứng minh một quyền bằng cách chỉ kiểm tra màn hình người dùng nhìn thấy mã nào.

### 8.2. Không tự đồng nhất purchasing group với người phê duyệt

Nếu doanh nghiệp dùng purchasing group làm một điều kiện xác định phê duyệt, phải xác nhận công cụ workflow hỗ trợ đúng trường và quy tắc. Cần thử cả nhóm đúng, nhóm thay thế, thay đổi nhóm sau khi tạo và các trường hợp không xác định được người duyệt.

Một tài khoản có quyền sửa đơn chưa chắc có quyền phê duyệt đơn. Một trưởng nhóm được ghi tên trong mô tả G01 cũng chưa tự trở thành người nhận tác vụ.

## 9. Ví dụ thiết kế và kiểm chứng

### 9.1. Dữ kiện tổ chức

Doanh nghiệp giả lập có:

| Company code | Plant | Chức năng |
|---|---|---|
| VN01 | HN01 | Sản xuất và nhận nguyên liệu |
| VN01 | DN01 | Kho phân phối |
| VN02 | SG01 | Sản xuất |

Ban mua hàng tập trung đàm phán và đặt hàng cho cả ba plant. Nhóm G01 phụ trách nguyên liệu ở HN01 và SG01; G02 phụ trách phụ tùng, có thể phục vụ cả ba plant theo phân công. Kho nhận theo plant; kế toán quản lý công nợ riêng cho VN01 và VN02.

Giả định hệ thống đích hỗ trợ mô hình cross-company-code purchasing organization trong cùng ERP. Nhu cầu không bao gồm triển khai một hub ngoài ERP.

### 9.2. Phương án

Tạo purchasing organization **PCTR**, không gán vào một company code, gán tới HN01, DN01 và SG01. Duy trì G01 và G02 là hai nhóm trách nhiệm.

| Nội dung | Thiết lập hoặc quy tắc |
|---|---|
| Quan hệ kỹ thuật PCTR–plant | HN01, DN01, SG01 |
| Quan hệ PCTR–company code | Không gán trong mô hình xuyên company code này |
| G01 | Nhóm nguyên liệu; trách nhiệm nghiệp vụ tại HN01 và SG01 |
| G02 | Nhóm phụ tùng; phạm vi theo ma trận đã chốt |
| Dữ liệu supplier | Có dữ liệu mua cho PCTR và dữ liệu kế toán cần thiết cho company code sử dụng |
| Quyền | Người được phân công có quyền phù hợp; không suy từ việc G01/G02 tồn tại |
| Phê duyệt | Theo điều kiện và người duyệt đã được thiết kế riêng |

Không ghi “gán G01 vào PCTR” như một bước cấu hình tổ chức ERP. Hãy ghi “G01 được giao xử lý các nhu cầu thuộc phạm vi này” và xác định công cụ hoặc kiểm soát nào thực thi phân công nếu cần.

### 9.3. Giao dịch mẫu

Lập hai đơn mua độc lập của cùng nhà cung cấp đủ dữ liệu, cùng tiền tệ VND:

| Ca | Company code | Purchasing organization | Purchasing group | Plant | Dữ kiện |
|---|---|---|---|---|---|
| PO-A | VN01 | PCTR | G01 | HN01 | 100 cái R × 50.000 VND = 5.000.000 VND |
| PO-B | VN02 | PCTR | G01 | SG01 | 80 cái R × 50.000 VND = 4.000.000 VND |

Giả định mua tồn kho có định giá, không có thuế, phụ phí, tỷ giá hoặc chênh lệch giá; nhận đủ rồi ghi đủ hóa đơn cho từng đơn, chưa thanh toán. Không có tồn đầu, xuất dùng, đảo hoặc giao dịch khác trong tập đối chiếu.

Kết quả mong đợi:

- PCTR thực hiện được mua cho từng plant trong phạm vi hợp lệ.
- G01 được ghi đúng vai trò trách nhiệm trên chứng từ theo thiết kế.
- PO-A nhận tăng 100 cái và 5.000.000 VND tại phạm vi HN01/VN01; hóa đơn tạo phải trả 5.000.000 VND tại VN01.
- PO-B nhận tăng 80 cái và 4.000.000 VND tại phạm vi SG01/VN02; hóa đơn tạo phải trả 4.000.000 VND tại VN02.
- GR/IR của từng ca cân sau nhận hàng và hóa đơn đủ, đúng giá.
- Phải trả tổng của tập hai ca là 9.000.000 VND, nhưng vẫn phân biệt 5.000.000 thuộc VN01 và 4.000.000 thuộc VN02; chưa có thanh toán.

Một tổng công nợ 9.000.000 VND không đủ chứng minh thiết kế đúng nếu toàn bộ tiền bị ghi vào VN01. Phải kiểm tra company code, đối tác và quan hệ chứng từ của từng ca.

### 9.4. Những ca cấu trúc và trách nhiệm bổ sung

| Ca kiểm tra | Điều cần chứng minh |
|---|---|
| PCTR mua cho plant chưa được gán | Không vô tình xử lý theo một quan hệ ngoài thiết kế; ghi nhận hành vi và nguyên nhân rõ |
| Một tổ chức mua gán VN01 được dùng với SG01 thuộc VN02 | Quy tắc tổ chức được kiểm tra theo mô hình đích; không dùng G01 để “sửa” quan hệ sai |
| Tạo nhu cầu cùng vật tư tại HN01 và SG01 | Đề xuất nhóm mua và phạm vi dữ liệu đúng với từng đường tạo |
| Người dùng không có quyền sửa nhóm/tổ chức ngoài phạm vi | Kiểm soát thực tế đúng, kể cả qua kênh xử lý nằm trong phạm vi |
| Thay người phụ trách G01 | Công việc mới và chứng từ mở có người tiếp nhận; thông báo và quyền được cập nhật theo kế hoạch |
| Chuyển nhu cầu giữa G01 và G02 | Quy tắc phân công, lịch sử và tác động phê duyệt đúng thiết kế |
| Nhà cung cấp chỉ có dữ liệu mua PCTR nhưng thiếu dữ liệu FI ở một company code | Phát hiện đúng phần dữ liệu thiếu; không kết luận có dữ liệu mua là đủ toàn chuỗi |

## 10. Phân tích các lỗi thường gặp

| Hiện tượng | Nên kiểm tra trước | Không nên xử lý bằng cách |
|---|---|---|
| Không tạo được đơn cho plant | Quan hệ plant–company code, purchasing organization–plant và gán company code của tổ chức mua | Đổi purchasing group ngẫu nhiên |
| Không chọn được supplier | Dữ liệu mua đúng tổ chức, trạng thái, vai trò và ngữ cảnh ứng dụng | Tạo supplier trùng để thử |
| Không lấy được giá đã thỏa thuận | Info record/hợp đồng, tổ chức mua, plant, đơn vị, tiền tệ và hiệu lực | Kết luận mã nhóm mua quyết định mọi giá |
| Nhu cầu về sai người mua | Dữ liệu vật tư, thiết lập người dùng, quy tắc mặc định và chứng từ nguồn | Chỉ sửa danh bạ liên hệ của purchasing group |
| Người mua ngoài nhóm vẫn sửa được đơn | Quyền theo hoạt động và đối tượng được ứng dụng kiểm tra | Giả định tên nhóm tự tạo giới hạn truy cập |
| Người phê duyệt không nhận tác vụ | Điều kiện workflow, trách nhiệm, trạng thái và dữ liệu xác định | Đổi mô tả G01 thành tên người duyệt rồi chờ tự có tác vụ |
| Nhận hàng đúng nhưng công nợ sai company code | Tổ chức của đơn, nhận hàng, hóa đơn và dữ liệu kế toán supplier | Chỉ đối chiếu tổng theo purchasing organization |
| Báo cáo tồn đọng không rõ người nhận | Quy tắc dùng nhóm, chứng từ đang mở, bộ lọc và trách nhiệm thay thế | Xóa nhóm cũ khi vẫn còn giao dịch cần theo dõi |

Cần phân biệt lỗi cấu trúc, lỗi dữ liệu chủ, lỗi mặc định, lỗi quyền và thiếu trách nhiệm vận hành. Các loại này có thể cùng xuất hiện nhưng không nên dùng một thay đổi cấu hình để che phần chưa được làm rõ.

## 11. Hồ sơ bàn giao cấu trúc mua

Một hồ sơ đủ để kiểm tra nên gồm:

1. Mã, tên, mục đích và phạm vi từng purchasing organization.
2. Ma trận gán company code và plant, kèm lý do của mô hình.
3. Danh mục purchasing group, chủ trách nhiệm, người thay thế và thông tin liên hệ.
4. Quy tắc xác định nhóm trên từng đường tạo nhu cầu/chứng từ.
5. Dữ liệu supplier, vật tư, info record và hợp đồng cần có.
6. Quyền, workflow và điểm bàn giao sang kho, kế toán, CO hoặc sản xuất.
7. Các kịch bản đã chạy cùng bằng chứng tổ chức, lượng, giá trị và công nợ.
8. Cách tiếp nhận công việc khi thay đổi nhóm, người mua hoặc tổ chức mua.

Mã cấu hình không thay cho tài liệu trách nhiệm, và ma trận trách nhiệm không thay cho quan hệ gán bắt buộc của hệ thống. Cần giữ cả hai loại thông tin để giải pháp vận hành được.

## 12. Bài tập tự đối chiếu

### Đề bài

Một plant A thuộc company code C100; plant B thuộc C100; plant C thuộc C200. Purchasing organization P100 đã gán C100 và plant A. Purchasing group G01 được tạo cho nhóm nguyên liệu.

Người dùng muốn:

1. P100 mua thêm cho B.
2. P100 mua cho C vì G01 đã phụ trách cả ba plant trong sơ đồ nhân sự.
3. Chỉ thành viên G01 được sửa các đơn của nhóm.
4. Khi đổi trưởng nhóm G01, mọi chứng từ mở và tác vụ phê duyệt tự chuyển người nhận.

Hãy nêu phần cần cấu hình, phần cần quyết định lại và phần cần kiểm chứng riêng.

### Tự đối chiếu

**Yêu cầu 1:** Cần gán P100 phục vụ plant B theo mô hình mua nhiều plant trong cùng company code, đồng thời chuẩn bị dữ liệu và quyền liên quan. Gán C100 chưa tự bao phủ B.

**Yêu cầu 2:** Phân công G01 không làm quan hệ P100–C200 hợp lệ. Cần đánh giá tổ chức mua riêng cho C200 hoặc mô hình cross-company-code phù hợp, trong đó tổ chức mua không gán vào một company code và được gán các plant cần phục vụ. Phải xem tác động tới dữ liệu chủ, điều kiện, chứng từ và quyền trước khi thay đổi.

**Yêu cầu 3:** Đây là yêu cầu phân quyền cần thiết kế và thử theo các hoạt động/kênh trong phạm vi. Tạo mã G01 và ghi thành viên trong tài liệu chưa tự thực thi giới hạn.

**Yêu cầu 4:** Cần kế hoạch chuyển trách nhiệm vận hành, quy tắc workflow, người thay thế, thông báo và quyền. Không mặc định sửa tên hoặc email của purchasing group sẽ cập nhật mọi tác vụ và chứng từ đang mở.

Thiết lập purchasing organization và purchasing group đúng giúp phân biệt phạm vi mua với người phụ trách công việc. Kết quả phải được kiểm chứng tới plant nhận hàng, company code chịu công nợ và các điểm bàn giao, để trách nhiệm mua hàng nhất quán với dữ liệu và chứng từ của toàn quy trình.