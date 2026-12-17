# Chọn không gian làm việc và kiểm tra liên kết với hệ thống triển khai

## Mục tiêu bài học

Trong SAP S/4HANA Cloud Public Edition, người làm SAP Functional cần biết cấu hình mình đang xem thuộc không gian làm việc nào và nội dung sẽ được đưa đến tenant nào. Chọn đúng ứng dụng nhưng sai workspace có thể khiến bạn sửa một phạm vi khác, kiểm tra nhầm kết quả hoặc tạo thay đổi không đi theo luồng triển khai dự kiến.

Sau bài học này, bạn có thể:

- Phân biệt workspace trong SAP Central Business Configuration, deployment target và hệ thống đích đang mở trên trình duyệt.
- Chọn workspace dựa trên nhiệm vụ, loại workspace và quan hệ với tenant, thay vì chỉ dựa vào tên dễ nhớ.
- Kiểm tra liên kết bằng thông tin định danh và bằng chứng từ cả phía CBC lẫn hệ thống đích.
- Tách trạng thái đã gán target, đã truy cập được và đã triển khai/kích hoạt thành công.
- Nhận diện tình huống cần dừng để xác minh quyền, provisioning hoặc liên kết sai trước khi cấu hình.

Bài tập sử dụng các tên và mã quy ước để học cách đối chiếu. Chúng không phải tài khoản, địa chỉ hay kết quả kiểm thử của một hệ thống SAP thực tế.

## 1. Workspace là ngữ cảnh cấu hình cần chọn trước khi làm việc

SAP Central Business Configuration, viết tắt là CBC, cung cấp ngữ cảnh để xác định phạm vi nghiệp vụ, cấu trúc tổ chức và các hoạt động cấu hình của giải pháp. Workspace là không gian làm việc mà bạn đang thực hiện các hoạt động đó.

Điều quan trọng không chỉ là “đã đăng nhập CBC”. Bạn còn phải trả lời được:

1. Tôi đang ở workspace nào?
2. Workspace này phục vụ nhiệm vụ đánh giá hay triển khai nào?
3. Nó được gán tới tenant nào của hệ thống nào?
4. Trạng thái hiện tại có phù hợp với việc tôi chuẩn bị thực hiện không?

Trong giao diện CBC, phần trên hiển thị workspace hiện tại. Khu vực Overview và danh sách Activities cho biết hoạt động và trạng thái; Settings cung cấp các thông tin thiết lập liên quan. Đây là những nơi nên đọc lại ngữ cảnh trước khi mở một hoạt động cấu hình. [SAP Learning – Introduction SAP Central Business Configuration](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/introduction-sap-central-business-configuration_f56a3702-6956-406f-aed8-d0ee03d6007f).

Ví dụ, một chuyên gia mua hàng đang cần kiểm tra cấu hình cho luồng sẽ được vận chuyển sang hệ thống kiểm thử. Nếu họ mở nhầm workspace dùng để chuẩn bị môi trường cho phát triển mở rộng, danh sách hoạt động vẫn có thể trông quen thuộc. Sự quen thuộc của màn hình không chứng minh đúng nơi cần làm việc.

## 2. Phân biệt các đối tượng thường bị gọi chung là “hệ thống”

| Đối tượng | Ý nghĩa khi kiểm tra | Không nên suy ra |
|---|---|---|
| Workspace trong CBC | Ngữ cảnh chứa phạm vi và hoạt động cấu hình mà bạn đang chọn | Tên có chữ “DEV” tự chứng minh đúng tenant |
| Loại workspace | Mục đích như Evaluation hoặc Implementation | Mọi workspace cùng loại có cùng target |
| Deployment target | Đích cụ thể được gán cho workspace để nhận nội dung | Đã gán là đã triển khai xong |
| System | Hệ thống trong landscape có vai trò được dự án xác định | Mọi tenant trong cùng system dùng cho cùng công việc |
| Tenant hoặc client liên quan | Phạm vi kỹ thuật cụ thể bên trong bối cảnh hệ thống cần làm việc | Chỉ biết số client là nhận diện đủ toàn bộ môi trường |
| URL đang mở | Điểm truy cập mà trình duyệt đang dùng | Đăng nhập thành công là đúng đích của workspace |
| Chứng từ hoặc dữ liệu nghiệp vụ | Bằng chứng kết quả của một luồng cụ thể | Một chứng từ ở tenant khác chứng minh cấu hình hiện tại đã đúng |

SAP mô tả deployment target là một system tenant chuyên biệt của giải pháp được gán. Các target được cung cấp sẵn trong danh sách theo việc provisioning và loại workspace; một target chỉ được gán cho một workspace. Không tự tạo một URL rồi coi đó là cách thiết lập quan hệ CBC với tenant. [SAP Learning – Introducing SAP Central Business Configuration](https://learning.sap.com/courses/configuring-sap-s-4hana-cloud-public-edition-manufacturing-production-planning/introducing-sap-central-business-configuration_a82cfd4f-8221-460f-8563-e3aad1d09e8e).

### 2.1. Tên hiển thị hữu ích nhưng chưa đủ làm định danh

Một dự án có thể đặt các tên gần giống nhau:

- VN – Implementation.
- VN – Implementation – Development.
- VN – Evaluation.
- VN – Implementation – Previous.

Nếu chỉ đọc vài chữ đầu, người dùng dễ chọn sai. Hơn nữa, tên có thể được sửa để dễ quản lý. Vì vậy, ngoài tên, cần ghi mã định danh nếu giao diện cung cấp, loại workspace và target thực tế.

Tương tự, hai tenant có thể cùng mang số client 100 nhưng thuộc hai hệ thống khác nhau. Ngược lại, cùng một development system có thể có các tenant khác vai trò. Một định danh vận hành cần ghép đủ bối cảnh, không lấy một thành phần đơn lẻ làm kết luận.

Có thể dùng bộ thông tin:

**Nhiệm vụ → workspace → loại workspace → deployment target → system/tenant → vai trò môi trường.**

Mỗi mũi nối phải có bằng chứng. Không đi tắt từ nhiệm vụ đến một tab trình duyệt chỉ vì tab ấy từng được dùng hôm trước.

## 3. Đặt quan hệ workspace–target vào đúng landscape

### 3.1. Trường hợp 3-system landscape

Trong hướng dẫn triển khai 3-system landscape, SAP mô tả hai Implementation workspaces cho các tenant của development system: một nối với customizing tenant, một nối với development tenant. Tài liệu học tập sử dụng client 100 cho customizing tenant và client 80, thường viết 080, cho development tenant. Việc thiết lập phạm vi, tổ chức và cấu hình được thực hiện riêng cho từng workspace. [SAP Learning – Setting up the Implementation Workspaces](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/setting-up-the-implementation-workspaces_d7a9b791-d8a5-424b-ae47-1d24f35cd2f1).

Để tránh nhầm lẫn, hãy phân biệt:

- **Development system:** tên của một hệ thống trong landscape.
- **Customizing tenant của development system:** tenant phục vụ phần cấu hình theo thiết kế tương ứng.
- **Development tenant của development system:** tenant phục vụ bối cảnh phát triển tương ứng.

Cả hai tenant đều nằm trong development system nhưng không thể dùng thay thế nhau cho mọi công việc.

Đặc biệt, SAP xác nhận business configuration được thực hiện trong development tenant 080 không được vận chuyển sang test và production như cấu hình từ customizing tenant 100. Với các hoạt động cấu hình thuộc luồng này, cần dùng đúng customizing tenant để đưa cấu hình sang test. Không suy từ việc “lưu được cấu hình” rằng nó đã nằm trên tuyến vận chuyển cần thiết. [SAP KBA 3563680 – Transport request released from development tenant but not visible in test tenant](https://userapps.support.sap.com/sap/support/knowledge/en/3563680).

Hình dung quan hệ cho một nhiệm vụ cấu hình nghiệp vụ trong ví dụ 3-system:

**Workspace triển khai cấu hình → customizing tenant của development system → các bước vận chuyển thích hợp → test → production.**

Quan hệ đầu tiên là liên kết CBC với tenant nhận nội dung. Các bước tiếp theo là vòng đời vận chuyển và triển khai của thay đổi. Chọn workspace không thay thế các bước ấy.

Bài học này không hướng dẫn thực hiện transport. Mục tiêu là xác nhận bạn đang tạo thay đổi tại nguồn đúng trước khi bước sang phần vận chuyển.

### 3.2. Không áp dụng nguyên xi sơ đồ này cho mọi landscape

Hướng dẫn CBC phân biệt 2-system landscape và 3-system landscape, bao gồm khác biệt về workspace, deployment target và quản lý hệ thống. Vì vậy, cần xác định landscape đang dùng trước khi đọc hướng dẫn thao tác. Không yêu cầu một target phải là customizing tenant của development system nếu bạn đang đối chiếu một quy trình 2-system khác. [SAP Help – SAP Central Business Configuration](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/5acc842d42f24657894779063d4c5360.html?locale=en-US).

Ngoài các workspace cơ bản, môi trường của dự án có thể có thêm ngữ cảnh phục vụ những khả năng khác. Danh sách dài hơn ví dụ minh họa không tự động là lỗi. Cần đối chiếu danh mục môi trường và hướng dẫn áp dụng cho release thực tế, thay vì đếm workspace rồi kết luận.

## 4. Chuẩn bị một bảng đối chiếu trước khi chọn

Trước một phiên cấu hình quan trọng, người thực hiện nên có thông tin mục tiêu từ kế hoạch môi trường và phân công của dự án. Đây là dữ liệu để đối chiếu, không phải các giá trị đoán từ tên URL.

| Trường cần biết | Ví dụ quy ước | Nguồn xác nhận nên dùng |
|---|---|---|
| Nhiệm vụ | Kiểm tra cấu hình mua hàng để đưa sang test | Yêu cầu công việc và phạm vi được giao |
| Landscape | 3-system | Hồ sơ landscape đang áp dụng |
| CBC environment | CBC của dự án triển khai A | Thông tin truy cập đã cấp cho dự án |
| Workspace dự kiến | IMPL-A-CFG | Danh mục workspace của dự án |
| Loại workspace | Implementation | Chi tiết workspace |
| Deployment target dự kiến | TARGET-A-CFG | Chi tiết gán target và hồ sơ môi trường |
| System dự kiến | DEV-A | Thông tin hệ thống được cấp |
| Tenant/client dự kiến | Customizing tenant, 100 | Hồ sơ tenant và thông tin thực tế trong hệ thống |
| Giai đoạn/trạng thái | Product-Specific Configuration theo kế hoạch | Hoạt động và trạng thái hiện tại trong CBC |
| Người xác nhận khi lệch | Phụ trách cấu hình hoặc quản trị môi trường | Phân công trách nhiệm của dự án |

Các mã ở cột ví dụ chỉ có ý nghĩa trong ca học tập. Trên hệ thống thật, dùng định danh mà hệ thống cung cấp và tên đã được dự án thống nhất.

### 4.1. Tách giá trị dự kiến khỏi giá trị quan sát

Không điền bảng dự kiến bằng cách chép lại màn hình rồi kết luận hai bên khớp. Nếu mọi giá trị mong đợi đều lấy từ tab đang mở, bảng chỉ ghi nhận hiện trạng; nó chưa xác minh bạn đang ở đúng nơi.

Nên có hai cột làm việc riêng:

| Nội dung | Dự kiến từ nhiệm vụ/hồ sơ | Quan sát tại thời điểm kiểm tra | Kết luận |
|---|---|---|---|
| Workspace | IMPL-A-CFG | IMPL-A-CFG | Khớp tên; tiếp tục kiểm tra target |
| Vai trò target | Customizing | Development | Không khớp, dừng trước thay đổi |
| System | DEV-A | DEV-A | Cùng system chưa giải quyết được sai tenant |
| Client | 100 | 080 | Không khớp |
| Lịch sử triển khai | Đã có lần triển khai cần đối chiếu | Chưa xác minh | Chưa đủ kết luận |

Trong ví dụ này, workspace mang tên đúng nhưng target sai vai trò. Tên không thể thay thế quan hệ gán thực tế.

## 5. Chọn workspace và kiểm tra lại ngữ cảnh hiện hành

### 5.1. Đăng nhập lần đầu và chuyển workspace

Theo hướng dẫn CBC, sau lần đăng nhập đầu, người dùng chọn hoặc tạo workspace. Với workspace đã có và người dùng được phép truy cập, có thể dùng menu cuối dòng để chọn Switch Workspace. Khi chuyển từ một phiên đang mở, sử dụng Settings → Switch Workspace rồi chọn đúng dòng. [SAP Help – Working with Workspaces](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/02023ac8950b4b989a7bab5d9ac5b518.html).

Quy trình thực hiện nên gồm:

1. Mở đúng CBC environment từ thông tin truy cập của dự án.
2. Xác định workspace cần dùng từ bảng đối chiếu.
3. Trong danh sách, đọc đủ tên, loại và thông tin nhận diện có sẵn.
4. Chuyển sang workspace đã xác nhận.
5. Đọc lại workspace hiện tại ở giao diện sau khi chuyển.
6. Kiểm tra giai đoạn và hoạt động phù hợp với nhiệm vụ.
7. Mở thông tin deployment target để kiểm tra liên kết trước khi sửa.

Không dùng Create New Workspace để giải quyết việc không thấy workspace dự kiến. Workspace có thể đã tồn tại nhưng tài khoản chưa được cấp quyền, đang ở CBC environment khác hoặc có tên hiển thị khác. Tạo mới sẽ tạo thêm một ngữ cảnh cần quản lý mà chưa xử lý nguyên nhân.

### 5.2. Cẩn thận với workspace mặc định và tab mới

CBC có tùy chọn mở workspace trong tab mới. SAP lưu ý workspace mở theo cách này không được đặt làm mặc định; khi tải lại trang bằng F5, workspace mặc định được hiển thị. Vì vậy cần đọc lại workspace sau khi mở tab, tải lại hoặc tiếp tục một phiên cũ. [SAP Help – Working with Workspaces](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/02023ac8950b4b989a7bab5d9ac5b518.html).

Một thói quen hữu ích là kiểm tra lại bộ ba **workspace – target – nhiệm vụ** ngay trước hành động ghi thay đổi. Thói quen này đặc biệt có giá trị khi:

- Bạn so sánh nhiều workspace trong các tab.
- Bạn quay lại tab sau cuộc họp hoặc sau khi máy ngủ.
- Bạn vừa tải lại trang hoặc đăng nhập lại.
- Bạn mở đường dẫn từ tài liệu cũ.
- Bạn chia sẻ màn hình và người khác hướng dẫn chuyển ngữ cảnh.

Không dựa hoàn toàn vào tiêu đề tab, màu giao diện hoặc vị trí cửa sổ. Những dấu hiệu đó hỗ trợ thao tác nhưng chưa chứng minh ngữ cảnh hiện tại.

### 5.3. Khi không thấy workspace cần dùng

Hãy kiểm tra theo thứ tự:

1. Đúng CBC environment và đúng tài khoản chưa?
2. Bộ lọc hoặc tìm kiếm có đang che kết quả không?
3. Tên hoặc mô tả workspace trong hồ sơ có được cập nhật không?
4. Người quản lý có xác nhận workspace đã tồn tại không?
5. Tài khoản có đúng vai trò và quyền truy cập workspace không?

Quyền thực hiện nhiệm vụ trong CBC phụ thuộc vai trò. SAP mô tả Program Manager có phạm vi thực hiện qua các workspace, trong khi Project Manager thực hiện trong các workspace được gán; bảng quyền cũng tách quyền tạo workspace, gán target và thực hiện hoạt động cấu hình. Vì thế, thấy một màn hình không có nghĩa được phép thực hiện mọi hành động trên đó. [SAP Help – Standard Roles and Authorizations for Business Configuration](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/2c6051e1ad32425c981dae29b8cf598d.html).

Khi cần nhờ hỗ trợ, gửi workspace dự kiến, CBC environment, tài khoản đang dùng và hiện tượng quan sát. Không tự tăng quyền rộng để thử xem workspace có xuất hiện hay không.

## 6. Kiểm tra deployment target từ phía CBC

### 6.1. Đọc chi tiết gán hiện tại

Tại vùng Deployment Target của workspace, đối chiếu các thông tin mà giao diện cung cấp, chẳng hạn:

- Tên và định danh target.
- Vai trò hệ thống hoặc tenant.
- URL của hệ thống đích.
- Workspace đang gắn với target.
- Trạng thái gán và trạng thái triển khai liên quan.
- Lịch sử triển khai nếu đã phát sinh.

Không phải release nào cũng trình bày cùng cột hoặc cùng vị trí. Nếu chưa thấy một trường quan trọng, dùng chi tiết target, trợ giúp tại chỗ và hồ sơ hệ thống để bổ sung. Không tự suy giá trị còn thiếu.

Cần đặc biệt kiểm tra hai loại nhầm lẫn:

| Nhầm lẫn | Vì sao dễ xảy ra | Cách phát hiện |
|---|---|---|
| Đúng system nhưng sai tenant | Hai target có tên gần nhau, cùng thuộc development system | So vai trò tenant và client/định danh tenant |
| Đúng tenant role nhưng sai system | Nhiều dự án hoặc nhiều môi trường đều có customizing tenant | So mã hệ thống, URL và hồ sơ môi trường |
| Đúng tên workspace nhưng target không đúng | Tên được đặt theo mục đích nhưng gán thực tế khác | Đọc quan hệ gán hiện tại |
| Đúng target nhưng sai thời điểm đánh giá | Lịch sử cũ đang được dùng để chứng minh thay đổi mới | So thời gian, deployment ID và nội dung thay đổi |

### 6.2. Trường hợp chưa gán target

SAP cung cấp hoạt động Assign Deployment Target; người có quyền chọn Assign, kiểm tra danh sách target rồi gán target phù hợp. Hoạt động này có quyền riêng và là điều kiện cần trước khi hoàn tất Define Scope. Danh sách có chế độ Available và All để hỗ trợ xem tình trạng các target. [SAP Help – Assigning a Deployment Target](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/95fd314987594c85a9cdbe604b808919.html?locale=en-US&state=PRODUCTION&version=SHIP3.0).

Trước khi gán, phải kiểm tra target đó đúng nhiệm vụ và còn có thể được gán. Một mục xuất hiện trong All chưa chứng minh nó đang rảnh cho workspace hiện tại. Cũng không chọn bất kỳ target nào còn Available chỉ để hoàn thành hoạt động.

Nếu danh sách không có target dự kiến, phân loại nguyên nhân:

- Tenant đã được provisioning chưa?
- Đúng loại workspace chưa?
- Đúng CBC environment chưa?
- Target đã thuộc workspace khác chưa?
- Thông tin cung cấp hệ thống có đang chờ cập nhật hoặc cần quản trị kiểm tra không?

Không sửa phạm vi nghiệp vụ, tạo thêm workspace hoặc chọn một target gần giống để bù cho một đích chưa có. Vấn đề cần giải quyết là liên kết môi trường.

### 6.3. Đừng coi việc đổi target là cách chuyển ngữ cảnh hằng ngày

Chuyển workspace là chọn một không gian làm việc khác. Đổi gán target là sửa quan hệ triển khai. Hai việc có hậu quả khác nhau.

Hướng dẫn CBC về Deployment Target Details nêu giới hạn đổi hoặc gỡ target trước khi hoàn tất Define Scope; không được coi quan hệ ấy là tùy ý thay lại sau các mốc đã xác nhận. Khi gặp nhu cầu đổi, kiểm tra hướng dẫn áp dụng cho release và trạng thái thật trước khi hành động. [SAP Help – SAP Central Business Configuration, Deployment Target Details and Deployment History](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=35).

Đổi tên target cũng không chuyển dữ liệu sang một tenant khác. Nếu tên mới ghi “Customizing” mà định danh vẫn trỏ tới development tenant, quan hệ kỹ thuật chưa được sửa.

## 7. Xác minh từ phía hệ thống đích

Kiểm tra trong CBC mới cho biết quan hệ được khai báo. Bạn còn cần đối chiếu tenant thực tế được mở khi truy cập đích.

### 7.1. Kiểm tra định danh sau khi điều hướng

Sử dụng đường dẫn hệ thống đã được cấp hoặc chức năng điều hướng phù hợp với giai đoạn. Sau khi mở:

1. Đọc URL đầy đủ ở mức cần thiết để so với hồ sơ môi trường.
2. Kiểm tra thông tin system và tenant/client bằng thông tin hệ thống hoặc cách nhận diện đã được quản trị dự án xác nhận.
3. Đối chiếu vai trò môi trường: starter, development, test hay production; nếu là development system, phân biệt tenant cụ thể.
4. Xác minh tài khoản và quyền cần cho việc kiểm tra.
5. Ghi lại thời điểm cùng workspace xuất phát.

Không sửa trực tiếp tham số trên URL để “chuyển sang client mong muốn” rồi coi đó là đã thay liên kết trong CBC. Cách truy cập một tenant và quan hệ gán của workspace là hai thứ cần kiểm tra riêng.

Đăng nhập thành công chỉ cho biết tài khoản truy cập được nơi vừa mở. Bạn có thể có quyền vào nhiều tenant. Ngược lại, không truy cập được cũng chưa chứng minh gán target sai; có thể thiếu quyền phía đích hoặc gặp vấn đề xác thực.

### 7.2. Đọc lịch sử triển khai đúng mục đích

Nếu đã có triển khai, lịch sử là cầu nối quan trọng giữa workspace và kết quả phía đích. Đối chiếu lần triển khai liên quan theo mã định danh, thời gian, loại triển khai, trạng thái và mô tả. Không chọn một dòng thành công bất kỳ để chứng minh thay đổi mới đã có mặt.

Trong 3-system landscape, SAP hướng dẫn từ Deployment Target/Deployment History điều hướng đến Display Business Configuration Stagings ở S/4HANA Cloud Public Edition để xem chi tiết. Việc xem này cần điều kiện gán target, hoàn tất scoping và quyền phía S/4HANA tương ứng. Tài liệu cũng phân biệt staging của CBC được hoàn tất tự động và Customer staging cần được hoàn tất theo bước thủ công; trạng thái Activation in Progress cần được giải thích theo phần việc còn lại. [SAP Help – Checking the Deployment Details (3-System Landscape)](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/b46fe517414f47299c3ff0b8921dc2d0.html).

Bài học này chỉ yêu cầu xác minh và ghi nhận. Không đánh dấu hoàn tất một bước Customer staging khi chưa thực hiện và kiểm tra công việc của bước đó.

### 7.3. Khi Go to Deployment Target bị mờ

Nút bị mờ không đủ để kết luận target sai hoặc kết nối hỏng. SAP ghi nhận trường hợp workspace chưa có Deployment History thì nút Go to Deployment Target chưa được bật; nút trở nên khả dụng khi đã có lịch sử triển khai tương ứng. [SAP KBA 3675320 – Button Go to Deployment Target is greyed](https://userapps.support.sap.com/sap/support/knowledge/en/3675320).

Do đó, cần hỏi: workspace đang ở trước lần triển khai đầu hay sau đó? Có lịch sử triển khai chưa? Hoạt động triển khai đã được thực hiện đến đâu? Sau khi xác định giai đoạn, mới kiểm tra quyền hoặc vấn đề kỹ thuật khác nếu hiện tượng vẫn không phù hợp.

Không thực hiện một lần triển khai chỉ để làm nút sáng lên. Hành động triển khai cần căn cứ phạm vi, dữ liệu và kế hoạch đã chuẩn bị.

## 8. Bốn mức kết luận về liên kết và khả năng sử dụng

| Mức kết luận | Bằng chứng cần có | Chưa chứng minh |
|---|---|---|
| Đã chọn đúng workspace | Workspace hiện tại khớp nhiệm vụ và hồ sơ | Target đúng hoặc nội dung đã triển khai |
| Đã gán đúng target | Định danh system/tenant và quan hệ gán khớp | Tài khoản truy cập được, triển khai thành công |
| Truy cập được đúng tenant | Thông tin thực tế phía đích khớp và tài khoản truy cập được | Nội dung mới đã được kích hoạt |
| Nội dung triển khai liên quan được xác minh | Lần triển khai đúng được đối chiếu, trạng thái và phần việc được giải thích | Quy trình nghiệp vụ và bút toán đã được kiểm thử đầy đủ |

Kết luận cần đúng với mục tiêu kiểm tra. Nếu nhiệm vụ chỉ là xác nhận trước cấu hình, có thể hoàn tất phần đó khi workspace và target đúng, còn các trạng thái sau được ghi rõ chưa phát sinh. Không cần giả tạo một lịch sử triển khai để bảng trông đủ.

Nếu nhiệm vụ là xác minh sau triển khai, chỉ kiểm tra quan hệ gán là thiếu. Khi đó phải đối chiếu chính lần triển khai liên quan và kết quả phía đích.

Với SAP Functional, khả năng sử dụng nghiệp vụ còn cần các bước tiếp theo: kiểm tra dữ liệu chủ, thực hiện luồng phù hợp, đối chiếu chứng từ và kết quả kế toán hoặc chi phí. Liên kết đúng là điều kiện nền tảng; nó chưa thay thế kiểm thử mua hàng, bán hàng, tài chính, sản xuất hoặc logistics.

## 9. Các tình huống minh họa độc lập

### Ca A — Hai workspace cùng thuộc một development system

Một nhiệm vụ yêu cầu cấu hình quy trình mua hàng để vận chuyển sang test. Hồ sơ môi trường của ca ghi:

| Workspace | Loại | System quy ước | Tenant role | Client |
|---|---|---|---|---:|
| IMPL-ORION-CFG | Implementation | DEV-ORION | Customizing | 100 |
| IMPL-ORION-EXT | Implementation | DEV-ORION | Development | 080 |

Người thực hiện đang ở IMPL-ORION-EXT và nhận xét: “Đều là DEV-ORION nên làm ở đây cũng được.”

Nhận xét thiếu định danh tenant và tuyến thay đổi. Với yêu cầu cấu hình sẽ vận chuyển sang test theo ca này, phải đối chiếu workspace gắn customizing tenant. Cần chuyển sang IMPL-ORION-CFG, đọc lại target và trạng thái trước khi sửa.

Không đổi target của IMPL-ORION-EXT sang client 100 chỉ để giữ nguyên tab hiện tại. Workspace thứ hai có mục đích riêng; việc đổi quan hệ gán không phải giải pháp thay cho chọn đúng workspace.

Kết luận cần ghi: chọn workspace nào, target nào được xác minh, bằng chứng system/client và nhiệm vụ nào sẽ được thực hiện tại đó.

### Ca B — Mở tab mới rồi tải lại trang

Một chuyên gia mở workspace Evaluation trong tab mới để đối chiếu quy trình. Workspace mặc định của họ là Implementation. Họ nhấn F5 rồi định sửa phạm vi với suy nghĩ vẫn đang ở Evaluation.

Bước cần làm là đọc workspace hiện tại sau tải lại, kiểm tra target và dừng thay đổi nếu ngữ cảnh khác dự kiến. Không lấy tên tab do người dùng nhớ từ trước làm bằng chứng.

Nếu đã ghi thay đổi, trước hết xác định chính xác thay đổi nào, ở workspace nào và có bước triển khai nào phát sinh chưa. Báo lại người chịu trách nhiệm để chọn cách khắc phục theo trạng thái. Không tự xóa hàng loạt hoặc thực hiện thêm thay đổi để “đưa màn hình về như cũ”.

### Ca C — Workspace đúng, chưa có target

Một workspace Implementation mới đã được xác nhận đúng mục đích. Hoạt động Assign Deployment Target chưa hoàn tất, danh sách Available không có target dự kiến.

Các kết luận có căn cứ:

- Workspace đã được chọn đúng nhưng chưa đủ điều kiện xác nhận liên kết.
- Chưa có bằng chứng target dự kiến sẵn sàng để gán.
- Cần kiểm tra provisioning, loại workspace và quan hệ gán hiện có với người quản trị.

Các kết luận thiếu căn cứ:

- “CBC lỗi nên tạo workspace khác.”
- “Chọn target nào còn trống cũng được.”
- “Đổi tên một target khác cho giống hồ sơ.”
- “Không có target tức tài khoản SAP S/4HANA bị khóa.”

Thông tin bàn giao cần nêu target mong đợi và danh sách/trạng thái quan sát, không chỉ nói “không kết nối được”.

### Ca D — Đã gán và truy cập được nhưng chưa kích hoạt xong

Workspace và tenant đều khớp. Lần triển khai liên quan có dấu thời gian đúng, nhưng chi tiết vẫn cho thấy phần Customer staging đang Activation in Progress.

Không kết luận “đã hoàn tất cấu hình” chỉ vì đăng nhập được hệ thống đích. Cần xác định công việc khách hàng còn lại theo tài liệu và trách nhiệm của dự án. Khi hoàn tất đúng phần việc, kiểm tra trạng thái lại, rồi mới thực hiện các bước kiểm thử nghiệp vụ tương ứng.

Nếu chưa đủ quyền xem chi tiết, ghi rõ chưa xác minh được trạng thái và nhờ người có quyền cung cấp bằng chứng. Không đổi quan hệ target để tìm một tenant có màn hình dễ truy cập hơn.

## 10. Ghi bằng chứng và bàn giao

Một bản ghi ngắn nhưng đủ kiểm chứng có thể dùng bảng sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mục đích | Xác minh trước cấu hình hay kiểm tra sau triển khai |
| Thời điểm | Ngày, giờ và múi giờ khi đọc trạng thái |
| CBC environment | Định danh hoặc URL truy cập theo quy tắc của dự án |
| Workspace | Tên, loại, mã định danh nếu có |
| Target | Tên và định danh thực tế |
| System/tenant | Vai trò, mã system, client/tenant đã xác minh |
| Phương pháp đối chiếu | Hồ sơ mục tiêu, chi tiết CBC và thông tin phía đích |
| Trạng thái | Gán, truy cập, triển khai và kích hoạt; ghi riêng |
| Lần triển khai liên quan | Deployment ID, thời gian và mô tả nếu có |
| Kết luận | Đạt, chưa đủ bằng chứng hoặc lệch ở trường nào |
| Việc còn lại | Người chịu trách nhiệm và điều kiện kiểm tra tiếp |

Không ghi mật khẩu, mã xác thực hoặc thông tin bí mật vào bằng chứng. Chỉ cần các định danh và trạng thái phục vụ đối chiếu; ảnh chụp nên thể hiện rõ ngữ cảnh mà không chứa dữ liệu không cần thiết.

### Ví dụ kết luận đạt trước cấu hình

> Đã đối chiếu nhiệm vụ cấu hình mua hàng với workspace IMPL-ORION-CFG. Workspace loại Implementation, target thuộc customizing tenant 100 của DEV-ORION theo hồ sơ môi trường. Thông tin phía đích khớp. Phiên hiện tại đủ bằng chứng để tiếp tục hoạt động cấu hình được giao; chưa kết luận về một thay đổi mới chưa phát sinh.

### Ví dụ kết luận chưa đạt

> Workspace đang mở đúng tên IMPL-ORION-CFG nhưng target quan sát thuộc development tenant 080, khác hồ sơ yêu cầu customizing tenant 100. Chưa thực hiện thay đổi. Cần người phụ trách xác minh quan hệ gán và trạng thái của workspace trước khi tiếp tục.

Kết luận thứ hai xác định chính xác điểm lệch. Nó hữu ích hơn câu “SAP không hoạt động” vì người tiếp nhận biết phải kiểm tra liên kết tenant.

## 11. Bài tập tự thực hành

Các ca sau độc lập với các ví dụ ở trên. Hãy đưa ra quyết định và bằng chứng cần bổ sung trước khi xem gợi ý.

### Bài 1 — Chọn workspace cho cấu hình vận chuyển

Một dự án 3-system giao bạn cấu hình nghiệp vụ sẽ được chuyển sang test. Danh mục môi trường ghi:

| Workspace | Loại | System | Tenant role | Client |
|---|---|---|---|---:|
| EVAL-LUNA | Evaluation | STARTER-LUNA | Starter Customizing | 100 |
| IMPL-LUNA-C | Implementation | DEV-LUNA | Customizing | 100 |
| IMPL-LUNA-D | Implementation | DEV-LUNA | Development | 080 |

1. Workspace nào phù hợp với nhiệm vụ?
2. Vì sao chỉ nhìn client 100 là chưa đủ?
3. Sau khi chọn, cần đọc lại những thông tin nào trước khi sửa?

### Bài 2 — Tên đúng nhưng quan hệ khác hồ sơ

Bạn đã chọn workspace có tên đúng theo yêu cầu. CBC hiển thị target của system DEV-BETA, nhưng hồ sơ nhiệm vụ yêu cầu DEV-ALPHA. Cả hai đều là customizing tenant 100.

1. Có thể tiếp tục vì đúng tenant role và client không?
2. Việc đổi tên workspace hoặc target có giải quyết được điểm lệch không?
3. Nêu nội dung tối thiểu cần gửi người phụ trách môi trường.

### Bài 3 — Nút điều hướng bị mờ

Một workspace vừa được tạo, đã gán đúng target nhưng chưa triển khai lần đầu. Go to Deployment Target đang bị mờ, Deployment History chưa có dòng nào.

1. Hiện tượng có đủ chứng minh kết nối sai không?
2. Cần kiểm tra gì trước khi mở sự cố kỹ thuật?
3. Có nên triển khai ngay chỉ để bật nút không?

### Bài 4 — Hai mức trạng thái

Bạn có bằng chứng target đúng, truy cập đúng tenant và tài khoản xem được trang chủ. Đồng nghiệp muốn ghi “triển khai hoàn tất” nhưng bạn chưa đối chiếu lịch sử và kích hoạt.

1. Bạn có thể kết luận được đến mức nào?
2. Cần thêm bằng chứng nào để đánh giá triển khai?
3. Nếu triển khai hoàn tất, điều đó đã chứng minh quy trình bán hàng và công nợ đúng chưa?

### Bài 5 — Workspace không xuất hiện

Danh mục dự án có workspace Implementation, đồng nghiệp cùng dự án nhìn thấy nhưng bạn không thấy. Bạn đã xác nhận đúng CBC environment.

1. Những kiểm tra nào cần làm trước khi tạo mới?
2. Vì sao việc đồng nghiệp thấy workspace có giá trị trong chẩn đoán?
3. Có nên tự xin vai trò cao nhất để giải quyết nhanh không?

## 12. Gợi ý tự đối chiếu

### Bài 1

Workspace phù hợp là **IMPL-LUNA-C**, vì đúng loại Implementation, đúng development system và gắn customizing tenant của tuyến cấu hình cần dùng.

Client 100 cũng xuất hiện trong starter system nên riêng số client không đủ nhận diện. Cần đối chiếu workspace, target, system, tenant role và thông tin thực tế phía đích. Sau chuyển workspace, đọc lại tên hiện tại, giai đoạn và liên kết trước hành động ghi.

### Bài 2

Chưa thể tiếp tục. System không khớp dù tenant role và client giống nhau. Đổi tên chỉ đổi nhãn, chưa chứng minh thay đổi đúng quan hệ kỹ thuật.

Cần gửi nhiệm vụ, workspace hiện tại, target quan sát, system/tenant dự kiến và thực tế, thời điểm kiểm tra, trạng thái liên quan và xác nhận chưa thực hiện thay đổi. Người phụ trách cần xác minh hồ sơ có sai hay gán target có sai trước khi chọn cách xử lý.

### Bài 3

Chưa đủ để kết luận kết nối sai. Việc chưa có lịch sử phù hợp với một nguyên nhân đã được SAP mô tả cho nút bị mờ.

Cần kiểm tra đúng workspace, trạng thái gán, giai đoạn và tình trạng chưa triển khai. Không triển khai chỉ để làm nút khả dụng. Chỉ triển khai khi các nội dung và điều kiện của bước triển khai đã được chuẩn bị theo nhiệm vụ.

### Bài 4

Có thể kết luận đã gán đúng target và truy cập được đúng tenant. Chưa đủ kết luận lần triển khai liên quan hoàn tất.

Cần đối chiếu deployment ID, thời gian, loại/nội dung triển khai cùng trạng thái triển khai và kích hoạt phía đích. Ngay cả khi hoàn tất, quy trình bán hàng vẫn cần kiểm thử dữ liệu chủ, chứng từ và kết quả công nợ theo kịch bản. Trạng thái kỹ thuật không thay thế bằng chứng nghiệp vụ.

### Bài 5

Kiểm tra tài khoản, bộ lọc, tên workspace, vai trò và việc được gán vào workspace; nhờ người quản lý xác nhận phạm vi quyền phù hợp.

Đồng nghiệp nhìn thấy là bằng chứng workspace có khả năng đã tồn tại trong environment đó, giúp ưu tiên kiểm tra quyền hoặc điều kiện hiển thị thay vì tạo mới. Tuy nhiên vẫn phải đối chiếu đúng workspace, không chỉ một tên gần giống.

Không lấy quyền cao nhất làm cách xử lý mặc định. Cần quyền phù hợp với công việc và đúng phạm vi được phân công.

## 13. Kiểm tra nhanh trước hành động ghi

Trước khi lưu cấu hình hoặc xác nhận một hoạt động, hãy tự đối chiếu:

- Nhiệm vụ và landscape đã rõ.
- CBC environment và workspace hiện tại khớp hồ sơ.
- Loại workspace phù hợp với mục đích.
- Target thực tế khớp system, tenant role và định danh cần dùng.
- Không nhầm customizing tenant với development tenant chỉ vì cùng development system.
- Trạng thái cho phép thực hiện công việc; quyền CBC và quyền phía đích được kiểm tra riêng.
- Sau đổi tab, tải lại hoặc đăng nhập lại, ngữ cảnh đã được đọc lại.
- Kết luận không vượt quá bằng chứng về gán, truy cập, triển khai và kích hoạt.

Chọn đúng workspace và xác minh liên kết tạo điểm xuất phát đáng tin cậy cho công việc SAP Functional. Từ điểm xuất phát đó, các thay đổi và kết quả kiểm chứng mới có thể được gắn đúng với hệ thống, tenant, chứng từ và phạm vi nghiệp vụ cần triển khai.
