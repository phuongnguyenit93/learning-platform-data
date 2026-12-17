# Phân biệt hoạt động trong SAP Central Business Configuration với cấu hình thực hiện tại hệ thống đích

Trong SAP S/4HANA Cloud Public Edition, câu “đã cấu hình trong CBC” có thể mô tả nhiều việc khác nhau: chọn phạm vi nghiệp vụ, xác nhận cơ cấu tổ chức, triển khai nội dung hoặc mở một configuration activity để nhập giá trị trong S/4HANA. Nếu không phân biệt các việc đó, nhóm dự án dễ đánh dấu hoàn tất khi dữ liệu chưa được lưu, tìm sai nơi để sửa hoặc bỏ sót thiết lập phải duy trì riêng tại Test và Production.

SAP Central Business Configuration, gọi tắt là CBC, cung cấp điểm làm việc tập trung cho việc triển khai và quản lý cấu hình. Hệ thống đích SAP S/4HANA Cloud Public Edition là nơi nội dung được kích hoạt, các thiết lập nghiệp vụ được sử dụng và giao dịch thực tế được xử lý. Hai phần phối hợp trong cùng vòng đời, nhưng không có nghĩa mọi màn hình mở từ CBC đều lưu dữ liệu ngay trong CBC.

Đối với SAP Functional, phân biệt này phục vụ một mục tiêu cụ thể: đưa yêu cầu FI, CO, MM, SD, PP hoặc logistics tới đúng công cụ, đúng tenant và đúng phương pháp kiểm chứng. Bài học tập trung vào ranh giới công việc và bằng chứng hoàn tất; chi tiết giao diện cần đối chiếu với release, scope, quốc gia và landscape đang sử dụng.

## 1. Phân biệt ba câu hỏi trước khi thao tác

Khi nhận một yêu cầu, đừng bắt đầu chỉ bằng câu hỏi “nút nào trong CBC?”. Cần trả lời ba câu hỏi độc lập:

1. **Quyết định nào đang được đưa ra?** Chọn quy trình, thiết kế tổ chức, nhập quy tắc xử lý hay chuẩn bị dữ liệu?
2. **Thao tác thực sự chạy ở đâu?** Trong workspace CBC hay trong một activity/app của tenant S/4HANA được mở từ CBC?
3. **Giá trị sẽ tới các hệ khác bằng cách nào?** Deployment, transport cấu hình, duy trì riêng từng hệ hay một cơ chế khác?

Một màn hình có thể được mở từ danh sách CBC nhưng thực hiện thay đổi trong S/4HANA. Một thiết lập cũng có thể truy cập trực tiếp từ ứng dụng ở S/4HANA mà vẫn thuộc cấu hình cần chuyển qua landscape. Nơi bắt đầu điều hướng và cách vận chuyển nội dung là hai thuộc tính khác nhau.

| Thuộc tính | Cần ghi trong hồ sơ | Không nên suy đoán |
|---|---|---|
| Điểm mở thao tác | Workspace CBC, Implementation Activities hoặc app chuyên biệt | Mở từ CBC thì dữ liệu luôn nằm trong CBC |
| Nơi thực thi | System và tenant đang hiển thị activity | Tab mới chắc chắn là hệ mong muốn |
| Loại nội dung | Scope, tổ chức, business configuration, current settings, dữ liệu chủ… | Mọi dòng trong danh sách đều có cùng cơ chế |
| Vòng đời thay đổi | Deploy, ghi request, thao tác riêng ở đích hoặc phương pháp khác | Save ở một nơi sẽ tự đồng bộ mọi môi trường |
| Bằng chứng hoàn tất | Giá trị đã lưu, trạng thái triển khai và test phù hợp | Completed trong CBC chứng minh quy trình chạy đúng |

Trong bài học, “hệ thống đích” có hai cách dùng cần ghi rõ. Đích deployment của workspace CBC là tenant mà workspace được gán để nhận nội dung. Đích nhận transport về sau là hệ Test hoặc Production trong tuyến chuyển phù hợp. Hai đích không nhất thiết là cùng một hệ.

Ví dụ trong 3SL, không nên viết “CBC deploy sang Production” để mô tả chung mọi bước. Cần xác định CBC đang gắn với tenant của Development; nội dung đi tiếp tới Test và Production theo vòng đời chuyển cấu hình của landscape.

## 2. Những công việc thuộc lớp quản lý trung tâm của CBC

### 2.1. Workspace và deployment target

Workspace là ngữ cảnh triển khai cần nhận diện trước khi thay đổi. Tên dự án trên tài liệu không đủ: cần biết đúng workspace, mục đích evaluation hay implementation và deployment target được gán.

SAP mô tả deployment target là một tenant cụ thể của giải pháp nhận nội dung từ CBC. Vì vậy, khi chọn workspace phải kiểm tra đích thực tế thay vì chỉ dựa vào tên dễ nhớ. Tham khảo [SAP Learning: Introducing SAP Central Business Configuration](https://learning.sap.com/courses/configuring-sap-s-4hana-cloud-public-edition-manufacturing-execution/introducing-sap-central-business-configuration_a82cfd4f-8221-460f-8563-e3aad1d09e8e).

Một cấu trúc minh họa trên Starter phục vụ Fit-to-Standard không tự chứng minh cấu trúc trong implementation workspace đã sẵn sàng. Cần giữ bằng chứng của đúng ngữ cảnh triển khai. Không sao chép kết luận “đã hoạt động” từ hệ có demo data sang hệ triển khai chưa chuẩn bị dữ liệu chủ tương ứng.

Hồ sơ nên ghi tối thiểu:

- Workspace và mục đích sử dụng.
- Loại landscape, release và phiên bản nội dung nếu liên quan.
- Deployment target cùng system/tenant cụ thể.
- Người phụ trách scope, tổ chức và từng phân hệ.
- Mốc triển khai hiện tại cùng các điều kiện chưa hoàn tất.

### 2.2. Scope và lựa chọn quốc gia/khu vực

Ở lớp scope, nhóm thống nhất những quy trình và địa phương hóa cần triển khai. Đây là quyết định về phạm vi giải pháp, không phải việc tạo một đơn mua hàng hoặc đổi giá của một material.

Danh sách configuration activity được cung cấp phụ thuộc scope và quốc gia/khu vực đã chọn. Vì vậy, việc không thấy activity có thể liên quan phạm vi triển khai, không chỉ quyền người dùng. SAP giải thích mối liên hệ này tại [Defining Product-Specific Configuration Values and Transporting Business Configuration](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Khi thiếu activity, kiểm tra yêu cầu nghiệp vụ có thuộc scope và localization đang dùng hay không. Không thêm scope tùy ý chỉ để làm xuất hiện một màn hình; cần đánh giá các điều kiện và nội dung phát sinh. Nếu yêu cầu thực chất là tạo dữ liệu chủ hoặc dùng một app nghiệp vụ, mở rộng scope có thể không giải quyết đúng vấn đề.

### 2.3. Các lựa chọn tài chính nền và cơ cấu tổ chức

CBC có các hoạt động đặt nền cho triển khai. Chẳng hạn, Specify Primary Finance Settings liên quan lựa chọn fiscal year variant và group currency. SAP cảnh báo đây là quyết định một lần, không đổi sau khi lưu; phải đọc quy tắc chi tiết, gồm các khả năng cấu hình được hỗ trợ, trước khi xác nhận. Xem [SAP Help: Specifying Primary Finance Settings](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/27a01436bfd244da8ce29b567813994d.html).

Không đồng nhất hoạt động này với mọi thiết lập tài chính. Việc mở kỳ, cấu hình một quy tắc chi tiết hoặc tạo dữ liệu kế toán có thể thuộc cơ chế khác. Cần nhận diện từng đối tượng; không chuyển kết luận “một lần” của primary finance settings sang mọi trường tiền tệ hoặc mọi thông số FI.

Với tổ chức, CBC hỗ trợ mô hình hóa các đơn vị và quan hệ theo scope. Nhóm Functional cần đối chiếu cấu trúc với cách mua hàng, bán hàng, sản xuất, quản lý tồn kho và ghi nhận tài chính dự kiến. Một sơ đồ tổ chức đẹp nhưng gán sai quan hệ không đủ để vận hành quy trình.

SAP nêu các đơn vị chưa xác nhận còn ở trạng thái staging; đơn vị đã xác nhận không thể xóa theo thao tác thông thường được mô tả. Phải xem xét kỹ trước khi Confirm. Tham khảo [Selecting Finance Settings, Building the Organizational Structure, and Configuring the Standard Order Type](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/selecting-finance-settings-building-the-organizational-structure-and-configuring-the-standard-order-type_f0e8fca7-b322-4840-ae5f-44421a00dbb7).

### 2.4. Deployment không thay thế toàn bộ cấu hình chi tiết

Sau khi xác nhận các lựa chọn cần thiết, nội dung được triển khai và kích hoạt theo workflow. Kết quả cần được theo dõi ở đúng deployment target. Xác nhận một hoạt động trong workspace và hoàn tất xử lý kỹ thuật tại đích là các mốc cần phân biệt.

CBC còn có những khả năng cấu hình qua template theo chức năng/release được hỗ trợ, chẳng hạn tạo biến thể sales document type dựa trên mẫu. Vì vậy, không dùng quy tắc tuyệt đối “CBC chỉ chọn scope, không bao giờ tạo nội dung cấu hình”. Khả năng này được minh họa trong [SAP Learning về Configure Standard Order Type](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/selecting-finance-settings-building-the-organizational-structure-and-configuring-the-standard-order-type_f0e8fca7-b322-4840-ae5f-44421a00dbb7).

Điểm thực hành là đọc đúng hoạt động: giá trị được tạo qua CBC/template, giá trị chi tiết phải nhập trong S/4HANA và các bước tiếp theo có thể cùng tồn tại trong một yêu cầu. Không phân loại chỉ dựa vào việc màn hình trông giống giao diện cấu hình quen thuộc.

## 3. Configuration activity chạy tại S/4HANA đích

Trong giai đoạn Product-Specific Configuration, CBC cung cấp danh sách activity và điều hướng tới công việc phù hợp. Khi mở activity, người dùng có thể được đưa tới màn hình cấu hình trong hệ S/4HANA đích, nơi thực hiện và lưu giá trị. Quyền tại đích vẫn cần được cấp. SAP trình bày luồng này tại [Introducing SAP Central Business Configuration: Product-Specific Configuration](https://learning.sap.com/courses/sap-s-4hana-cloud-public-edition-asset-management-configuration/introducing-sap-central-business-configuration_e6a66dd4-32aa-4272-9b05-ac37766782bd).

Để xử lý một activity, Functional cần biết tên và ID, phạm vi tổ chức, tổ hợp khóa, giá trị được yêu cầu cùng trợ giúp của activity. Không áp đường dẫn SPRO hoặc transaction ECC như một quyền truy cập mặc định cho Public Edition.

Quy trình thao tác nên gồm:

1. Tìm activity theo tên hoặc ID đã được đối chiếu với tài liệu yêu cầu.
2. Mở tài liệu trợ giúp để hiểu phạm vi, điều kiện và hạn chế.
3. Kiểm tra tenant đang mở có đúng với workspace và mục tiêu công việc.
4. Đọc giá trị hiện tại trước khi thay đổi.
5. Nhập đúng khóa và giá trị, xem các thông báo kiểm tra.
6. Save trong chính activity; xử lý yêu cầu ghi nhận thay đổi theo cơ chế thực tế.
7. Mở lại đúng khóa để đọc đối chiếu.
8. Cập nhật tiến độ trong hồ sơ/CBC bằng kết quả đã xác minh.

Bước 6 quan trọng vì đóng tab hoặc đánh dấu activity xong không thay cho Save. Bước 7 giúp phát hiện nhập sai phạm vi, giá trị chưa lưu hoặc thông báo lỗi bị bỏ qua.

Không phải hoạt động nào cũng yêu cầu sửa giá trị chuẩn. Nếu thiết lập được cung cấp phù hợp yêu cầu, kết luận có thể là “đã xem, dùng giá trị chuẩn, không phát sinh thay đổi”. Ghi rõ cơ sở và cách kiểm chứng; không tạo thay đổi giả để có một dấu vết “đã làm”.

Các nhãn Mandatory, Recommended hoặc Optional giúp quản lý công việc, nhưng vẫn phải xét yêu cầu cụ thể. Optional không có nghĩa có thể bỏ qua một thiết lập mà quy trình khách hàng thực sự cần. Recommended cũng không đồng nghĩa phải sửa mọi giá trị chuẩn.

## 4. Current settings, manual rework và dữ liệu nghiệp vụ là các nhóm khác nhau

### 4.1. Current settings được duy trì riêng theo hệ

Trong 3SL, cấu hình thông thường được làm ở Development rồi chuyển tới hệ khác; ở Test và Production, phần đó thường chỉ đọc. Một số thiết lập đặc thù tenant hoặc cần cập nhật thường xuyên là current settings. Có thể truy cập qua Implementation Activities hoặc app chuyên biệt được hỗ trợ. Xem [SAP Help: Configuration Environment in a 3-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6979f136cfdc43598247b086991fc443/3f4de4101fe2477d92023ffb869e2a4f.html?locale=en-US).

SAP KBA mô tả local settings không được chuyển qua transport và gợi ý bộ lọc “Editable in all Systems” trong Implementation Activities để nhận diện. Cần duy trì chúng ở các tenant liên quan theo tài liệu. Xem [SAP KBA 3290703: Customizing not captured into TR](https://userapps.support.sap.com/sap/support/knowledge/en/3290703).

Không thấy cửa sổ chọn request chưa đủ để kết luận đó là current setting. Phải xác minh phân loại của activity. Ngược lại, nếu đã được xác nhận là local setting, việc cứ tìm nó trong request hoặc import lại cấu hình sẽ không thay thế bước duy trì riêng.

“Editable in all Systems” mô tả khả năng của activity, không cấp quyền cho mọi người dùng và không cho phép sửa Production tùy ý. Cần đúng vai trò, đối tượng, giá trị và quy trình vận hành của môi trường đó.

### 4.2. Manual rework là bước sau chuyển cần theo dõi

Có thể có các hoạt động phải thực hiện tại hệ đích sau import. SAP chỉ rõ sự tồn tại của manual rework trong tài liệu [Configuration Environment in a 3-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6979f136cfdc43598247b086991fc443/3f4de4101fe2477d92023ffb869e2a4f.html?locale=en-US).

Không dùng manual rework làm tên gọi chung cho mọi việc còn thiếu. Cần ghi activity nào yêu cầu, làm lúc nào, tại tenant nào, có điều kiện trước gì và ai đọc lại. Một bước thủ công đã có trong hướng dẫn là phần của kế hoạch triển khai, không phải sai sót để xử lý sau khi người dùng báo lỗi.

### 4.3. Tạo dữ liệu chủ không phải hoàn tất cấu hình

Material/product, business partner, cost center hoặc các đối tượng dữ liệu cần cho test có quy trình quản lý riêng theo loại đối tượng. Không mặc định CBC deployment sẽ mang toàn bộ dữ liệu của Starter hoặc Development tới Test.

| Ví dụ yêu cầu | Câu hỏi để phân loại | Bằng chứng phù hợp |
|---|---|---|
| Bổ sung plant trong mô hình tổ chức | Đơn vị được tạo và gán theo workflow nào? | Cấu trúc đã xác nhận, deployment/kích hoạt và đọc lại |
| Điều chỉnh quy tắc xác định tài khoản | Activity nào được hỗ trợ, khóa nào áp dụng? | Giá trị lưu tại tenant cấu hình và tại đích nhận |
| Tạo product cho plant | Đây là dữ liệu chủ hay định nghĩa tổ chức? | Product đã mở rộng đúng phạm vi |
| Tạo cost center | Đối tượng có hiệu lực ở ngày nào, thuộc phạm vi nào? | Dữ liệu CO cùng ngày hiệu lực |
| Duy trì một current setting | Activity có được xác nhận là local không? | Giá trị riêng tại từng hệ cần sử dụng |
| Thiết lập endpoint tích hợp | Công cụ nào quản lý kết nối và thông tin xác thực? | Kết nối đúng môi trường và test tích hợp |
| Thêm custom field | Đây là key-user extension hay business configuration? | Item extension và cơ chế chuyển riêng phù hợp |

Không khẳng định mọi G/L account hoặc mọi number range đều có cùng cách xử lý. Với từng phần dữ liệu của đối tượng, xác định cơ chế được hỗ trợ, phạm vi tổ chức và yêu cầu tại đích. Câu “tất cả ở CBC” hoặc “tất cả làm tay tại Production” đều quá rộng.

## 5. Landscape quyết định nơi thực hiện

Một hướng dẫn thao tác phải nêu đang nói tới 2SL hay 3SL, và môi trường cấu hình nào. Tên Public Edition một mình chưa đủ để xác định tuyến làm việc.

| Khía cạnh | 2SL dùng CBC | 3SL dùng CBC |
|---|---|---|
| Hệ thống chính | Quality và Production | Development, Test và Production |
| Nơi cấu hình thông thường | Quality theo vòng đời của setup | Development theo tenant và loại nội dung |
| Liên hệ CBC với hệ vận hành | Có kết nối phục vụ các hoạt động tương ứng ở Quality/Production | CBC gắn với Development; không trực tiếp nối Test/Production để cấu hình thông thường |
| Current settings ở Production | Theo hoạt động/current settings của setup 2SL | Truy cập tại Production bằng app được hỗ trợ |
| Kiểm thử | Tại môi trường kiểm thử theo thiết kế 2SL | Test là hệ riêng để kiểm chứng nội dung đã chuyển |

SAP phân biệt các mô hình và lưu ý 2SL còn có những cài đặt dựa trên Manage Your Solution. Không áp workflow CBC cho một hệ chưa dùng CBC. Tham khảo [Choosing the System Landscape Type](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/choosing-the-system-landscape-type_b60e440b-5e23-400e-9b73-0840ae21a977).

Trong CBC, 2SL và 3SL cũng không có mọi phase giống nhau. Tài liệu SAP mô tả 2SL có Production System Settings, còn 3SL duy trì workspace ở Product-Specific Configuration theo workflow tương ứng. Không tìm một phase 2SL như điều kiện bắt buộc của 3SL. Xem [SAP Help: SAP Central Business Configuration — Process Flow](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/5acc842d42f24657894779063d4c5360.html?locale=en-US).

Để tránh nhầm, trên tài liệu test ghi đầy đủ “Test tenant của 3SL”, thay vì chỉ “hệ Q”. Trên hồ sơ cấu hình ghi đúng deployment target của workspace. Không đổi tenant bằng một giả định từ tên hiển thị.

## 6. Không đồng nhất Completed, Save, Deploy và kiểm thử

Một trong những lỗi phổ biến là dùng trạng thái quản lý công việc làm bằng chứng kỹ thuật. SAP nêu rõ: phải Save trong activity để thực hiện cấu hình; đánh dấu Completed trong CBC không bảo đảm cấu hình đã được thực hiện trong S/4HANA. Xem [SAP CBC User Guide: Performing Configuration Activities and Calling Up Setup Instructions](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=85).

Cần dùng các mốc bằng chứng riêng:

| Mốc | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Activity xuất hiện | Có điểm truy cập phù hợp trong ngữ cảnh hiện tại | Người dùng có quyền sửa hoặc giá trị đã nhập |
| Completed trong CBC | Nhóm đã cập nhật tiến độ activity | Save thành công, giá trị đúng hoặc quy trình chạy được |
| Save thành công tại tenant nguồn | Giá trị đã được lưu ở nơi thao tác | Hệ Test/Production có cùng giá trị |
| Deployment/kích hoạt hoàn tất | Nội dung của bước đó đã được xử lý tại đích được ghi nhận | Mọi fine-tuning, current setting và dữ liệu đã đủ |
| Import cấu hình hoàn tất | Gói được xử lý tại đích nhận theo log | Hành vi nghiệp vụ và bút toán đã đúng |
| Đọc lại giá trị tại Test | Đúng giá trị ở đúng khóa đã kiểm tra | Mọi điều kiện đầu vào và nhánh quy trình đều được kiểm chứng |
| Test nghiệp vụ đạt | Ca cụ thể tạo đúng kết quả mong đợi | Các ca khác hoặc hệ khác tự động đạt |

Nếu một hoạt động có nhiều khóa, test một khóa không đại diện cho toàn bộ nội dung. Cần xác định phạm vi đã xác nhận để không báo cáo quá mức.

Cách ghi tiến độ nên cụ thể: “đã lưu quy tắc tại customizing tenant Development; đã đọc lại; chưa có bằng chứng tại Test”, hoặc “activity CBC Completed, nhưng thiếu xác nhận Save, cần kiểm tra lại”. Những câu này giúp nhóm tiếp nhận xử lý đúng lớp còn thiếu.

## 7. Quyền CBC và quyền tại hệ đích cần được kiểm tra riêng

Truy cập được workspace không có nghĩa mở và sửa được mọi activity ở S/4HANA. CBC có các vai trò cùng phạm vi workspace; hệ đích có quyền đối với configuration activity thông qua business role/catalog phù hợp.

SAP cung cấp ma trận quyền của các vai trò CBC, chẳng hạn Project Manager và Key User có khả năng khác nhau với hoạt động triển khai. Xem [Standard Roles and Authorizations for Business Configuration](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/2c6051e1ad32425c981dae29b8cf598d.html).

Quyền mở activity tại S/4HANA gắn với business catalog tương ứng trong business role, như mô tả tại [Configuration with SAP Central Business Configuration — 3-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/e46f235a89ec40c6a1b54a712e955d41.html?locale=en-US&state=PRODUCTION&version=2608.500).

Khi một người nhìn thấy activity nhưng không thao tác được, kiểm tra:

1. Đúng user và đúng tenant sau khi điều hướng chưa?
2. Workspace có đúng phạm vi người đó được làm không?
3. Quyền ở CBC cho phép hành động dự kiến không?
4. Hệ đích có business role/catalog và phạm vi quyền phù hợp không?
5. Activity ở tenant đó có được sửa không, hay chỉ đọc theo thiết kế?
6. Có khóa do phase, trạng thái hệ hoặc lịch cập nhật không?

Không cấp quyền rộng chỉ để loại bỏ một thông báo mà chưa hiểu nguyên nhân. Việc activity chỉ đọc ở Production có thể là hành vi đúng của cấu hình được vận chuyển. Ngược lại, một current setting được phép sửa vẫn cần đúng quyền người thực hiện.

Hồ sơ lỗi cần tên/ID activity, user, system/tenant, thao tác, thời điểm và thông báo đầy đủ. Gửi riêng câu “CBC không cho sửa” khiến đội Security khó phân biệt lỗi ở workspace, điều hướng hay quyền S/4HANA.

## 8. Cây quyết định để đưa yêu cầu tới đúng nơi

Có thể áp dụng chuỗi quyết định sau cho mỗi hạng mục:

**Bước 1 — Xác định mục tiêu.** Nếu cần thêm quy trình, quốc gia hoặc thay đổi phạm vi, kiểm tra workflow scope ở CBC. Nếu cần tổ chức mới, kiểm tra hoạt động tổ chức và quan hệ trong CBC theo cơ chế hỗ trợ. Nếu chỉ cần giá trị chi tiết, tìm đúng configuration activity; không mở rộng scope khi chưa có lý do.

**Bước 2 — Xác định bản chất đối tượng.** Hạng mục là business configuration, dữ liệu chủ, giao dịch, extension hay thiết lập tích hợp? Một yêu cầu nghiệp vụ có thể phân rã thành nhiều nhóm; không buộc tất cả vào một màn hình.

**Bước 3 — Xác định nơi ghi nhận.** Activity mở từ CBC chạy ở tenant nào? Có Save và ghi nhận thay đổi bằng cơ chế nào? Nếu thay đổi ở đúng nguồn, lập kế hoạch chuyển tới Test/Production. Nếu tài liệu xác nhận current setting, lập việc thực hiện riêng theo môi trường.

**Bước 4 — Kiểm tra điều kiện.** Scope, địa phương hóa, tổ chức, quyền, phase và dữ liệu nền có đủ không? Nếu thiếu, xử lý đúng điều kiện thay vì sửa trực tiếp hệ đích chỉ đọc.

**Bước 5 — Định nghĩa bằng chứng.** Với hạng mục CBC, cần trạng thái triển khai/kích hoạt phù hợp. Với activity, cần giá trị đọc lại. Với current setting, cần xác nhận từng hệ. Với toàn bộ yêu cầu, cần test chứng từ/bút toán hoặc kết quả vận hành tương ứng.

Mẫu phân rã có thể dùng:

| Hạng mục | Nơi điều phối | Nơi thực hiện | Cách đến hệ sau | Bằng chứng |
|---|---|---|---|---|
| A: phạm vi/tổ chức | CBC | Activity CBC được hỗ trợ | Deployment và vòng đời nội dung | Trạng thái cùng cấu trúc ở đích |
| B: quy tắc chi tiết | CBC hoặc danh sách activity phù hợp | Tenant cấu hình S/4HANA | Theo transport của đối tượng | Khóa/giá trị nguồn và đích |
| C: current setting | Kế hoạch triển khai | Từng tenant cần thiết | Duy trì riêng | Readback từng hệ |
| D: dữ liệu chủ | Kế hoạch dữ liệu | App/công cụ dữ liệu được hỗ trợ | Quy trình của dữ liệu | Mã, phạm vi, hiệu lực |
| E: test | Kế hoạch kiểm thử | Test tenant | Không phải bước chuyển cấu hình | Chứng từ và đối chiếu |

Các chữ A–E là nhãn hồ sơ nội bộ, không phải mã activity của SAP.

## 9. Ví dụ: mở luồng bán hàng từ plant mới

### 9.1. Bối cảnh và giới hạn

Doanh nghiệp đang dùng Public Edition 3SL. Quốc gia và quy trình bán hàng cần thiết đã thuộc scope. Nhóm bổ sung plant P410 theo mô hình tổ chức được hỗ trợ để bán hàng từ địa điểm mới; sales organization và company code liên quan đã có. Các mã chỉ minh họa.

Trong thiết kế, quy tắc nghiệp vụ chi tiết cho plant mới phải được đối chiếu với activity có sẵn trong release. Dữ liệu product, khách hàng, giá bán và số dư tồn kho thử được chuẩn bị riêng ở Test. Bài tập không giả định chúng được tạo tự động khi deploy plant.

Ca tính toán đơn giản: tại Test có 10 đơn vị product M410, giá trị 200.000 VND/đơn vị, tổng tồn đầu 2.000.000 VND. Bán và giao 3 đơn vị với giá 300.000 VND/đơn vị. Bỏ qua thuế, ngoại tệ, phụ phí, chiết khấu và các chênh lệch để tập trung vào ranh giới cấu hình.

### 9.2. Phân công theo lớp công việc

| Việc cần làm | Lớp xử lý | Bằng chứng mong đợi |
|---|---|---|
| Xác nhận scope hiện tại đáp ứng luồng | CBC | Scope được đối chiếu, không thêm quy trình không cần thiết |
| Tạo/xác nhận plant và quan hệ cần thiết | Tổ chức trong CBC theo workflow | Đúng P410, đúng quan hệ, triển khai/kích hoạt hợp lệ |
| Kiểm tra các quy tắc chi tiết của luồng mới | Configuration activities tại S/4HANA | Đúng activity, khóa tổ chức và giá trị lưu |
| Chuẩn bị các thiết lập local thực sự được yêu cầu | Từng hệ liên quan | Danh sách current settings có căn cứ và readback |
| Chuẩn bị M410, khách hàng, giá và tồn test | Quy trình dữ liệu chủ/giao dịch | Dữ liệu sẵn sàng ở Test |
| Chạy đơn bán, giao hàng, xuất kho, billing | Test tenant | Chứng từ liên kết và kết quả FI phù hợp |

Trong 3SL, mở activity từ CBC để fine-tune không có nghĩa đang sửa Test. Nhóm phải kiểm tra tenant nguồn và quy trình chuyển nội dung. Ở Test, cần đọc lại giá trị nhận được thay vì chỉ xem trạng thái CBC.

Đối với current settings, nhóm không tự liệt kê mọi thiết lập thành local. Chỉ đưa vào kế hoạch những activity có phân loại phù hợp theo tài liệu/tenant. Nếu không có local setting cần cho ca, ghi rõ “không phát sinh theo phạm vi đã xác nhận”; không tạo bước thủ công giả.

### 9.3. Bằng chứng nghiệp vụ của ca bán hàng

Với các giả định trên, kết quả đối chiếu là:

| Điểm kiểm tra | Kết quả dự kiến |
|---|---|
| Sales order | 3 đơn vị, plant P410 đúng theo thiết kế và giá 300.000 VND/đơn vị |
| Giao hàng/xuất kho | Xuất đúng 3 đơn vị từ phạm vi tồn kho dự kiến |
| Giá trị xuất kho | 3 × 200.000 = 600.000 VND |
| Billing và công nợ, không thuế | 3 × 300.000 = 900.000 VND |
| Tồn cuối | 7 đơn vị, giá trị 1.400.000 VND |
| Kế toán | Đối chiếu chi phí giá vốn/tồn kho và công nợ/doanh thu theo thiết kế |
| Đơn vị báo cáo | Company code và các đối tượng báo cáo liên quan đúng dữ liệu/quy tắc |

Bảng không khẳng định một tài khoản G/L cụ thể hoặc mọi cơ chế định giá đều hoạt động như giả định. Người test phải đối chiếu thiết kế tài khoản và phương pháp định giá của chính ca. Nếu có CO/profit center trong phạm vi, kiểm tra đối tượng thực sự ghi nhận, không suy từ việc plant đã có trong CBC.

Một đơn bán tạo được chưa đủ chứng minh đã hoàn tất luồng. Nếu billing lỗi xác định tài khoản, plant đã kích hoạt không phải bằng chứng cấu hình FI–SD đúng. Nếu không tìm thấy tồn, có thể là thiếu dữ liệu thử hoặc sai phạm vi tồn, không nhất thiết lỗi deployment.

### 9.4. Một current setting không được chứng minh bằng ca khác

SAP Learning liệt kê Maintain Default Profit Center trong nhóm ví dụ current settings. Khi hạng mục này thuộc phạm vi dự án, phải xác nhận đúng activity/release và thực hiện riêng tại hệ cần dùng. Tham khảo [Defining Product-Specific Configuration Values and Transporting Business Configuration — Current Settings](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Nếu ca bán M410 lấy profit center trực tiếp từ dữ liệu product, ca đó không chứng minh cơ chế default profit center đã được gọi. Cần readback thiết lập local và một ca có điều kiện thực sự sử dụng nó, nếu đó là yêu cầu nghiệm thu. Đây là lý do test phải gắn với quy tắc được kích hoạt, không chỉ gắn với tên phân hệ.

Không dùng giá trị giả hoặc xóa dữ liệu bắt buộc trong Production để tạo nhánh test. Thiết kế dữ liệu thử và phạm vi thao tác tại môi trường phù hợp trước khi thực hiện.

## 10. Chẩn đoán sai lệch theo đúng lớp

Khi có vấn đề, đi từ bằng chứng cụ thể tới nguyên nhân. Không sửa scope, quyền hoặc cấu hình kế toán cùng lúc chỉ để thử, vì sẽ mất khả năng xác định thay đổi nào giải quyết vấn đề.

| Hiện tượng | Kiểm tra trước | Hướng phối hợp |
|---|---|---|
| Không tìm thấy activity trong CBC | Scope, quốc gia, tên/ID, phase, bộ lọc | Lead cấu hình và chủ quy trình |
| Activity có nhưng mở sang sai tenant | Workspace và deployment target, ngữ cảnh đăng nhập | Quản trị workspace/nền tảng |
| CBC mở được nhưng activity báo thiếu quyền | Business role/catalog tại S/4HANA | Security và Functional |
| Activity chỉ đọc ở Test/Production | Phân loại transported configuration hay current setting | Functional và quản lý cấu hình |
| Completed nhưng không có giá trị | Save thực tế, đúng khóa, đúng tenant | Người thực hiện activity |
| Development đúng, Test khác | Gói/phiên bản đã chuyển và readback tại Test | Quản lý transport và chủ đối tượng |
| Local setting không xuất hiện trong request | Phân loại current setting có đúng không | Chủ activity và người vận hành đích |
| Chứng từ lỗi dữ liệu | Product/BP, phạm vi tổ chức, hiệu lực, kỳ | Data owner và Functional |
| Chứng từ chạy nhưng hạch toán sai | Quy tắc thực tế được chọn, dữ liệu và tài khoản | FI/CO cùng MM/SD/PP liên quan |

Ví dụ, một activity được mở nhưng không Save do lỗi kiểm tra, sau đó người dùng đổi CBC thành Completed. Đây là thiếu bằng chứng thực hiện, không phải lỗi transport. Cần quay lại đúng activity, sửa điều kiện và đọc lại giá trị sau Save.

Ví dụ khác, giá trị đúng ở Development nhưng không có tại Test. Trước hết xác nhận nó thuộc cấu hình được chuyển hay local setting. Với cấu hình được chuyển, kiểm tra trạng thái gói và phiên bản; với local setting, kiểm tra bước duy trì Test. Hai hướng xử lý khác nhau dù biểu hiện đều là “Test thiếu giá trị”.

Nếu workspace bị khóa trong thời gian cập nhật, phải đối chiếu lịch và thông báo của hệ. SAP mô tả khả năng chỉnh sửa có khác nhau giữa CBC và các hoạt động tại S/4HANA trong update/upgrade; không suy từ một màn hình còn mở được rằng mọi thao tác đều được phép. Xem [SAP Help: Editability During Upgrades and Updates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/973ddd546cfd4f52b1a028034d2d9285.html).

## 11. Cách phối hợp giữa FI, CO, MM, SD, PP và logistics

Một thay đổi thường đi qua nhiều lớp. Bổ sung plant không chỉ là trách nhiệm của người vẽ tổ chức; FI cần xác nhận tác động kế toán, MM cần dữ liệu và quy tắc mua/nhận hàng, SD cần luồng bán/giao/billing, PP cần điều kiện sản xuất nếu thuộc scope, logistics cần tồn kho và luồng hàng phù hợp.

Tuy nhiên, không vì nhiều nhóm tham gia mà mọi nhóm đều sửa cùng một activity. Phân công theo đối tượng và bằng chứng giúp tránh thay đổi trùng hoặc bỏ sót.

| Vai trò | Điều cần xác nhận |
|---|---|
| Lead CBC/scope | Workspace, scope, tổ chức, deployment target và mốc triển khai |
| Chuyên viên phân hệ | Activity đúng, khóa/giá trị, tác động tới quy trình |
| FI/CO | Tài khoản, đơn vị ghi nhận, đối tượng chi phí/báo cáo và đối chiếu |
| Data owner | Dữ liệu chủ đúng phạm vi, ngày hiệu lực và chất lượng |
| Security owner | Quyền ở CBC và hệ S/4HANA phù hợp với nhiệm vụ |
| Quản lý chuyển cấu hình | Phiên bản nội dung, đích nhận và phụ thuộc |
| Test owner/chủ quy trình | Kịch bản kích hoạt đúng quy tắc và bằng chứng nghiệm thu |

Một hồ sơ hạng mục nên cho người khác đọc được: “activity nào, thực hiện ở đâu, giá trị gì, đã Save chưa, đã tới Test chưa, current settings nào làm riêng, dữ liệu nào cần trước test và ai xác nhận”.

Không dùng “CBC đã xanh hết” làm trạng thái chung của FI, CO và logistics. Tiến độ hoạt động trung tâm hữu ích cho điều phối; kết quả chứng từ và đối chiếu mới xác nhận hành vi của ca đã kiểm tra.

## 12. Mẫu hồ sơ thao tác có thể bàn giao

Mẫu sau là nhãn nội bộ, không phải cấu trúc bắt buộc của SAP:

    REQUIREMENT: REQ-041 — Bán hàng từ plant P410
    LANDSCAPE: Public Edition, 3SL, release thực tế được ghi rõ
    CBC_WORKSPACE: workspace triển khai được chỉ định
    DEPLOYMENT_TARGET: system/tenant thực tế, xác minh trước thao tác
    CBC_WORK: scope đã đối chiếu; tổ chức và quan hệ P410
    TARGET_ACTIVITY: tên + ID activity theo release
    EXECUTION_TENANT: tenant cấu hình nguồn
    CONFIG_KEYS: khóa tổ chức và khóa quy tắc thực tế
    VALUES: trước/sau hoặc dùng chuẩn không thay đổi
    SAVE_EVIDENCE: thông báo lưu + readback
    MOVEMENT: ID gói/phiên bản nếu thuộc cấu hình được chuyển
    LOCAL_SETTINGS: activity có căn cứ + người làm riêng từng hệ
    DATA: product, BP, giá, tồn và điều kiện khác của ca
    TEST_TARGET: Test system/tenant
    TEST_EVIDENCE: đơn bán, giao hàng, xuất kho, billing, FI
    STATUS: mốc đã xác nhận và điều kiện còn thiếu

Nếu chưa biết activity ID, ghi “chưa xác định” và giải quyết trước khi thao tác; không bịa một SSCUI ID từ activity gần giống. Nếu không phát sinh transport vì đây là local setting, ghi rõ căn cứ thay vì để trống không giải thích.

Khi phạm vi hoặc release thay đổi, rà lại hồ sơ hạng mục bị ảnh hưởng. Không tiếp tục dùng ảnh chụp cũ làm bằng chứng cho một tenant hoặc phiên bản nội dung mới.

## 13. Bài tập thực hành

### Đề bài

Một nhóm đang triển khai Public Edition 3SL. Workspace CBC được gán tới customizing tenant của Development. Quy trình mua hàng cần dùng đã thuộc scope. Nhóm bổ sung plant P520 và cần một quy tắc cấu hình chi tiết cho luồng nhập kho.

Có các dữ kiện:

- Đơn vị P520 đã được xác nhận và bước deployment được báo hoàn tất.
- Chuyên viên MM mở activity từ CBC, nhập giá trị nhưng nhận thông báo lỗi khi Save.
- Người đó vẫn đổi activity thành Completed trong CBC.
- Tại Test, quy tắc chưa có giá trị mới.
- Product thử chưa được mở rộng cho P520.
- Một hạng mục local đã được tài liệu release xác nhận là current setting, nhưng nhóm chỉ duy trì ở Development.
- Người dùng test không mở được activity và đề nghị cấp quyền Project Manager CBC.
- Nhóm muốn sửa trực tiếp mọi giá trị còn thiếu tại Test để chạy nhanh.

Hãy trả lời:

1. Từng dữ kiện thuộc lớp CBC, cấu hình tại S/4HANA, dữ liệu hay quyền nào?
2. Những mốc nào đã có bằng chứng, mốc nào chưa?
3. Vì sao Completed không đủ xác nhận quy tắc chi tiết?
4. Tách cách xử lý cấu hình được chuyển với current setting.
5. Xác định thông tin cần thu thập trước khi xử lý quyền người dùng.
6. Lập thứ tự xử lý để chạy test nhập kho và đối chiếu MM–FI.

Bài bổ sung độc lập: trên một dự án 2SL dùng CBC, người mới đọc hướng dẫn 3SL và kết luận CBC không bao giờ hỗ trợ current settings của Production. Hãy giải thích điều cần sửa trong kết luận, đồng thời nêu thông tin phải xác nhận trước khi thao tác.

### Gợi ý tự đối chiếu

P520 và trạng thái deployment thuộc chuỗi scope/tổ chức–triển khai. Activity MM chạy tại S/4HANA là công việc chi tiết riêng; Save lỗi nghĩa chưa có bằng chứng giá trị đã lưu. Completed chỉ cập nhật tiến độ. Product là dữ liệu chủ, không được thay bằng việc deploy lại plant.

Chưa có căn cứ để kết luận thiếu quy tắc ở Test là lỗi import, vì nguồn còn Save lỗi. Trước hết xử lý lỗi activity tại đúng tenant nguồn, Save và đọc lại. Sau đó xác định cơ chế ghi nhận/chuyển và xác nhận giá trị tại Test.

Current setting đã được xác nhận phải có bước duy trì Test riêng. Không tìm nó trong cùng gói cấu hình như điều kiện duy nhất, cũng không suy từ Development đúng rằng Test đã đúng.

Lỗi người dùng cần tenant, user, activity ID và thông báo cụ thể. Project Manager CBC không tự cấp business role/catalog trong S/4HANA. Cũng phải phân biệt người cần đọc cấu hình với người cần sửa; không cấp vai trò quản trị dự án chỉ vì thiếu quyền mở một activity đích.

Thứ tự hợp lý: kiểm tra trạng thái P520; sửa và lưu cấu hình nguồn; chuyển nội dung đúng cơ chế; duy trì current setting tại Test; chuẩn bị product cùng dữ liệu cần; xác nhận quyền và điều kiện hạch toán; đọc lại cấu hình; chạy ca nhập kho với số lượng/giá trị dự kiến; đối chiếu chứng từ MM và FI theo thiết kế. Những việc độc lập có thể phối hợp song song nhưng test chỉ có ý nghĩa khi các điều kiện đã đủ.

Không sửa trực tiếp tất cả giá trị ở Test. Cấu hình được chuyển cần đi đúng nguồn và vòng đời; current setting mới được duy trì riêng theo phân loại và quyền. Nếu Test chỉ đọc một activity thông thường, đó có thể là cơ chế đúng.

Ở bài 2SL, phải xác nhận dự án thực sự dùng CBC hay môi trường cấu hình khác, các phase/workspace và current setting cụ thể. Kết nối cùng workflow 2SL khác 3SL; không dùng giới hạn CBC của 3SL làm kết luận cho mọi landscape Public Edition.

## 14. Tự kiểm tra trước khi báo hoàn tất

Trước khi bàn giao, hãy xác nhận rằng người nhận có thể trả lời:

- Yêu cầu nào được xử lý ở CBC, yêu cầu nào thực hiện tại S/4HANA?
- Workspace và deployment target nào đã được dùng?
- Activity nào chỉ điều hướng từ CBC, giá trị thực sự Save ở tenant nào?
- Nội dung nào cần chuyển, nội dung nào là current setting duy trì riêng?
- Dữ liệu chủ, quyền và điều kiện nghiệp vụ nào đã sẵn sàng?
- Giá trị nào đã đọc lại tại Test và ca nào chứng minh kết quả?
- Chứng từ, số lượng, giá trị cùng bút toán nào đã đối chiếu?

Phân biệt đúng CBC với hệ thống đích giúp Functional đặt từng công việc vào đúng vòng đời. Kết quả cần bàn giao là một chuỗi bằng chứng từ yêu cầu tới giá trị được lưu và hành vi nghiệp vụ tại đúng môi trường, thay vì chỉ một danh sách activity có trạng thái Completed.
