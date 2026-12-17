# Phân biệt lựa chọn triển khai và edition để xác định khả năng cấu hình sẵn có

## 1. Vì sao tên hệ thống chưa đủ để chọn cách cấu hình?

Một yêu cầu như “thiết lập phê duyệt đơn mua” hoặc “thay đổi cách xác định tài khoản” chưa thể được chuyển ngay thành các bước cấu hình. Trước hết, functional cần biết hệ thống thuộc sản phẩm nào, edition nào, release nào, mô hình triển khai nào và phạm vi nghiệp vụ đã được đưa vào sử dụng.

Hai dự án cùng nói “đang dùng SAP S/4HANA” có thể có môi trường cấu hình, khả năng mở rộng và quy trình chuyển thay đổi khác nhau. Một hướng dẫn đúng trên hệ thống này có thể không áp dụng trực tiếp trên hệ thống kia. Ngược lại, không thấy một hoạt động cấu hình cũng chưa chứng minh edition không hỗ trợ: nguyên nhân có thể là phạm vi chưa được chọn, quốc gia không phù hợp, quyền chưa đủ hoặc đang tìm sai công cụ.

Trong **SAP_FUNCTIONAL**, việc phân biệt nền tảng phục vụ mục tiêu thực hành: chọn đúng cách thiết lập và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Khả năng cấu hình phải được gắn với kết quả nghiệp vụ, dữ liệu chủ, chứng từ và bút toán cần đối chiếu.

Sau bài này, người học có thể:

- Phân biệt sản phẩm, edition, cách triển khai, release và landscape.
- Giải thích khác biệt giữa Public Edition, Private Edition và SAP S/4HANA on-premise ở góc độ functional.
- Phân biệt cấu hình nghiệp vụ với dữ liệu chủ, mở rộng và phát triển bổ sung.
- Kiểm tra một yêu cầu có nằm trong khả năng của hệ thống đích hay không.
- Ghi lại kết luận khả năng đáp ứng kèm bằng chứng và giới hạn.

## 2. Tách các khái niệm dễ bị trộn lẫn

### 2.1. Sản phẩm và thế hệ giải pháp

Tên sản phẩm cho biết họ giải pháp đang được sử dụng. SAP ECC và SAP S/4HANA không phải hai edition của cùng một release. Khi nhận một hướng dẫn cũ, phải xác nhận hướng dẫn dành cho sản phẩm nào trước khi sử dụng các thuật ngữ hoặc đường dẫn cấu hình trong đó.

Ở mức làm việc, không nên ghi thông tin hệ thống chỉ là “SAP”. Một hồ sơ tối thiểu cần chỉ rõ tên kỹ thuật của sản phẩm, edition nếu có, release và phạm vi triển khai.

### 2.2. Edition

Edition là một biến thể sản phẩm có phạm vi chức năng, cách quản lý vòng đời và cách cấu hình hoặc mở rộng tương ứng. Trong bài này, các tên kỹ thuật quan trọng là **SAP S/4HANA Cloud Public Edition**, **SAP S/4HANA Cloud Private Edition** và **SAP S/4HANA on-premise**.

SAP còn dùng các tên thương mại như SAP Cloud ERP và SAP Cloud ERP Private; GROW with SAP và RISE with SAP là các gói thương mại. Khi tra tài liệu cấu hình, cần xác nhận tên kỹ thuật và edition thực tế trong hồ sơ dự án. [SAP Learning — Deployment Variants and Naming Conventions](https://learning.sap.com/courses/exploring-sap-cloud-erp/describing-the-technical-layers-and-deployment-variants-of-sap-s-4hana_b81ddd87-646f-4c28-89e0-e29815cb59d5).

Tên gọi trên tài liệu bán hàng không thay cho thông tin hệ thống đích. Nếu tài liệu chỉ nói “cloud ERP”, functional cần làm rõ edition trước khi khẳng định một chức năng hoặc công cụ cấu hình có sẵn.

### 2.3. Lựa chọn triển khai và nơi đặt hạ tầng

Lựa chọn triển khai liên quan đến cách cung cấp, quản lý và vận hành phần mềm. Nơi đặt máy chủ là một thông tin khác. Một hệ thống được lưu trữ trên hạ tầng của nhà cung cấp đám mây không vì thế tự trở thành SAP S/4HANA Cloud Public Edition.

Ví dụ, hồ sơ ghi “máy chủ đặt tại nhà cung cấp hạ tầng X” chưa cho biết người dùng phải cấu hình bằng công cụ nào. Cần hỏi tiếp sản phẩm, edition và mô hình dịch vụ, rồi xác nhận trách nhiệm vận hành theo hồ sơ của dự án.

### 2.4. Release và mức cập nhật

Release cho biết mức phần mềm đang chạy. Một chức năng được mô tả trong tài liệu của release mới chưa chắc tồn tại ở release của dự án. Ngay cả khi tên ứng dụng giống nhau, trường, điều kiện áp dụng hoặc cách xử lý có thể thay đổi.

Khi lập thiết kế, cần ghi mức phần mềm đang dùng để làm căn cứ; khi kiểm thử sau cập nhật, cần xem lại các phần có thể bị ảnh hưởng. Không sử dụng chữ “latest” như bằng chứng lâu dài trong hồ sơ thiết kế.

### 2.5. Landscape, system và tenant

**Landscape** là cách tổ chức các môi trường phục vụ xây dựng, kiểm thử và vận hành. **System** và **tenant** là các đơn vị kỹ thuật cần được hiểu theo sản phẩm cụ thể; không nên dùng hai từ này thay nhau một cách tùy ý.

Thông tin cần cho functional là: mình cấu hình ở đâu, chạy kiểm thử ở đâu, thay đổi được chuyển bằng cách nào, dữ liệu chủ cần chuẩn bị riêng ở đâu và ai được phép thực hiện từng bước.

| Câu hỏi | Loại thông tin trả lời |
|---|---|
| Đang dùng ECC hay S/4HANA? | Sản phẩm hoặc thế hệ giải pháp |
| Đang dùng Public hay Private Edition? | Edition |
| Phần mềm do ai cung cấp và vận hành theo mô hình nào? | Mô hình triển khai, dịch vụ và trách nhiệm |
| Đang chạy mức phần mềm nào? | Release và mức cập nhật |
| Có các môi trường và tenant nào? | Landscape |
| Quy trình nào đã được chọn, triển khai và cho phép sử dụng? | Phạm vi giải pháp thực tế |

## 3. So sánh ba lựa chọn từ góc độ functional

Bảng dưới đây là định hướng, không phải danh sách đầy đủ chức năng. Mọi kết luận cụ thể vẫn phải kiểm tra trên release và phạm vi của dự án.

| Lựa chọn | Định hướng cấu hình | Câu hỏi functional cần ưu tiên |
|---|---|---|
| SAP S/4HANA Cloud Public Edition | Quy trình chuẩn và các hoạt động cấu hình được sản phẩm cung cấp | Có hoạt động được hỗ trợ cho đúng yêu cầu, phạm vi và quốc gia không? |
| SAP S/4HANA Cloud Private Edition | Khả năng customizing rộng hơn; sử dụng môi trường cấu hình phù hợp của sản phẩm | Thiết lập có sẵn ở release này không, tác động tới hệ thống hiện hữu ra sao? |
| SAP S/4HANA on-premise | Khả năng customizing rộng; dự án quản lý môi trường và thay đổi theo mô hình đã thiết lập | Cấu hình, phần bổ sung và thay đổi cũ nào đang ảnh hưởng kết quả? |

SAP phân biệt khả năng customizing và phạm vi nghiệp vụ của Public Edition với các lựa chọn Private Edition và on-premise. Không nên chuyển nguyên một hướng dẫn customizing giữa các lựa chọn mà chưa xác minh. [SAP Learning — Introducing SAP S/4HANA](https://learning.sap.com/courses/exploring-logistics-projects-in-sap-s-4hana/introducing-sap-s-4hana).

### 3.1. Cách đặt câu hỏi với Public Edition

Thay vì hỏi “mở toàn bộ cây cấu hình ở đâu?”, nên hỏi:

1. Quy trình chuẩn nào đáp ứng mục tiêu?
2. Phạm vi cần thiết đã được chọn và triển khai chưa?
3. Hoạt động cấu hình nào được cung cấp cho phạm vi đó?
4. Yêu cầu còn thiếu thuộc dữ liệu, cấu hình hay mở rộng?
5. Điểm mở rộng hoặc giao diện được hỗ trợ nào có thể dùng?

Ví dụ, doanh nghiệp cần thêm thông tin phục vụ theo dõi một giao dịch. Có thể yêu cầu đã được đáp ứng bằng trường chuẩn, một thuộc tính dữ liệu, trường mở rộng được hỗ trợ hoặc một giải pháp tích hợp. Không thể kết luận ngay rằng phải sửa mã chuẩn hoặc rằng hệ thống hoàn toàn không làm được.

### 3.2. Cách đặt câu hỏi với Private Edition hoặc on-premise

Khả năng cấu hình rộng hơn vẫn cần được đánh giá theo phạm vi thực tế. Một mục trong cây cấu hình chưa chứng minh toàn bộ quy trình đã sẵn sàng vận hành. Cần kiểm tra các thành phần phụ thuộc, dữ liệu, quyền, phần bổ sung nếu có và những thay đổi đã tồn tại.

Khi tiếp nhận một hệ thống đang dùng, functional cần phân biệt hành vi chuẩn với hành vi do cấu hình riêng hoặc phát triển bổ sung. Hai hệ thống cùng edition và release vẫn có thể cho kết quả khác nhau vì lịch sử triển khai khác nhau.

## 4. Xác định đúng môi trường cấu hình

### 4.1. Public Edition và SAP Central Business Configuration

SAP Central Business Configuration, thường viết tắt là CBC, hỗ trợ xác định phạm vi, cấu trúc tổ chức và cấu hình cho Public Edition. Với landscape ba hệ thống, nội dung cấu hình được cung cấp qua CBC kết nối với hệ thống phát triển. [SAP Help — Configuration with CBC](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/e46f235a89ec40c6a1b54a712e955d41.html?locale=en-US&state=PRODUCTION&version=2608.500).

Functional cần biết dự án đang dùng workspace nào, phạm vi nào, hệ thống đích nào và giai đoạn nào. Một quyết định phạm vi có thể ảnh hưởng danh sách hoạt động cấu hình xuất hiện sau đó; không nên xem CBC chỉ như một màn hình nhập tham số độc lập.

### 4.2. Không mặc định mọi Public Edition có cùng landscape

Tài liệu SAP nêu Public Edition có thể chạy theo landscape hai hoặc ba hệ thống tùy cài đặt. Landscape ba hệ thống tách phát triển, kiểm thử và vận hành; khả năng developer extensibility liên quan đến mô hình này. [SAP Help — System Landscapes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/aa60b129af7b4ce8ae052618c8315d29.html?locale=en-US).

Vì vậy, khi một tài liệu hướng dẫn nói “thực hiện trong development tenant”, cần đối chiếu với landscape thật. Nếu dự án dùng mô hình khác, phải tìm hướng dẫn tương ứng thay vì cố suy ra một tenant tương tự.

### 4.3. Công cụ và điểm vào phụ thuộc môi trường

Trên landscape ba hệ thống của Public Edition, có thể truy cập hoạt động cấu hình qua CBC và ứng dụng Implementation Activities. Các tài liệu cho landscape khác có thể nói tới Manage Your Solution. [SAP Learning — Applying Configurations](https://learning.sap.com/courses/introducing-sourcing-and-procurement-and-organizational-structure/applying-configurations-to-sap-s-4hana-cloud-public-edition-system_afa2b171-7807-4442-86a3-15b29b184ba3).

Khi viết hướng dẫn thực hành, cần ghi rõ tiền điều kiện về landscape, môi trường và vai trò. Không dùng việc thiếu một ô ứng dụng để kết luận chắc chắn hệ thống thiếu chức năng.

Đối với Private Edition hoặc on-premise, functional thường làm việc với các hoạt động customizing trong Implementation Guide, gọi là IMG, cùng những ứng dụng phù hợp. Đường dẫn và đối tượng cụ thể phải được kiểm tra trên release dự án; không đưa một đường dẫn IMG vào hướng dẫn Public Edition chỉ vì tên nghiệp vụ tương tự.

### 4.4. Current settings khác với thay đổi cần chuyển

Không phải mọi thiết lập đều đi qua cùng một cơ chế chuyển môi trường. Public Edition có những thiết lập cần được duy trì qua ứng dụng phù hợp tại từng hệ thống; CBC không kết nối trực tiếp với mọi hệ thống trong landscape ba hệ thống. [SAP Help — Configuration Environment in a 3-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/3f4de4101fe2477d92023ffb869e2a4f.html).

Với mỗi đầu việc, hồ sơ cấu hình cần ghi: làm ở đâu, giá trị có phụ thuộc môi trường không, có được chuyển không, bằng công cụ nào và ai xác minh sau chuyển. Nếu chưa rõ, không mặc định rằng toàn bộ giá trị đã đi cùng một gói thay đổi.

## 5. Cấu hình, dữ liệu chủ và mở rộng là các loại xử lý khác nhau

| Loại xử lý | Mục đích | Ví dụ ở mức nghiệp vụ | Cách kiểm chứng |
|---|---|---|---|
| Cấu hình nghiệp vụ | Thiết lập lựa chọn và quy tắc trong khả năng sản phẩm | Quy tắc kiểm soát, cấu trúc tổ chức, tham số quy trình | Chạy ca thường và ngoại lệ theo quy tắc đã thống nhất |
| Dữ liệu chủ | Mô tả đối tượng được dùng lặp lại | Thuộc tính vật tư, đối tác, trung tâm chi phí | Kiểm tra tính đúng, quan hệ và giao dịch sử dụng dữ liệu |
| Mở rộng được hỗ trợ | Bổ sung trường, giao diện hoặc logic tại các điểm cho phép | Thêm thông tin phục vụ theo dõi hoặc kiểm tra đặc thù | Kiểm tra điểm mở rộng, dữ liệu, quyền và tác động vòng đời |
| Tích hợp | Trao đổi dữ liệu hoặc phối hợp xử lý với hệ thống khác | Nhận sự kiện kho, gửi kết quả xử lý hoặc lấy thông tin liên quan | Đối chiếu hai phía, xử lý lỗi, trùng và gửi lại |
| Phát triển bổ sung | Xây dựng chức năng còn thiếu theo phương án được duyệt | Một ứng dụng riêng phục vụ yêu cầu đã xác nhận | Kiểm thử chức năng, kỹ thuật, tích hợp và vận hành |

Ví dụ, sai đơn vị tính của một vật tư không nhất thiết cần đổi cấu hình. Một quy tắc toàn tổ chức bị thiết kế sai cũng không thể giải quyết bền vững bằng cách sửa từng bản ghi dữ liệu.

### 5.1. Public Edition vẫn có khả năng mở rộng

Key user extensibility hỗ trợ các dạng bổ sung như trường, bố cục hoặc báo cáo trong phạm vi đối tượng và điểm mở rộng được cung cấp. Không phải ứng dụng nào cũng có cùng khả năng mở rộng. [SAP Help — Key User Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/3ccb50e724b045508fea8b2cf1774b2b.html?locale=en-US).

Developer extensibility cho phép phát triển theo mô hình ABAP phục vụ đám mây trong điều kiện và phạm vi được hỗ trợ. Vì vậy, phát biểu “Public Edition không viết được mã” là kết luận sai. Cần xác định landscape, đối tượng được phát hành cho sử dụng, quyền và kịch bản cụ thể. [SAP Help — IAM for Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/d4a09b516b7d407a8494c128eaa5ead6.html).

Giải pháp mở rộng cũng có thể được tách ra ngoài lõi, thường gọi là side-by-side. Việc chọn cách nào phải cân nhắc quan hệ với dữ liệu và giao dịch lõi, khả năng hỗ trợ, vận hành và cập nhật. Phạm vi phát triển kinh điển của Private Edition hoặc on-premise không nên được xem là mẫu áp dụng nguyên vẹn cho Public Edition. [SAP Learning — Clean Core and Extensibility Tools](https://learning.sap.com/courses/exploring-sap-cloud-erp/utilizing-the-clean-core-strategy-and-extensibility-tools_e566204e-1bd6-4fa2-9c54-ed61ceaf98ae).

Functional không cần tự lập trình để đưa ra nhận định ban đầu, nhưng cần mô tả đủ yêu cầu và cùng nhóm kỹ thuật kiểm tra điểm mở rộng. “Có thể phát triển” chưa chứng minh phương án đó phù hợp hoặc đã nằm trong phạm vi dự án.

## 6. Những yếu tố quyết định khả năng cấu hình thực tế

Không nên suy khả năng từ edition bằng một bước duy nhất. Hãy xem khả năng đáp ứng là kết quả của nhiều điều kiện cần được xác nhận.

### 6.1. Phạm vi nghiệp vụ

Một danh mục sản phẩm có thể mô tả nhiều quy trình, trong khi dự án mới chọn một tập con. Cần xác nhận yêu cầu thuộc quy trình nào, biến thể nào và phạm vi nào đã được triển khai.

Ví dụ, “mua hàng” có thể gồm mua tồn kho, mua tiêu dùng hoặc dịch vụ. Việc đã chạy được một luồng mua không chứng minh mọi biến thể của mua hàng đều sẵn sàng.

### 6.2. Quốc gia, khu vực và bản địa hóa

Trong CBC, lựa chọn quốc gia hoặc khu vực ảnh hưởng các kịch bản có thể chọn. Vì vậy, phải tra khả năng trong đúng ngữ cảnh quốc gia của dự án, không chỉ tìm theo tên quy trình. [SAP Help — Defining Scope](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/3c391b7b79604a608e02d4914f6b1fbf/36afd912a1a944e2ab1b07e3de2c1ed3.html?locale=en-US).

Một số hoạt động cấu hình của Public Edition phụ thuộc quốc gia. SAP có tài liệu về trường hợp không tìm thấy một hoạt động dù scope item liên quan đã được cài đặt. Do đó, “đã có scope item” vẫn chưa đủ để kết luận mọi hoạt động liên quan phải xuất hiện. [SAP KBA 2780188 — Country-Dependent Configuration](https://userapps.support.sap.com/sap/support/knowledge/en/2780188).

Khi yêu cầu liên quan thuế, chứng từ hoặc báo cáo địa phương, functional cần xác nhận bằng tài liệu và chuyên gia phù hợp với đúng thị trường. Không suy rằng hỗ trợ một quốc gia tự động bao phủ mọi yêu cầu của doanh nghiệp tại quốc gia đó.

### 6.3. Quyền sử dụng và thành phần liên quan

Cần xác nhận khả năng sử dụng theo phạm vi sản phẩm của dự án, bao gồm các thành phần hoặc dịch vụ liên quan nếu có. Một chức năng xuất hiện trong tài liệu tổng quan không tự chứng minh đã nằm trong quyền sử dụng hoặc đã được cung cấp cho hệ thống đích.

Functional nên phối hợp đầu mối sản phẩm, kiến trúc và quản lý phạm vi để xác nhận. Kết luận cần ghi rõ căn cứ, không dựa vào việc nhìn thấy tên chức năng trong một bản trình bày.

### 6.4. Quyền truy cập

Người dùng có thể không thấy ứng dụng hoặc không mở được hoạt động do quyền. Cần kiểm tra vai trò, phạm vi tổ chức, người dùng và môi trường. Không thay đổi thiết kế giải pháp chỉ vì một tài khoản chưa được cấp quyền phù hợp.

### 6.5. Dữ liệu và điều kiện trước

Ngay cả khi cấu hình đã có, quy trình vẫn có thể thất bại vì thiếu dữ liệu chủ, quan hệ tổ chức hoặc một bước tiền điều kiện. Khả năng có sẵn của sản phẩm khác với trạng thái sẵn sàng của một giao dịch cụ thể.

### 6.6. Lịch cập nhật và vùng được phép thay đổi

Với Public Edition, SAP quản lý các đợt cập nhật và nâng cấp; một số giai đoạn có giới hạn việc chỉnh sửa cấu hình. Cần kiểm tra lịch và hướng dẫn của release để bố trí công việc. [SAP Help — Editability During Upgrades and Updates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/973ddd546cfd4f52b1a028034d2d9285.html).

Trong mọi mô hình, lịch chuyển thay đổi và kiểm thử phải phù hợp cơ chế quản lý của dự án. Một hoạt động tạm thời không sửa được chưa chắc là thiếu khả năng cấu hình.

## 7. Quy trình kiểm tra một yêu cầu cụ thể

### Bước 1: Chuẩn hóa yêu cầu

Ghi mục tiêu, người thực hiện, đối tượng tổ chức, luồng thường, ngoại lệ và tiêu chí chấp nhận. Tránh bắt đầu bằng yêu cầu công cụ như “cần một mục IMG giống hệ thống cũ” khi mục tiêu thực sự là kiểm soát một nghiệp vụ.

### Bước 2: Xác nhận hồ sơ hệ thống đích

Tối thiểu gồm tên kỹ thuật, edition, release, landscape, công cụ cấu hình đang dùng, phạm vi và quốc gia liên quan. Đánh dấu thông tin chưa được xác nhận thay vì tự điền theo kinh nghiệm.

### Bước 3: Tìm tài liệu đúng ngữ cảnh

Chọn tài liệu sản phẩm và release tương ứng. Với một hướng dẫn có sẵn, kiểm tra tiêu đề, phiên bản, phạm vi áp dụng và tiền điều kiện. Tài liệu cho Private Edition không tự trở thành tài liệu Public Edition khi giao diện trông giống nhau.

### Bước 4: Kiểm tra cách đáp ứng chuẩn

Xác định quy trình và hoạt động cấu hình được hỗ trợ, giới hạn thay đổi và các phụ thuộc. Nếu chưa thấy, kiểm tra phạm vi, quốc gia, quyền và môi trường trước khi kết luận không có.

### Bước 5: Phân loại phần còn thiếu

Phần thiếu có thể thuộc dữ liệu, quy trình, cấu hình, mở rộng hoặc tích hợp. Mỗi loại có chủ sở hữu và cách kiểm chứng khác nhau. Nếu cần phát triển, phối hợp nhóm kỹ thuật để xác nhận khả năng và giới hạn.

### Bước 6: Chứng minh bằng một tình huống nhỏ

Dùng dữ liệu đại diện để kiểm thử mục tiêu nghiệp vụ, gồm ít nhất một ca thường và một ngoại lệ quan trọng. Kiểm tra đầu ra tại các phân hệ liên quan, không chỉ trạng thái thao tác cấu hình.

### Bước 7: Ghi kết luận có điều kiện rõ ràng

Có thể sử dụng các mức kết luận:

| Kết luận | Khi phù hợp |
|---|---|
| Đáp ứng chuẩn | Có quy trình và thiết lập hỗ trợ; kiểm chứng trong phạm vi đã nêu |
| Đáp ứng sau chuẩn bị phụ thuộc | Cần hoàn tất dữ liệu, quyền hoặc phạm vi đã xác nhận có thể cung cấp |
| Đáp ứng bằng mở rộng hoặc tích hợp | Có phương án được hỗ trợ, đã đánh giá và cần phê duyệt triển khai theo phạm vi dự án |
| Cần điều chỉnh cách vận hành | Quy trình mục tiêu cần thay đổi sau khi đối chiếu với giải pháp |
| Chưa xác minh | Thiếu thông tin hoặc chưa đủ bằng chứng; có người phụ trách làm rõ |
| Không đáp ứng trong phạm vi hiện tại | Có căn cứ về giới hạn, không chỉ do chưa tìm thấy màn hình |

## 8. Ví dụ: kiểm soát hóa đơn mua hàng

### 8.1. Yêu cầu chung

Doanh nghiệp muốn kiểm soát hóa đơn có số lượng vượt phần hàng đã nhận. Mục tiêu là tránh thanh toán không đúng quy tắc; chưa xác nhận muốn ngăn lưu hóa đơn hay cho ghi nhận nhưng kiểm soát thanh toán.

Functional không nên kết luận ngay một thiết lập trên hệ thống cũ có thể được dùng nguyên vẹn. Trước hết phải tách mục tiêu kiểm soát khỏi cơ chế dự kiến.

### 8.2. Hai hồ sơ giả định

| Thông tin | Dự án A | Dự án B |
|---|---|---|
| Edition | Public Edition | Private Edition |
| Landscape | Ba hệ thống, có môi trường cấu hình theo mô hình dự án | Các môi trường xây dựng, kiểm thử và vận hành theo dự án |
| Phạm vi cần kiểm tra | Mua vật tư nhập kho và đối chiếu hóa đơn tại quốc gia được chọn | Quy trình mua hiện hữu, có một phần phát triển bổ sung |
| Điểm cần chú ý | Hoạt động được cung cấp, phạm vi, quyền và giới hạn chuẩn | Customizing hiện tại, logic bổ sung và ảnh hưởng hồi quy |

Đây là dữ kiện học tập, không phải khẳng định rằng một edition luôn có đúng kiến trúc trong bảng.

### 8.3. Cách làm của functional

Với dự án A, kiểm tra quy trình chuẩn, hoạt động cấu hình được cung cấp trong đúng phạm vi và cách xử lý ngoại lệ có sẵn. Nếu cần mở rộng, xác định điểm được hỗ trợ và phương án có phù hợp landscape hay không.

Với dự án B, kiểm tra thiết lập hiện có và logic bổ sung đang can thiệp. Không dựa riêng vào mô tả chuẩn nếu chương trình của dự án đang đổi kết quả.

Cả hai đều cần thống nhất điều kiện nghiệp vụ trước khi chọn giải pháp. Bộ kiểm thử có thể gồm hóa đơn khớp, nhận từng phần, hóa đơn vượt điều kiện, nhận bổ sung, đảo nhận hàng và người không có thẩm quyền thử giải phóng kiểm soát nếu luồng đó tồn tại.

### 8.4. Bằng chứng cần đối chiếu

- Tham chiếu đơn mua, nhận hàng và hóa đơn của đúng dòng nghiệp vụ.
- Số lượng và đơn vị tính trên từng chứng từ.
- Trạng thái kiểm soát tại bước đã thống nhất.
- Điều kiện và quyền xử lý ngoại lệ.
- Bút toán hoặc công nợ phát sinh, nếu ca kiểm thử có ghi nhận kế toán.
- Hành vi sau khi điều kiện thay đổi, như có lần nhận bổ sung.

Sự khác biệt edition quyết định cách tìm và triển khai giải pháp; tiêu chí nghiệp vụ vẫn phải đủ rõ để so sánh kết quả giữa các hệ thống.

## 9. Mẫu hồ sơ xác định khả năng cấu hình

```text
Mã yêu cầu:
Mục tiêu và phạm vi nghiệp vụ:
Tên kỹ thuật sản phẩm:
Edition:
Release hoặc mức phần mềm:
Mô hình triển khai và landscape:
Môi trường, tenant và công cụ cấu hình:
Quốc gia hoặc khu vực liên quan:
Phạm vi quy trình đã chọn hoặc triển khai:
Vai trò và quyền cần để kiểm tra:
Tài liệu áp dụng, phiên bản và ngày kiểm tra:
Hoạt động cấu hình hoặc cách đáp ứng được xác định:
Dữ liệu chủ và phụ thuộc:
Điểm mở rộng hoặc tích hợp nếu cần:
Ca kiểm chứng và bằng chứng:
Kết luận, giới hạn và nội dung còn mở:
Người xác nhận nghiệp vụ, giải pháp và phạm vi sản phẩm:
```

Hồ sơ này giúp một người khác kiểm tra lại kết luận. Một câu “edition này làm được” thiếu điều kiện sẽ khó dùng khi release, quốc gia hoặc phạm vi thay đổi.

## 10. Những suy luận thường gây sai thiết kế

| Suy luận | Vấn đề | Cách kiểm tra đúng |
|---|---|---|
| Chạy trên hạ tầng cloud nên chắc là Public Edition | Trộn nơi đặt hạ tầng với biến thể sản phẩm | Xác nhận tên kỹ thuật, edition và mô hình dịch vụ |
| Có Fiori nên chắc là Public Edition | Giao diện không đủ xác định edition | Dùng hồ sơ hệ thống và thông tin sản phẩm |
| Không thấy hoạt động cấu hình nên không hỗ trợ | Có thể thiếu phạm vi, quyền hoặc sai ngữ cảnh quốc gia | Kiểm tra các điều kiện trước khi kết luận |
| Private Edition có customizing rộng nên mọi yêu cầu đều làm được | Bỏ qua release, phụ thuộc và giới hạn thực tế | Kiểm tra chức năng và chứng minh bằng ca mẫu |
| Public Edition không thể viết mã | Bỏ qua các mô hình mở rộng được hỗ trợ | Kiểm tra landscape, điểm mở rộng và phạm vi cho phép |
| Có chức năng trong tài liệu tổng quan nên hệ thống đã được dùng | Bỏ qua phạm vi và điều kiện cung cấp | Xác nhận trên hồ sơ dự án và hệ thống đích |
| Đã đổi cấu hình ở môi trường đầu nên vận hành đã có giá trị đó | Bỏ qua cơ chế chuyển và thiết lập theo môi trường | Xác nhận sau chuyển và kiểm thử lại phù hợp |
| Tài liệu mới nhất luôn đúng với hệ thống đang chạy | Không đối chiếu release | Chọn tài liệu đúng mức phần mềm |

## 11. Bài tập tự kiểm tra

### Đề bài

Bạn nhận ba yêu cầu hỗ trợ:

**Ca A:** Hồ sơ chỉ ghi “SAP chạy trên hạ tầng cloud”. Người dùng không thấy một hoạt động cấu hình được mô tả trong tài liệu Public Edition. Chưa có thông tin edition và release.

**Ca B:** Dự án xác nhận dùng Public Edition landscape ba hệ thống. Người dùng muốn thêm một trường để theo dõi thông tin giao dịch, nhưng chưa xác định đối tượng có hỗ trợ mở rộng hay không. Có người đề nghị kết luận ngay rằng Public Edition không phát triển được.

**Ca C:** Dự án dùng Private Edition. Quy trình bán hàng đang cho kết quả khác tài liệu chuẩn. Có chương trình bổ sung trong phạm vi đó, nhưng chưa kiểm tra cấu hình, dữ liệu và mã xử lý.

Với mỗi ca, hãy nêu:

1. Thông tin hoặc bằng chứng còn thiếu.
2. Suy luận nào chưa hợp lệ.
3. Bước tiếp theo có thể làm và nhóm cần phối hợp.
4. Kết luận nào có thể ghi ngay, kết luận nào chưa đủ căn cứ.

### Gợi ý tự đối chiếu

**Ca A:** Chưa đủ dữ kiện để chọn tài liệu Public Edition hoặc kết luận thiếu khả năng cấu hình. Cần xác nhận tên kỹ thuật, edition, release, landscape, phạm vi, quốc gia và quyền. Việc chạy trên cloud chỉ cho một phần thông tin về hạ tầng hoặc dịch vụ. Kết luận phù hợp hiện tại là chưa xác minh.

**Ca B:** Có thể bắt đầu kiểm tra đối tượng nghiệp vụ, trường chuẩn và khả năng key user extensibility. Nếu cần logic phức tạp hơn, phối hợp nhóm phát triển kiểm tra mô hình và điểm mở rộng được hỗ trợ. Không thể kết luận Public Edition không phát triển được; cũng chưa thể cam kết trường cần thêm chắc chắn được hỗ trợ trên đối tượng đó.

**Ca C:** Cần tái hiện bằng dữ liệu cụ thể, kiểm tra cấu hình và thuộc tính dữ liệu, sau đó xác định chương trình bổ sung có can thiệp hay không. Phối hợp functional bán hàng, các nhóm bị ảnh hưởng và phát triển. Chưa thể quy nguyên nhân cho edition hoặc cho mã bổ sung khi chưa có bằng chứng.

## 12. Tiêu chí hoàn thành bước xác định nền tảng

Trước khi bắt tay vào cấu hình, functional nên có một mô tả hệ thống đủ cụ thể để người khác tìm đúng tài liệu và đúng môi trường. Với yêu cầu đang xử lý, cần biết cách đáp ứng dự kiến thuộc cấu hình, dữ liệu, mở rộng hay tích hợp; điều kiện nào đã xác nhận; giới hạn nào còn mở; ai chịu trách nhiệm làm rõ.

Khi đó, lựa chọn edition và triển khai trở thành thông tin phục vụ quyết định thực tế: tìm đúng hoạt động, chọn đúng phương án và kiểm chứng đúng tác động xuyên phân hệ.
