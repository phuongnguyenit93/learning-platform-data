# Chuyển thay đổi sang môi trường kiểm thử theo mô hình hệ thống đang sử dụng

## Mục tiêu bài học

Trong SAP S/4HANA Cloud Public Edition, cách đưa thay đổi đến nơi kiểm thử phụ thuộc vào landscape và loại nội dung. Người làm SAP Functional cần biết cấu hình đang ở đâu, được ghi nhận vào đối tượng vận chuyển nào và cần bước gì để người kiểm thử sử dụng đúng phiên bản.

Sau bài học này, bạn có thể:

- Phân biệt đường đi của thay đổi trong 3-system landscape và 2-system landscape.
- Chọn quy trình phù hợp cho cấu hình nghiệp vụ, nội dung CBC và phần mở rộng liên quan.
- Kiểm tra nguồn, đích, nội dung và phụ thuộc trước khi release hoặc import.
- Nhận diện thiết lập phải duy trì riêng tại đích và dữ liệu cần chuẩn bị cho kiểm thử.
- Xác nhận thay đổi đã đến đúng môi trường bằng cả bằng chứng kỹ thuật lẫn kiểm tra nghiệp vụ.

Các mã request, hệ thống và số tiền trong bài là dữ liệu minh họa độc lập. Bài không mô tả một lần vận chuyển hay kiểm thử đã thực hiện trên hệ thống SAP thực tế.

## 1. Bắt đầu bằng landscape thực tế

Không áp dụng một chuỗi thao tác chung chỉ vì dự án dùng SAP Public Edition. Trước hết phải biết hệ thống đang theo mô hình nào.

SAP phân biệt:

- **3-system landscape:** development, test và production; cấu hình và phát triển được tách khỏi kiểm thử bằng các hệ thống riêng.
- **2-system landscape:** quality và production; quality kết hợp hoạt động cấu hình, phát triển theo khả năng hỗ trợ và kiểm thử.

Trong 3-system landscape, CBC kết nối với development system; nội dung cần được vận chuyển để có mặt tại test. Trong 2-system landscape, nơi cấu hình cũng là quality, nơi thực hiện kiểm thử trước khi đưa sang production. [SAP Help – System Landscapes in SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/aa60b129af7b4ce8ae052618c8315d29.html?locale=en-US).

Vì vậy, yêu cầu “chuyển sang kiểm thử” có thể có hai nghĩa khác nhau:

| Mô hình | Điều cần làm để người kiểm thử dùng thay đổi |
|---|---|
| 3-system | Vận chuyển nội dung từ nguồn development phù hợp, import vào test rồi hoàn thiện điều kiện tại đích |
| 2-system | Hoàn tất thay đổi trong quality, xác minh nó có hiệu lực và chuẩn bị phiên kiểm thử tại chính quality |
| Một nhánh song song hoặc trường hợp chuyên biệt | Xác định tuyến của nhánh đang dùng và hướng dẫn riêng trước khi thao tác |

Không tự thêm một hệ thống development vào mô hình 2-system trên giấy để làm theo hướng dẫn 3-system. Cũng không dùng tên gọi nội bộ “Q” để kết luận đó là quality của mô hình 2-system; có dự án đặt biệt danh cho test system. Hãy đối chiếu vai trò thực tế và hồ sơ landscape.

### 1.1. Xác định môi trường cấu hình đang sử dụng

SAP công bố môi trường 3-system dùng CBC, trong khi 2-system có thể dùng CBC hoặc Manage Your Solution theo cài đặt. Cần kiểm tra công cụ đang áp dụng trước khi dùng một hướng dẫn thao tác cũ. [SAP Help – System Landscapes and Configuration](https://help.sap.com/docs/PRODUCT_ID/b249d650b15e4b3d9fc2077ee921abd0/852cf30803324eaebccdd08b4c948846.html).

Nếu môi trường của dự án đang trong quá trình chuyển đổi công cụ, người thực hiện phải biết quy trình hiện hành và nguồn nào đang quản lý nội dung. Không mở hai công cụ rồi sửa cùng một thay đổi theo hai cách để xem cách nào có tác dụng.

## 2. Phân loại nội dung trước khi chọn cách chuyển

Một yêu cầu nghiệp vụ có thể gồm nhiều loại nội dung. “Đổi quy trình mua hàng” không đủ để chọn công cụ; cần biết những đối tượng nào thực sự được đổi.

| Loại nội dung | Cần xác định trước khi chuyển |
|---|---|
| Phạm vi, quốc gia và tổ chức từ CBC | Lần triển khai liên quan, request được tạo và phụ thuộc của nội dung |
| Cấu hình nghiệp vụ chi tiết | Hoạt động cấu hình, khóa/phạm vi được thay đổi và request ghi nhận |
| Key user extensibility | Các extension item, software collection và phiên bản tương ứng |
| Developer extensibility | Đối tượng phát triển và workbench request do nhóm phát triển quản lý |
| Current settings hoặc manual rework | Bước nào phải duy trì hoặc hoàn thiện riêng tại test |
| Dữ liệu chủ và dữ liệu giao dịch | Cách chuẩn bị dữ liệu phù hợp cho kiểm thử; không tự coi là cấu hình đã được vận chuyển |
| Quyền và kết nối tích hợp | Phần nào theo cơ chế riêng, phần nào phải thiết lập theo môi trường |

Trong 3-system landscape, SAP cung cấp các công cụ khác nhau: business configuration sử dụng Export Customizing Transports; key user extensibility sử dụng Export Software Collection; developer extensibility sử dụng Transport Organizer trong ADT. Import Collection được dùng phía đích cho các loại nội dung được hỗ trợ. Không đưa mọi đối tượng vào một software collection chỉ vì cùng phục vụ một yêu cầu. [SAP KBA 3482742 – Transport Management in S/4HANA Cloud](https://userapps.support.sap.com/sap/support/knowledge/en/3482742).

Tên request hoặc collection không phải bản mô tả đầy đủ. Một request tên “Purchasing” có thể chứa thay đổi của nhiều người. Cần đọc nội dung thực tế và các phụ thuộc trước khi quyết định đưa cả request đến kiểm thử.

### 2.1. Không mặc định có thể tách riêng một dòng tùy ý

Một thay đổi được ghi nhận theo cơ chế và phạm vi của đối tượng cấu hình. Người dùng có thể đã sửa cùng một khóa trong các request khác nhau, hoặc một request có cả thay đổi đã sẵn sàng lẫn chưa sẵn sàng.

Trước khi release, cần trả lời:

- Request thực sự chứa những hoạt động, đối tượng hoặc khóa nào?
- Có thay đổi ngoài yêu cầu đang được bàn giao không?
- Ai khác đang ghi nhận công việc vào request đó?
- Tập nội dung phải đi cùng nhau để nhất quán là gì?
- Cơ chế transport hiện tại có cho tách, chuyển task hoặc xử lý theo cách dự kiến không?

Không giả định luôn có thể bấm một ô cấu hình rồi vận chuyển riêng ô đó. Khi cần thay đổi cách đóng gói, kiểm tra chức năng được hỗ trợ và phối hợp với người chịu trách nhiệm transport.

## 3. Chuẩn bị bản kê thay đổi

Một bản kê ngắn giúp liên kết nội dung nghiệp vụ với đối tượng kỹ thuật.

| Thông tin | Nội dung cần ghi |
|---|---|
| Yêu cầu | Vấn đề hoặc kết quả nghiệp vụ cần có |
| Loại nội dung | CBC, customizing, extension hay phần việc tại đích |
| Giá trị trước/sau | Giá trị, đơn vị, phạm vi tổ chức và thời điểm áp dụng |
| Nguồn | Workspace, system và tenant đã xác minh |
| Đích kiểm thử | System, tenant và nhánh cần nhận |
| Đối tượng vận chuyển | Request hoặc collection ID, loại và phiên bản |
| Phụ thuộc | Request, collection, dữ liệu và thiết lập cần có |
| Điều kiện trước import | Quyền, release, tình trạng hệ thống và lịch phù hợp |
| Việc sau import | Postprocessing, manual rework, current settings, dữ liệu thử |
| Tiêu chí hoàn tất | Cách xác minh hiện diện và kết quả nghiệp vụ |
| Trách nhiệm | Người release, người import, người kiểm thử và người xử lý lỗi |

Tách giá trị mong đợi khỏi giá trị quan sát. Không dùng việc đọc lại chính màn hình nguồn làm bằng chứng rằng đích đã nhận.

Ví dụ:

> Nguồn đã được xác nhận đổi giá trị từ A sang B trong phạm vi công ty C110. Request minh họa TR-CFG-21 đã ghi nhận đối tượng liên quan. Đích cần kiểm tra là TEST-NOVA, chưa có bằng chứng import tại thời điểm lập bản kê.

Cách ghi này không tuyên bố thành công sớm và chỉ rõ bước cần làm tiếp.

## 4. Quy trình 3-system: từ nguồn cấu hình đến test

### 4.1. Kiểm tra đúng tenant nguồn

Trong development system có các tenant khác vai trò. Với business configuration cần đưa theo tuyến sang test, phải dùng nguồn phù hợp là customizing tenant theo thiết kế. Việc một cấu hình có thể được thực hiện trong development tenant không có nghĩa cấu hình đó đi theo cùng tuyến.

SAP ghi nhận trường hợp request từ development tenant 080 không có target để vận chuyển cấu hình sang test; business configuration ở tenant này không được vận chuyển sang test và production theo tuyến từ customizing tenant 100. [SAP KBA 3563680 – Transport request released from development tenant but not visible in test tenant](https://userapps.support.sap.com/sap/support/knowledge/en/3563680).

Bộ thông tin phải khớp trước thao tác:

**Workspace → deployment target → system → tenant role/client → request cần chuyển.**

Không đổi tên workspace hoặc request để sửa một nguồn sai. Tên chỉ là nhãn. Nếu đã làm nhầm tenant, cần xác định nội dung đã phát sinh và phương án được hỗ trợ trước khi tiếp tục.

### 4.2. Phân biệt CBC deployment với việc có mặt tại test

CBC có thể đã triển khai nội dung tới tenant nguồn được gán. Điều đó chưa chứng minh test đã nhận nội dung. Hướng dẫn SAP Learning mô tả cần quản lý request phía development system, release các phần việc tương ứng rồi import tại test bằng Import Collection. [SAP Learning – Defining Product-Specific Configuration Values and Transporting Business Configuration](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Tách các bằng chứng:

| Điểm kiểm tra | Có thể chứng minh |
|---|---|
| Giá trị đã lưu ở nguồn | Thay đổi tồn tại trong ngữ cảnh nguồn |
| CBC deployment hoàn tất tại nguồn | Nội dung liên quan đã được xử lý tới target CBC tương ứng |
| Request đã release/export | Nội dung đã đi qua bước phát hành ở nguồn |
| Collection xuất hiện tại test | Test có đối tượng chờ xử lý hoặc đã xử lý theo trạng thái |
| Import và phần việc sau import đạt | Điều kiện kỹ thuật tại đích đã được xác minh |
| Kiểm thử nghiệp vụ đạt | Luồng cụ thể cho kết quả phù hợp với yêu cầu |

Không lấy bằng chứng ở một hàng để thay cho tất cả các hàng sau.

### 4.3. Kiểm tra request trong Export Customizing Transports

Ở customizing tenant nguồn, mở ứng dụng phù hợp và tìm đúng request bằng định danh, thay vì chọn dòng mới nhất.

Cần xem:

1. Loại request và trạng thái.
2. Chủ sở hữu, các task và người đang làm việc.
3. Đối tượng hoặc khóa đã ghi nhận.
4. Nội dung có khớp bản kê không.
5. Kết quả kiểm tra nhất quán và các phụ thuộc.
6. Nhật ký hoặc thông báo cần xử lý.

SAP Help cho phép xem task, đối tượng, table key, nhật ký và cập nhật thông tin phụ thuộc của request. Tuy nhiên, không phải mọi loại phụ thuộc đều được liệt kê trong cùng một tab; cần kiểm tra riêng sự liên quan của extension. Một danh sách Dependencies trống chưa đủ chứng minh toàn bộ yêu cầu nghiệp vụ độc lập. [SAP Help – Managing Customizing Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0bebd08dffca45afa67b1f751199afd0/9118b7038be14ed78967138c1c2b445a.html?locale=tr-TR&state=PRODUCTION&version=2608.500).

Một request có thể chứa nhiều công việc cùng dùng một khóa hoặc thuộc cùng phạm vi ghi nhận. Nếu nội dung chưa sẵn sàng, phải giải quyết trước release. Không release tất cả chỉ vì một phần việc đã hoàn thành.

### 4.4. Hoàn tất task và release theo điều kiện thực tế

Quyền release, quyền sở hữu và trạng thái task cần được kiểm tra. SAP FAQ nêu request cần được gán cho người thực hiện và các task cần được release trước khi release request; phụ thuộc và thứ tự CBC cũng có thể làm phát sinh điều kiện bổ sung. [SAP KBA 3547695 – Export Customizing Transports: Frequently Asked Questions](https://userapps.support.sap.com/sap/support/knowledge/en/3547695).

Thực hiện theo trình tự áp dụng cho loại request:

- Xác nhận phần việc của những người liên quan đã sẵn sàng.
- Hoàn tất/release các task cần thiết.
- Chạy hoặc đọc kiểm tra và xử lý thông báo.
- Release/export request qua chức năng được hỗ trợ.
- Ghi lại trạng thái cuối và nhật ký liên quan.

Không dùng Assign to Me để chiếm công việc của người khác chỉ vì nút release đang mờ. Việc nhận quyền sở hữu cần được phối hợp trong phạm vi công việc. Cũng không sửa thiết lập phân quyền hoặc đổi transport mode chỉ để bỏ qua một điều kiện chưa rõ.

### 4.5. Kiểm tra transport mode và tự động hóa

Simple Transport Mode và Flexible Transport Mode có khác biệt về khả năng tạo request song song và xử lý vận chuyển. Vì thế, một màn hình không cho tạo thêm request chưa chắc là lỗi. Cần xác định mode hiện tại trước khi áp dụng hướng dẫn. [SAP KBA 3508741 – Errors with Transport Requests and Export Customizing Transports after upgrade](https://userapps.support.sap.com/sap/support/knowledge/en/3508741).

Transport cũng có thể chạy theo tự động hóa. Trong môi trường đã bật import tự động, sau release, nội dung có thể được đưa vào test theo lịch mà không chờ một lần bấm Manual Import riêng. Phải đọc cấu hình và trạng thái thực tế, không mặc định mọi bước đều thủ công.

SAP cung cấp Transport Automation với lựa chọn phạm vi collection và thời gian bắt đầu; thay đổi automation có thể ảnh hưởng phụ thuộc và chuỗi tiếp theo. Lịch bắt đầu không bảo đảm toàn bộ import kết thúc trong khoảng ấy. [SAP Help – Transport Automation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/94f67439ffce48fcb40198928844d4fe.html).

Khi bàn giao sang test, cần biết cả lịch import và việc forward tự động nếu có. Không tự thay cấu hình tự động hóa chỉ để giữ một request ở trạng thái mong muốn. Điều chỉnh đó thuộc kế hoạch quản lý vận chuyển của môi trường.

### 4.6. Xử lý tại test bằng Import Collection

Sau khi nội dung được release/export, đăng nhập đúng test system và tenant. Tìm collection/request bằng định danh và phiên bản của bản kê.

Nếu áp dụng luồng thủ công:

1. Đối chiếu loại nội dung, ID, phiên bản và trạng thái.
2. Xem các thông báo kiểm tra và phụ thuộc.
3. Dùng Check and Import theo chức năng sẵn có.
4. Chỉ thực hiện import khi tập nội dung và điều kiện đã được giải thích.
5. Theo dõi trạng thái, execution messages và các bước hậu xử lý.

SAP Help mô tả import qua Import Collection, có chức năng kiểm tra trước thao tác thủ công và các trạng thái phản ánh import hoặc postprocessing. Không gom “Ready for Import”, “đang import”, “import một phần” và “Imported” thành một mức thành công. [SAP Help – Importing a Software Collection](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/2602.500/en-US/74940689b4a54c89a04f11dc2247701a.html).

Nếu hệ thống đã import tự động, không bấm import lại chỉ vì chưa tự tay thực hiện. Đọc trạng thái và nhật ký trước.

Cũng không dùng Import All như cách tìm thử request bị thiếu. Hành động đó có thể đưa thêm nội dung ngoài yêu cầu đang kiểm tra. Chọn chức năng phù hợp với kế hoạch và tập phụ thuộc đã được đối chiếu.

## 5. Kiểm soát phụ thuộc và thứ tự

### 5.1. Phụ thuộc không chỉ là số request trước sau

Có thể gặp:

- Request cấu hình cần một phạm vi hoặc đơn vị tổ chức được triển khai trước.
- Một thay đổi dùng một extension item chưa có tại test.
- Một collection phiên bản mới liên quan các phiên bản cũ chưa được import.
- Nhiều request cùng ghi nhận một khóa hoặc nội dung liên quan.
- Cấu hình đã có nhưng dữ liệu chủ tại test chưa đáp ứng.
- Luồng tích hợp cần phần thiết lập riêng phía hệ thống thử nghiệm.

Ví dụ học tập: request B cấu hình sử dụng một đơn vị tổ chức do request A cung cấp. Nếu test chưa có A, đưa B trước có thể không tạo được trạng thái cần dùng. Thứ tự phải dựa trên quan hệ thực và thông báo hệ thống; không chỉ sắp xếp theo chữ cái hoặc ngày tạo.

SAP mô tả trường hợp phiên bản trước của cùng collection chưa được import có thể được bao gồm tự động khi import phiên bản sau. Vì vậy, phạm vi thực tế không nhất thiết chỉ là dòng phiên bản bạn vừa chọn. [SAP KBA 3629581 – Software Collection imported automatically with a higher version](https://userapps.support.sap.com/sap/support/knowledge/en/3629581).

### 5.2. Không bỏ qua phụ thuộc để làm trạng thái xanh

Khi kiểm tra báo thiếu phụ thuộc, cần xác định:

1. Phụ thuộc là gì, thuộc loại nội dung nào?
2. Nó đã tồn tại tại test chưa?
3. Nếu chưa, có sẵn sàng để đi cùng hoặc đi trước không?
4. Tập nội dung sau khi bổ sung có vượt phạm vi đã chuẩn bị không?
5. Kịch bản kiểm thử nào cần điều chỉnh?

Không coi cơ chế bỏ qua phụ thuộc, nếu có trong một mode hoặc loại nội dung, là cách xử lý mặc định. Việc một nút cho phép không chứng minh hệ thống sau import sẽ nhất quán với mục tiêu nghiệp vụ.

Ngoài phụ thuộc, import có thể tác động người đang kiểm thử. SAP lưu ý thay đổi trong khi người dùng hoạt động có thể gây gián đoạn; cần chú ý mức business interruption và bố trí thời điểm phù hợp. [SAP Help – Import Collection: Business Impact and Dependencies](https://help.sap.com/docs/PRODUCT_ID/0f69f8fb28ac4bf48d2b57b9637e81fa/bc6ca5a8d49d4de4a127c451c7d08731.html?locale=en-US&state=PRODUCTION&version=LATEST).

Cần thông báo trạng thái cho nhóm kiểm thử theo quy trình dự án để họ biết lần chạy nào dùng phiên bản nào. Một kết quả thử không ghi mốc cấu hình có thể khó tái hiện nếu import diễn ra giữa phiên.

## 6. Quy trình 2-system: chuẩn bị thay đổi tại quality để kiểm thử

Trong 2-system landscape, quality là nơi thực hiện cấu hình và kiểm thử. Vì vậy không có bước vận chuyển từ một development system riêng sang test như mô hình 3-system.

### 6.1. Trường hợp dùng CBC

Đối chiếu Implementation workspace và deployment target của quality. Xác nhận nội dung scope/tổ chức đã được triển khai và kích hoạt theo hoạt động tương ứng, đồng thời cấu hình chi tiết đã được lưu đúng phạm vi.

Tài liệu CBC mô tả Implementation workspace của mô hình 2-system chuẩn bị các thiết lập triển khai tới quality, sau đó các thiết lập được kiểm thử trước khi vận chuyển sang production. Không lấy starter system làm nguồn vận chuyển thay cho quality. [SAP Help – SAP Central Business Configuration, Implementation Workspace](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=19).

Để bàn giao cho người kiểm thử:

1. Xác nhận quality đã có nội dung và trạng thái phù hợp.
2. Đọc lại giá trị trong đúng phạm vi.
3. Chuẩn bị dữ liệu và quyền cho kịch bản.
4. Ghi phiên bản hoặc mốc thay đổi dùng để kiểm thử.
5. Kiểm thử ngay tại quality theo kế hoạch.

Không chọn Release Configuration into Production System để đáp ứng yêu cầu chỉ chuẩn bị kiểm thử. Đó là một bước có đích khác, không phải cách chuyển thay đổi vào quality.

### 6.2. Trường hợp đang dùng Manage Your Solution

Dùng quy trình cấu hình và business change project được hỗ trợ trong môi trường hiện hành. Cần xác minh thay đổi đã có hiệu lực tại quality trước khi bàn giao. Không sao chép chuỗi thao tác Export Customizing Transports của 3-system vào một quy trình không sử dụng chuỗi đó.

Khi hướng dẫn và giao diện không khớp, kiểm tra lại landscape, công cụ cấu hình và release. Không tự coi một ứng dụng thiếu là lỗi phân quyền rồi cấp thêm hàng loạt quyền.

### 6.3. Cấu hình và kiểm thử cùng môi trường cần kiểm soát phiên bản

Vì người cấu hình và người kiểm thử cùng sử dụng quality, một thay đổi mới có thể làm ảnh hưởng kịch bản đang chạy.

Nên ghi:

- Mốc hoàn tất cấu hình của lượt kiểm thử.
- Giá trị và phạm vi sẽ được giữ trong lượt đó.
- Người phụ trách thay đổi phát sinh.
- Thời điểm áp dụng một sửa lỗi.
- Những kịch bản phải chạy lại sau sửa.

Không kết luận hai lần thử “cùng dữ liệu” là tương đương nếu cấu hình đã đổi giữa hai lần. Hồ sơ thử cần gắn với trạng thái thực tế tại thời điểm thực hiện.

## 7. Hoàn thiện đích kiểm thử ngoài nội dung được transport

### 7.1. Current settings và manual rework

Không phải mọi thiết lập đều đi qua request. SAP mô tả các hoạt động current settings có thể chỉnh trong các hệ thống và các hoạt động chỉ đọc để kiểm tra giá trị hiện hành. Cần dùng đúng ứng dụng và phân loại hoạt động ở đích. [SAP Help – Configuration Environment in a 3-System Landscape](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6979f136cfdc43598247b086991fc443/3f4de4101fe2477d92023ffb869e2a4f.html?locale=en-US).

Một số phần việc cần thực hiện lại tại target sau import. Tài liệu Manual Rework chỉ rõ source/target khác nhau theo landscape và có các bước hoàn thiện cấu hình hoặc dữ liệu chủ được liệt kê. Không giải quyết bằng cách sửa trực tiếp mọi cấu hình bị thiếu tại test; trước hết xác định nó có thuộc phần việc được hỗ trợ ở đích không. [SAP Help – Manual Rework Activities in a Target System](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c45442a279434254b41a9bafa0af06d4/799575c0b6894a15a4f8874327e21274.html).

Bản kê cần tách:

| Phần việc | Cách theo dõi |
|---|---|
| Nội dung được vận chuyển | Request/collection, trạng thái và log |
| Current setting tại test | Hoạt động, giá trị tại test, người thực hiện và readback |
| Manual rework | Hướng dẫn áp dụng, bước thực hiện và kết quả |
| Dữ liệu thử | Định danh, phạm vi và người chuẩn bị |
| Kết nối môi trường | Endpoint hoặc hệ thống thử nghiệm cần xác minh |

Không đánh dấu toàn bộ thay đổi hoàn tất khi một phần việc tại đích còn thiếu.

### 7.2. Dữ liệu chủ và chứng từ không tự đi cùng cấu hình

Nếu kiểm thử mua hàng cần vật tư, nhà cung cấp và thông tin tổ chức, phải xác minh các dữ liệu này tồn tại đúng phạm vi tại đích. Không suy từ việc nhận request rằng mọi dữ liệu chủ liên quan đã được tạo.

Tương tự, chứng từ mua, bán, nhận hàng, xác nhận sản xuất và bút toán dùng để kiểm thử cần được tạo hoặc chuẩn bị bằng quy trình phù hợp. Không mặc định transport cấu hình mang theo lịch sử nghiệp vụ của nguồn.

Một ca kiểm thử có thể lỗi do dữ liệu chủ thiếu chứ không phải request chưa import. Cần phân loại để tránh re-import hoặc sửa cấu hình không cần thiết.

### 7.3. Giữ các giá trị theo môi trường đúng mục đích

Những thông tin như kết nối hệ thống ngoài hoặc dữ liệu chạy thử có thể cần giá trị riêng theo môi trường. Không sao chép mọi giá trị từ nguồn chỉ để hai bên giống hệt nhau.

Mục tiêu là tính tương đương nghiệp vụ ở những phần cần giữ, đồng thời thiết lập đúng những phần khác theo môi trường. Đối chiếu từng trường và hướng dẫn hoạt động, thay vì áp dụng nguyên tắc “mọi thứ phải giống”.

## 8. Xác nhận đã sẵn sàng kiểm thử

### 8.1. Ba mức kiểm tra sau chuyển

| Mức | Câu hỏi | Bằng chứng |
|---|---|---|
| Kỹ thuật | Nội dung đúng đã được import/áp dụng tại đúng đích chưa? | ID, phiên bản, trạng thái, execution messages |
| Cấu hình | Giá trị có hiệu lực có đúng phạm vi và kỳ vọng không? | Readback hoạt động hoặc ứng dụng hiển thị phù hợp |
| Nghiệp vụ | Kịch bản sử dụng cấu hình có cho kết quả đúng không? | Dữ liệu đầu vào, chứng từ, trạng thái và bút toán liên quan |

Import thành công chưa chứng minh mọi quy trình đúng. Ngược lại, một giao dịch chạy được chưa chứng minh nó sử dụng đúng phiên bản của thay đổi nếu chưa có bằng chứng transport và readback.

Sau khi đạt hai mức đầu, có thể bàn giao môi trường để thực hiện kiểm thử. Kết luận đó khác với việc công bố toàn bộ kịch bản đã đạt.

### 8.2. Chọn kiểm tra nghiệp vụ đại diện

Ví dụ độc lập: thay đổi yêu cầu một đối tượng phân bổ chi phí hợp lệ được sử dụng trong một ca mua dịch vụ. Dữ liệu học tập có giá trị thuần 3.000.000 VND, bỏ qua thuế và khoản phụ. Trước kiểm thử, nhóm thống nhất loại chứng từ, tổ chức, đối tượng nhận chi phí và kết quả mong đợi theo thiết kế cụ thể.

Cần kiểm tra:

- Dữ liệu chủ và tổ chức hợp lệ.
- Chứng từ nguồn tham chiếu đúng dữ liệu.
- Các bước tiếp theo có trạng thái phù hợp.
- Số tiền 3.000.000 VND được đối chiếu theo thiết kế.
- Đối tượng nhận chi phí và tài khoản phát sinh đúng kỳ vọng.
- Một trường hợp ngoài quy tắc vẫn được kiểm soát.

Không dùng ví dụ này như mô tả một bút toán chung cho mọi loại mua dịch vụ. Tài khoản và thời điểm ghi nhận phụ thuộc thiết kế của ca. Bài học là transport phải được nối với một kết quả kiểm chứng có căn cứ.

### 8.3. Ghi rõ mốc sẵn sàng

Một bản bàn giao có thể viết:

> Đã xác minh request minh họa TR-CFG-21 và các phụ thuộc trong bản kê có mặt tại TEST-NOVA. Trạng thái import và phần việc sau import đã được kiểm tra; giá trị cấu hình trong phạm vi C110 khớp kỳ vọng. Dữ liệu thử đã chuẩn bị theo kịch bản KT-01. Môi trường sẵn sàng để nhóm nghiệp vụ thực hiện kiểm thử; chưa kết luận KT-01 đạt.

Sau kiểm thử, bổ sung kết quả thực tế, mã chứng từ và chênh lệch nếu có. Không ghi kết quả kỳ vọng vào cột kết quả thực tế.

## 9. Chẩn đoán khi thay đổi chưa thấy ở kiểm thử

| Hiện tượng | Cần kiểm tra trước | Không kết luận vội |
|---|---|---|
| CBC đã lưu nhưng test chưa đổi | Nguồn, request, release và import | CBC bị lỗi |
| Không thấy request tại test | Đúng tenant nguồn/đích, ID, trạng thái export, phụ thuộc và automation | Mất dữ liệu cấu hình |
| Release không được | Quyền, owner, task, log và thứ tự phụ thuộc | Cần cấp mọi quyền |
| Import bị chặn | Execution messages, phụ thuộc, release/upgrade và mode | Có thể bỏ qua mọi kiểm tra |
| Imported nhưng giao dịch lỗi | Readback, postprocessing, manual rework, dữ liệu chủ và quyền | Phải import lại ngay |
| Một trường vẫn khác nguồn | Current setting, phạm vi và giá trị riêng môi trường | Transport không đầy đủ |
| Hai người có kết quả khác nhau | Thời điểm import, dữ liệu, tổ chức, quyền và bộ lọc | Cấu hình ngẫu nhiên |

Không import lại liên tục khi chưa đọc lỗi. Một lần import bị lỗi có thể đã áp dụng một phần; cần hiểu trạng thái trước khi hành động tiếp.

Nếu cấu hình sai, sửa tại nguồn thích hợp và chuyển bản sửa theo quy trình. Không mặc định có nút undo transport để đưa toàn bộ hệ thống về trạng thái trước đó. Cách khắc phục cần dựa vào loại nội dung, trạng thái và phụ thuộc thực tế.

Khi cần hỗ trợ, cung cấp landscape, source/target, request/collection ID, phiên bản, trạng thái, thời điểm và thông báo cụ thể. Đây là thông tin cần thiết để điều tra; tránh mô tả chung “không chạy”.

## 10. Bài tập tự thực hành

Các ca độc lập. Hãy xác định đường đi và bằng chứng cần có trước khi xem gợi ý.

### Bài 1 — Mô hình 2-system

Một môi trường có quality và production, dùng CBC. Nhóm muốn bàn giao một thay đổi cấu hình cho người kiểm thử. Đồng nghiệp đề nghị tìm development tenant rồi dùng Export Customizing Transports để chuyển vào quality.

1. Đề nghị đó đang áp dụng nhầm điều gì?
2. Cần xác minh những gì tại quality?
3. Có cần release sang production để kiểm thử không?

### Bài 2 — Đã lưu ở CBC

Trong mô hình 3-system, thay đổi đã lưu tại workspace đúng, deployment target là customizing tenant của development system. Người dùng đăng nhập test và vẫn thấy giá trị cũ. Chưa có bằng chứng request đã release hoặc import.

1. Có thể kết luận CBC không đồng bộ không?
2. Chuỗi kiểm tra tiếp theo là gì?
3. Bằng chứng nào chứng minh giá trị đã đến test?

### Bài 3 — Phụ thuộc

Request minh họa B sử dụng một đơn vị tổ chức do A cung cấp. Test chưa có đơn vị ấy. B đã sẵn sàng, A chưa được xác nhận nội dung. Người thực hiện muốn bỏ qua phụ thuộc để kiểm thử sớm.

1. Thiếu điều kiện gì?
2. Vì sao việc bỏ qua kiểm tra chưa chứng minh có thể kiểm thử đúng?
3. Cần phối hợp xử lý theo hướng nào?

### Bài 4 — Current setting

Request đã import, giá trị cấu hình vận chuyển khớp. Kịch bản vẫn chưa chạy vì một hoạt động được tài liệu xác định là current setting tại test chưa được duy trì.

1. Có cần đổi toàn bộ tuyến transport không?
2. Cần ghi thêm phần việc nào?
3. Khi nào được bàn giao sẵn sàng kiểm thử?

### Bài 5 — Import không phải kiểm thử

Một collection có trạng thái Imported. Chưa có readback, dữ liệu chủ cho ca thử còn thiếu và chưa tạo chứng từ nghiệp vụ. Người quản lý muốn ghi “kiểm thử đạt”.

1. Hiện có thể kết luận gì?
2. Cần bổ sung những mức bằng chứng nào?
3. Có thể ghi kết quả kỳ vọng làm kết quả thực tế không?

### Bài 6 — Tự động hóa

Nhóm dự kiến release request hôm nay để import thủ công vào tuần sau. Môi trường có import automation nhưng chưa kiểm tra lịch và phạm vi collection áp dụng.

1. Giả định nào chưa được xác minh?
2. Cần kiểm tra gì trước release?
3. Có nên tự tắt automation toàn landscape để giữ riêng một request không?

## 11. Gợi ý tự đối chiếu

### Bài 1

Đề nghị đang áp dụng tuyến của 3-system cho môi trường 2-system. Trong ca này, quality kết hợp cấu hình và kiểm thử.

Cần kiểm tra workspace/target đúng, nội dung đã triển khai hoặc lưu có hiệu lực, giá trị hiện hành, dữ liệu thử và quyền. Không release sang production để đáp ứng yêu cầu chỉ kiểm thử tại quality.

### Bài 2

Chưa đủ kết luận có lỗi đồng bộ. Lưu tại nguồn không tự chứng minh test đã nhận.

Kiểm tra request ghi nhận nội dung, trạng thái/task, phụ thuộc, release/export, collection và trạng thái import tại test; sau đó hoàn thiện phần việc đích và readback. ID đúng cùng trạng thái phù hợp và giá trị hiện hành tại test là bằng chứng kỹ thuật/cấu hình; cần thêm kiểm thử để kết luận nghiệp vụ.

### Bài 3

Thiếu tiền đề tổ chức và chưa có xác nhận A sẵn sàng. B cần một môi trường có dữ liệu và cấu hình phụ thuộc phù hợp.

Bỏ qua thông báo không tạo ra một tiền đề đúng và chưa bảo đảm nhất quán. Cần xác nhận A, làm rõ tập phải đi cùng hoặc đi trước rồi lập kế hoạch vận chuyển và kiểm thử phù hợp. Nếu A chưa đúng, giải quyết nội dung A trước.

### Bài 4

Không cần suy rằng tuyến sai chỉ vì current setting còn thiếu. Cần thực hiện đúng hoạt động được hỗ trợ ở test, ghi giá trị trước/sau và readback.

Bản kê phải theo dõi phần việc này riêng với request. Khi current setting, hậu xử lý và dữ liệu cần thiết đã đủ, có thể bàn giao để kiểm thử; kết quả nghiệp vụ vẫn do kịch bản xác minh.

### Bài 5

Có thể ghi nhận trạng thái import đã quan sát cho đúng collection. Chưa đủ kết luận cấu hình có hiệu lực đúng phạm vi hay kiểm thử nghiệp vụ đạt.

Cần readback, hoàn thiện dữ liệu và phần việc đích, thực hiện kịch bản, lưu chứng từ cùng kết quả đối chiếu. Kết quả kỳ vọng phải tách khỏi thực tế; không biến kế hoạch thử thành báo cáo đã chạy.

### Bài 6

Chưa xác minh liệu request có thể được import tự động trước tuần sau hay không. Cần đọc mode, lịch, phạm vi automation, trạng thái và kế hoạch quản lý vận chuyển hiện tại.

Không tự đổi tự động hóa toàn môi trường chỉ để phục vụ một request. Cần phối hợp người phụ trách để chọn cách đóng gói, thời điểm release và kiểm soát phù hợp trong quy trình đang dùng.

## 12. Các điểm cần giữ khi chuyển sang kiểm thử

- Xác định landscape, công cụ cấu hình và tuyến nguồn–đích trước khi chọn thao tác.
- Trong 3-system, phân biệt customizing tenant với development tenant và CBC deployment với import vào test.
- Trong 2-system, kiểm tra thay đổi tại quality thay vì dựng một bước development–test không tồn tại trong mô hình.
- Đọc nội dung thực tế, task, phụ thuộc, mode và automation của transport.
- Theo dõi current settings, manual rework và dữ liệu thử ngoài phần đã được vận chuyển.
- Kết luận riêng ba mức: kỹ thuật, cấu hình và nghiệp vụ.
- Bàn giao bằng định danh, phiên bản, trạng thái và bằng chứng tại đích.

Một thay đổi được đưa sang kiểm thử đúng cách phải có đường đi giải thích được và trạng thái có thể kiểm chứng. Nhờ đó, các nhóm tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics có thể đối chiếu cùng một phiên bản cấu hình khi đánh giá dữ liệu chủ, chứng từ và bút toán.
