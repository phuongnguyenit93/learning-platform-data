# Xác định phạm vi cấu hình của SAP S/4HANA Cloud Public Edition theo phiên bản và hệ thống được cấp

Một hướng dẫn cấu hình Public Edition chỉ áp dụng khi sản phẩm, release, landscape và vai trò hệ thống phù hợp. Có một ứng dụng trong tài liệu không chứng minh hệ thống đào tạo đã có phạm vi đó; có quyền mở ứng dụng cũng không chứng minh người học được phép thay đổi mọi thiết lập.

SAP functional cần xác định **khả năng sản phẩm nào có liên quan, phạm vi nào được chọn và triển khai, công cụ nào áp dụng cùng những tác vụ nào thực hiện được trên hệ thống được cấp**. Đây là bước nền để cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics bằng dữ liệu, chứng từ cùng bút toán.

Bài học hướng dẫn cách lập hồ sơ phạm vi và đưa ra kết luận có bằng chứng. Các định danh hệ thống, mã tổ chức và số liệu minh họa là giả định học tập; chúng không phải thông tin của một tenant thật hay yêu cầu thay đổi một hệ thống cụ thể.

## 1. Phạm vi cấu hình được quyết định bởi nhiều lớp

Không dùng một câu “Public Edition có chức năng này” để kết luận có thể cấu hình ngay. Cần phân biệt:

| Lớp | Câu hỏi | Bằng chứng cần tìm |
|---|---|---|
| Định danh sản phẩm | Đúng SAP S/4HANA Cloud Public Edition hay sản phẩm/edition khác? | Thông tin môi trường và hồ sơ được cấp |
| Release và nội dung | Phần mềm và nội dung quy trình/cấu hình đang ở mức nào? | Thông tin hệ thống, trạng thái content và tài liệu tương ứng |
| Khả năng sản phẩm | Release này cung cấp chức năng nào, với điều kiện gì? | Feature Scope Description, product help và thông tin thay đổi |
| Quyền sử dụng | Thành phần/chức năng có thuộc quyền sử dụng được xác nhận không? | Hồ sơ thương mại hoặc xác nhận của người có trách nhiệm |
| Phạm vi giải pháp | Quốc gia, quy trình và tổ chức nào được chọn? | Scope và thiết kế của dự án/workspace |
| Trạng thái triển khai | Phạm vi và cấu hình đã tới hệ thống đích chưa? | Trạng thái deployment/transport và đọc lại đích |
| Quyền và vai trò hệ thống | Người học được xem, cấu hình hay kiểm thử ở đâu? | Tác vụ được giao, quyền và loại môi trường |
| Sẵn sàng nghiệp vụ | Dữ liệu chủ cùng các điều kiện giao dịch đã đủ chưa? | Ca kiểm thử cùng kết quả thực tế |

Các lớp bổ sung cho nhau. Một tài liệu chức năng không xác nhận quyền sử dụng, trạng thái scope không xác nhận dữ liệu chủ và một log triển khai thuận lợi không thay thế kiểm thử nghiệp vụ.

Ví dụ, Feature Scope Description của Public Edition mô tả các tính năng cùng các lưu ý về subscription bổ sung và điều kiện landscape đối với một số phần. Đây là nguồn đọc khả năng/điều kiện, không phải bản xác nhận hợp đồng của một doanh nghiệp cụ thể. [Nguồn: Feature Scope Description Public Edition 2602, phần About this document](https://help.sap.com/doc/7c9e0bbbd1664c2581b2038a1c7ae4b3/2602.500/en-US/FSD_CE2602.pdf).

Tài liệu 2602 ở liên kết là một ví dụ được cố định theo release, không phải yêu cầu chọn 2602 cho mọi môi trường. Khi thực hành, chọn bản tương ứng hệ thống đã được cấp.

## 2. Lập hồ sơ môi trường trước khi tìm activity

Một hồ sơ ngắn cần trả lời:

```text
Tên sản phẩm/edition:
Định danh hệ thống và tenant/ngữ cảnh được cấp:
Vai trò môi trường: starter, sandbox, development, test, quality hoặc loại khác.
Release phần mềm đã xác nhận:
Phiên bản/trạng thái nội dung liên quan nếu có:
Landscape và công cụ cấu hình áp dụng:
Workspace/project và deployment target nếu có:
Quốc gia/ngôn ngữ/phạm vi tổ chức:
Tài khoản, tác vụ được giao và giới hạn:
Nguồn xác nhận, người phụ trách, thời điểm:
Các phần chưa được cấp/chưa xác nhận:
```

Dùng thông tin được hệ thống cung cấp và hồ sơ quản trị/lớp học. Nếu tài khoản không có quyền xem thông tin release hoặc scope, lấy xác nhận có nguồn từ người phụ trách; không suy release từ hình dạng giao diện.

Không ghi mật khẩu hoặc mã xác thực vào hồ sơ. Định danh cần đủ để phân biệt môi trường nhưng không cần công khai dữ liệu truy cập nội bộ ngoài phạm vi cần thiết.

### Một URL chưa đủ mô tả phạm vi

Đường dẫn cho biết nơi truy cập, nhưng còn cần vai trò hệ thống và các nguồn cấu hình liên quan. Có thể người học chỉ được cấp test tenant để chạy quy trình; project CBC hoặc môi trường duy trì cấu hình do nhóm khác phụ trách.

Không tự kết luận thiếu công cụ cấu hình là lỗi tài khoản. Hệ thống được cấp có thể được thiết kế chỉ phục vụ một phần hoạt động học tập.

## 3. Xác định landscape và nơi được thực hiện cấu hình

SAP phân biệt landscape hai hệ thống và ba hệ thống trong Public Edition. Landscape quyết định công cụ cấu hình và vòng đời nội dung, nên phải xác nhận từ môi trường thay vì đoán theo số URL bạn được nhìn thấy. [Nguồn: SAP Help — System Landscapes and Configuration](https://help.sap.com/docs/PRODUCT_ID/b249d650b15e4b3d9fc2077ee921abd0/852cf30803324eaebccdd08b4c948846.html).

| Landscape | Vai trò chính ở mức khái quát | Công cụ cấu hình cần xác nhận |
|---|---|---|
| Ba hệ thống | Development, test và production tách vai trò | SAP Central Business Configuration cùng các ứng dụng liên quan theo phạm vi |
| Hai hệ thống | Quality kết hợp cấu hình/kiểm thử, sau đó production | SAP Central Business Configuration hoặc Manage Your Solution tùy cài đặt |

Các tenant và khả năng bổ sung cần đọc theo release cùng cấu trúc thực tế. Không coi bảng khái quát này là danh sách đầy đủ của mọi môi trường hoặc mọi lựa chọn mở rộng.

Trong landscape ba hệ thống, tài liệu SAP nêu CBC kết nối với development; nội dung được đưa sang test/production theo cơ chế transport tương ứng. Vì vậy, được cấp test không đồng nghĩa có thể duy trì mọi cấu hình vận chuyển được trực tiếp ở test. [Nguồn: SAP Help — System Landscapes in Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/aa60b129af7b4ce8ae052618c8315d29.html?locale=en-US).

### System, tenant và workspace không cùng ý nghĩa

- Hệ thống/tenant là nơi chạy, giữ dữ liệu hoặc có vai trò triển khai tương ứng.
- Workspace/project trong công cụ cấu hình tổ chức hoạt động cùng nội dung của một phạm vi.
- Deployment target xác định nơi nội dung được triển khai.

Một workspace có tên đúng chưa chứng minh target đúng. Một tenant có giao diện giống nơi khác chưa chứng minh dữ liệu/cấu hình giống nhau.

### Khi chỉ có một hệ thống đào tạo

Một hệ thống được cấp riêng cho lớp học không tự mô tả toàn bộ landscape của khách hàng. Có thể đó là sandbox, demo, starter hoặc môi trường được chuẩn bị để thực hành một số tác vụ.

Ghi chính xác: được xem gì, được tạo dữ liệu/giao dịch gì, có được cấu hình không và có môi trường đích để kiểm transport hay không. Nếu chỉ có một nơi thực hành, phần chuyển môi trường có thể được học bằng hồ sơ/bằng chứng mẫu thay vì giả định đã thao tác được trên hệ thống khác.

## 4. Phân biệt release phần mềm với nội dung quy trình/cấu hình

Hai môi trường cùng nhãn release phần mềm chưa chắc đã có cùng nội dung và trạng thái triển khai.

Tài liệu SAP cho landscape ba hệ thống phân biệt nâng cấp phần mềm với cập nhật/nâng cấp configuration content. Một khả năng đòi nội dung mới chỉ có thể được kiểm đúng khi nội dung cần thiết đã đến môi trường kiểm thử. [Nguồn: SAP Help — Overview of Software and Content Upgrade](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/638379d9db2847989d56836d91b31906.html?locale=en-US&state=PRODUCTION&version=2608.07).

Khi điều tra khác biệt, cần ghi:

| Chiều | Cần xác nhận |
|---|---|
| Phần mềm | Release/mức cập nhật thực tế của môi trường |
| Reference content liên quan | Phiên bản và trạng thái theo công cụ được cung cấp |
| Scope | Quy trình/quốc gia đã chọn và xác nhận |
| Deployment/transport | Nội dung nào đã đến tenant/hệ thống mục tiêu |
| Cấu hình khách hàng | Giá trị cụ thể và phiên bản thay đổi |
| Mở rộng/tích hợp | Các phần bổ sung mà chức năng đang phụ thuộc |

Không coi “nâng cấp xong” là bằng chứng mọi quy trình mới đã sẵn sàng. Cũng không tự kích hoạt thêm scope để tìm một ứng dụng trước khi xác nhận yêu cầu và trạng thái nội dung.

## 5. Đọc phạm vi sản phẩm đúng phiên bản

### 5.1. Tài liệu nào trả lời câu hỏi nào?

| Câu hỏi | Nguồn cần đọc |
|---|---|
| Sản phẩm cung cấp chức năng gì? | Feature Scope Description đúng release |
| Chức năng được thêm/sửa hoặc có điều kiện mới không? | What's New và tài liệu thay đổi đúng bản |
| Quy trình chuẩn chạy theo những bước nào? | Nội dung quy trình/test script đúng giải pháp, release và quốc gia |
| Activity cấu hình nào được cung cấp? | Configuration help và danh mục activity của môi trường |
| Ứng dụng có điều kiện triển khai/quyền nào? | Trợ giúp ứng dụng cùng tài liệu IAM liên quan |
| API hoặc tích hợp nào phù hợp? | Tài liệu kịch bản/interface đúng phiên bản |
| Dự án đã chọn sử dụng ra sao? | Scope, thiết kế và quyết định được quản lý của dự án |

Một tài liệu triển khai không thuộc Public Edition không được dùng để tự suy rằng đường IMG hoặc tùy chọn thay đổi tương tự sẽ được mở tại đây.

### 5.2. Kiểm tra bộ lọc tài liệu

Trước áp dụng, xem tên sản phẩm, release, quốc gia/ngành, loại landscape, điều kiện trước và giới hạn. Ghi link cùng phiên bản đang chọn, phần tài liệu và ngày kiểm tra.

Nhãn “Latest” có thể thay đổi theo thời gian. Tài liệu ngày cập nhật mới cũng có thể vẫn là bản cho release cũ. Phạm vi được quyết định bởi phiên bản được mô tả, không chỉ ngày xuất bản.

Không tự điền số activity hoặc scope item từ trí nhớ nếu chưa xác nhận. ID giúp định danh, nhưng chỉ hữu ích khi đúng bối cảnh cùng ý nghĩa của môi trường.

## 6. Xác nhận scope đã chọn và đã triển khai

Trong CBC khi áp dụng, scope liên quan đến quốc gia/vùng và các business scenario/bundle phù hợp. Tài liệu SAP mô tả hoạt động xác định scope cùng các điều kiện như deployment target và việc tính ra những activity liên quan. [Nguồn: SAP Help — Defining Scope](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/3c391b7b79604a608e02d4914f6b1fbf/36afd912a1a944e2ab1b07e3de2c1ed3.html?locale=en-US).

Functional cần phân biệt:

1. Quy trình có trong khả năng sản phẩm cho điều kiện đang xét.
2. Quy trình thuộc phạm vi dự án và được chọn tại workspace phù hợp.
3. Scope/nội dung liên quan đã được triển khai thành công vào đích.
4. Các giá trị chi tiết, dữ liệu chủ và điều kiện giao dịch đã đủ.
5. Quy trình đã được kiểm thử theo yêu cầu.

Một trạng thái Completed trong activity có thể mô tả một bước quản lý đã được hoàn tất. Không mặc định nó là bằng chứng nghiệp vụ đã chạy đúng mọi nhánh.

### 6.1. Country/region là điều kiện thật

Danh mục quy trình và activity có thể khác theo quốc gia. Một hoạt động bản địa hóa của nước A không tự có ở scope nước B, dù tên nghiệp vụ tổng quát giống nhau.

Khi tài liệu hướng dẫn một ví dụ nước khác, phân biệt phần phương pháp dùng chung với các giá trị và điều kiện chỉ áp dụng nước đó. Không dùng một mã quốc gia khác để làm activity xuất hiện nếu đề bài yêu cầu phạm vi hiện tại.

### 6.2. Không xác nhận scope chỉ để thử màn hình

Các lựa chọn phạm vi có thể có ràng buộc sau xác nhận. Tài liệu CBC nêu có những lựa chọn không thể xóa sau khi scope đã được xác nhận và có các quyết định cần thực hiện từ giai đoạn ban đầu. Vì vậy, xem scope khác với xác nhận/thay đổi scope. [Nguồn: SAP Help — các lưu ý trong Defining Scope](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/3c391b7b79604a608e02d4914f6b1fbf/36afd912a1a944e2ab1b07e3de2c1ed3.html?locale=en-US).

Trong một bài chỉ yêu cầu khảo sát, dừng ở đọc và ghi kết luận. Khi được giao thay đổi, trước hết làm rõ phạm vi mục tiêu, tác động, điều kiện công cụ và cách kiểm chứng theo quy trình lớp học/dự án.

## 7. Định vị hoạt động cấu hình thực sự được cung cấp

### 7.1. CBC trong môi trường áp dụng

Xác nhận đúng workspace/project và deployment target. Tìm activity theo tên hoặc ID đã được xác nhận, mở documentation và đi theo liên kết tới môi trường đích tương ứng.

Deployment target không chỉ là mô tả. SAP có hoạt động riêng để gán target cho workspace và quy định quyền thực hiện trong bối cảnh CBC. Nếu người học không có tác vụ đó, lấy bằng chứng từ người phụ trách thay vì tự tìm một target khác để tiếp tục. [Nguồn: SAP Help — Assigning a Deployment Target](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/95fd314987594c85a9cdbe604b808919.html?locale=en-US&state=PRODUCTION&version=SHIP3.0).

Khi sang ứng dụng S/4HANA, kiểm tra lại tenant/ngữ cảnh. Quyền truy cập CBC và quyền trên hệ thống nghiệp vụ không nên được mặc định giống nhau.

### 7.2. Manage Your Solution khi được triển khai

Nếu landscape sử dụng cách này, mở Configure Your Solution, chọn phạm vi/local version phù hợp và tìm configuration item/activity theo tài liệu môi trường.

Không coi việc không có CBC trong tài khoản là bằng chứng lỗi nếu cài đặt dùng Manage Your Solution. Ngược lại, không ép một hướng dẫn Manage Your Solution cũ vào hệ thống được quản lý bằng CBC.

SAP có hướng dẫn xác định công cụ theo landscape và các ví dụ truy cập activity tương ứng. [Nguồn: SAP Learning — Applying Configurations to Public Edition](https://learning.sap.com/courses/introducing-sourcing-and-procurement-and-organizational-structure/applying-configurations-to-sap-s-4hana-cloud-public-edition-system_afa2b171-7807-4442-86a3-15b29b184ba3).

### 7.3. Implementation Activities và quyền chỉnh sửa

Trong landscape và phiên bản phù hợp, Implementation Activities hỗ trợ tìm, xem và thực hiện activity tùy môi trường. Không phải mọi activity đều có đầy đủ các chức năng log, upload/download, so sánh hoặc transport. [Nguồn: SAP Help — Implementation Activities](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/fe4686281202408aae726952988d9c51.html).

Một activity hiển thị nhưng chỉ xem được tại test có thể là hành vi đúng. Muốn thay đổi, xác định nơi duy trì cùng vòng đời của chính loại cấu hình đó.

Một số thiết lập được phân loại là current settings và cần duy trì tại từng hệ thống theo cơ chế được cung cấp, thay vì chuyển như cấu hình thông thường. Không suy mọi thiết lập ở test đều bị cấm sửa hoặc đều được phép sửa. [Nguồn: SAP Learning — product-specific configuration và current settings](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

## 8. Phân biệt giới hạn công cụ với thiếu quyền

| Hiện tượng | Các khả năng cần kiểm tra |
|---|---|
| Không thấy activity | Sai release/country/scope, sai công cụ hoặc thiếu nội dung quyền |
| Thấy nhưng không mở được | Quyền, trạng thái workspace/đích hoặc điều kiện hoạt động |
| Mở được nhưng chỉ xem | Loại môi trường, loại cấu hình hoặc phạm vi quyền |
| Có nút sửa nhưng lưu lỗi | Dữ liệu không hợp lệ, phụ thuộc, quyền ghi hoặc ràng buộc vòng đời |
| Cấu hình xong nhưng quy trình không chạy | Triển khai, dữ liệu chủ, ngày/kỳ, trạng thái, quyền giao dịch hoặc tích hợp |

Không cấp thêm một vai trò rộng chỉ để xem liệu lỗi biến mất. Người phụ trách IAM cần kiểm đúng activity và tác vụ, trong khi functional cung cấp môi trường, scope cùng thông báo.

Cũng không kết luận sản phẩm không hỗ trợ chỉ từ việc tài khoản học viên không thấy activity. Tài khoản có thể chỉ được cấp để chạy quy trình, không cấu hình.

Khi cần hỗ trợ, gửi định danh activity, môi trường, tài khoản theo quy tắc chia sẻ, scope/quốc gia, hành động và thông báo. Không gửi mật khẩu hoặc mã xác thực.

## 9. Lập ma trận phạm vi công việc trên hệ thống được cấp

Ví dụ học viên được cấp test tenant TRN-T trong một landscape ba hệ thống. CBC cùng customizing tenant do giảng viên hoặc nhóm cấu hình quản lý. Đây là tình huống giả định, không phải hạn chế chung của mọi tài khoản test.

| Công việc | Học viên có thể thực hiện theo đề | Phần cần bằng chứng từ nơi khác |
|---|---|---|
| Nhận diện release/ngữ cảnh | Xem thông tin được cung cấp, ghi hồ sơ | Xác nhận quản trị nếu giao diện không đủ |
| Xem configuration activity | Theo quyền xem được giao | Phạm vi activity không thấy do tài khoản hoặc scope |
| Sửa cấu hình vận chuyển được | Không thuộc phần thao tác của học viên ở test trong ví dụ | Bản ghi nguồn, gói và trạng thái triển khai |
| Duy trì current settings | Chỉ những activity và tác vụ được giao cụ thể | Phân loại activity và giá trị mục tiêu |
| Tạo dữ liệu chủ thử | Được tạo/mở rộng các đối tượng mẫu theo đề nếu có quyền | Những phần do nhóm dữ liệu chuẩn bị |
| Chạy giao dịch | Mua/nhận/hóa đơn mẫu đã được cấp | Kế toán hoặc log ngoài quyền xem |
| Kiểm transport giữa môi trường | Đọc hồ sơ/log được cấp | Không tự tuyên bố đã thực hiện nếu không có quyền/hệ thống |

Phạm vi thao tác được ghi rõ giúp hoàn thành phần có thể làm và xác định phần bằng chứng cần bổ sung. Không cần dừng toàn bộ học tập vì chưa được cấp CBC nếu bài còn có phần đọc cấu hình và kiểm quy trình hợp lệ.

## 10. Tình huống: tài liệu có activity, hệ thống test chỉ đọc

### 10.1. Dữ kiện ban đầu

Nhóm muốn thay một quy tắc kiểm soát mua hàng. Người học thấy activity trong tài liệu Public Edition và mở được ở TRN-T, nhưng không sửa được.

Hồ sơ xác nhận:

- TRN-T là test tenant của landscape ba hệ thống, đúng Public Edition và đúng release được ghi cho bài.
- Quy trình thuộc scope đã triển khai tại TRN-T.
- Activity thuộc cấu hình được quản lý từ nguồn, không phải current setting của ca.
- Học viên có quyền xem và kiểm thử; nhiệm vụ là phân tích cùng đề xuất bản sửa.
- Nội dung tại customizing tenant cùng gói triển khai được nhóm cấu hình cung cấp để đối chiếu.

Kết luận: chỉ đọc tại TRN-T trong phạm vi này không phải bằng chứng thiếu khả năng sản phẩm. Phương án đúng là làm rõ yêu cầu, giá trị trước/sau, dependencies và tiêu chí; nhóm được giao cấu hình thực hiện tại nơi nguồn rồi triển khai để kiểm tại test.

Không tự tìm một ứng dụng khác để sửa cùng bảng hoặc đề nghị mở quyền production chỉ vì test không cho sửa.

### 10.2. Những gì functional vẫn phải làm

- Xác nhận activity thật sự điều khiển hành vi mục tiêu.
- Đọc documentation, khóa và phạm vi ảnh hưởng.
- So giá trị nguồn với đích và trạng thái triển khai.
- Chuẩn bị dữ liệu, ca đúng/ca sai cùng kỳ vọng.
- Ghi khoảng trống và phương án có thể kiểm tra.
- Sau bản sửa, chạy ca trong phạm vi được cấp và đối chiếu kết quả.

Không trình một đề xuất chỉ có câu “cần quyền sửa activity”. Trước hết xác định người học cần thực hiện công việc gì và hệ thống nào được thiết kế để làm việc đó.

## 11. Từ phạm vi cấu hình đến ca nghiệp vụ có thể kiểm chứng

Giả sử bài đã xác nhận scope mua nhập kho có định giá, tại C100/O100/P100/S001. Dữ liệu chuẩn bị:

| Dữ kiện | Giá trị |
|---|---:|
| Vật tư / nhà cung cấp | VT01 / NCC01, đủ dữ liệu theo phạm vi |
| Đơn vị / tiền tệ | Chiếc / VND |
| Lượng đặt | 100 chiếc |
| Giá mua/định giá giả định | 100.000 VND/chiếc |
| Lượng nhận | 40 chiếc |
| Hóa đơn đã ghi sổ | 30 chiếc, cùng giá |

Giả định không thuế, phí, ngoại tệ, chênh lệch giá, tồn đầu, xuất dùng, hủy hoặc nghiệp vụ khác. Giá trị nhận bằng lượng nhân giá; ngày/kỳ và quyền phù hợp. Tài khoản chỉ gọi theo chức năng, không ấn định số hiệu.

Kỳ vọng:

```text
Giá trị nhận = 40 × 100.000 = 4.000.000 VND.
Giá trị hóa đơn = 30 × 100.000 = 3.000.000 VND.
Lượng chưa nhận = 100 - 40 = 60 chiếc.
Lượng đã nhận chưa có hóa đơn = 40 - 30 = 10 chiếc.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận hàng | Hàng tồn 4.000.000 | GR/IR 4.000.000 |
| Hóa đơn mua | GR/IR 3.000.000 | Phải trả NCC01 3.000.000 |

Tồn là 40 chiếc trị giá 4.000.000 VND; GR/IR còn Có 1.000.000 VND và phải trả chưa thanh toán Có 3.000.000 VND.

Bộ số giúp xác nhận phạm vi mua–kho–kế toán, nhưng không tự chứng minh một quy tắc kiểm soát cụ thể. Nếu đang kiểm dung sai, chặn hoặc phê duyệt, phải bổ sung hành vi khi điều kiện không đạt và dữ liệu thử phù hợp.

Ví dụ “không vượt lượng đã nhận” có thể được thực hiện bằng các cơ chế có trạng thái khác nhau. Không tự viết kỳ vọng từ chối ghi sổ nếu thiết kế được xác nhận là ghi sổ nhưng chặn thanh toán. Cần chọn đúng hành vi của yêu cầu cùng khả năng được triển khai.

Không dùng số dư GR/IR còn 1.000.000 VND để kết luận scope chưa đủ; trong giả định này nó được giải thích bởi 10 chiếc chưa có hóa đơn.

## 12. Nhận diện khoảng trống đúng loại

| Kết quả khảo sát | Cách ghi kết luận |
|---|---|
| Khả năng có trong đúng release nhưng scope chưa chọn | Khoảng trống phạm vi; cần đánh giá bổ sung scope và điều kiện |
| Scope đã chọn nhưng chưa đến test | Khoảng trống triển khai/nội dung ở đích |
| Activity có nhưng giá trị chưa đáp ứng | Khoảng trống cấu hình chi tiết |
| Tài khoản không có tác vụ cần xem | Khoảng trống quyền theo công việc được giao |
| Quy trình cần thêm dữ liệu vật tư/đối tác | Khoảng trống dữ liệu chủ |
| Có thể đáp ứng qua quy trình chuẩn khác | Phương án nghiệp vụ cần được đánh giá với tiêu chí |
| Không có cấu hình được cung cấp cho yêu cầu | Chưa có phương án cấu hình chuẩn; đánh giá lựa chọn mở rộng/tích hợp được hỗ trợ hoặc điều chỉnh quy trình |
| Chỉ thấy trong roadmap/tài liệu tương lai | Chưa xác nhận khả năng ở môi trường hiện tại |

Không nhảy ngay từ “không thấy activity” sang yêu cầu phát triển. Cũng không hứa có thể sửa tùy ý như một môi trường Private Edition nếu Public Edition không cung cấp cách đó.

Một yêu cầu phải được mô tả bằng quy tắc, dữ liệu và kết quả để so phương án. Tên kỹ thuật của một trường không đủ nói chức năng nào bắt buộc phải có.

## 13. Starter/demo không chứng minh phạm vi vận hành

Môi trường khảo sát có thể có dữ liệu và nội dung để minh họa nhiều quy trình. Cấu hình, người dùng, tổ chức, quốc gia và mẫu giao dịch có thể khác hệ thống triển khai.

Khi dùng một demo làm tham khảo, ghi:

- Nó minh họa kết quả nghiệp vụ gì.
- Sản phẩm/release và điều kiện nào đã biết.
- Dữ liệu nào là mẫu, phần nào chưa có ở tenant được cấp.
- Có phần bổ sung/tích hợp nào tham gia không.
- Cần những bằng chứng gì để xác nhận khả năng tại đích.

Không chép mã công ty, vật tư hoặc activity ID từ ảnh demo vào bài thực hành mà chưa đối chiếu. Không suy một tài khoản demo có nhiều ứng dụng thì tài khoản nghiệp vụ thật cần được cấp toàn bộ những ứng dụng đó.

Nếu hệ thống được cấp chính là starter/demo, ghi đúng mục đích và phạm vi kết luận. Một ca ở đó chứng minh hành vi của môi trường mẫu đang xem, chưa chứng minh đã triển khai cho khách hàng.

## 14. Quản lý thay đổi release và nội dung trong hồ sơ phạm vi

Hồ sơ không nên chỉ lập một lần rồi dùng mãi. Cần xem lại khi:

- Phần mềm hoặc reference content thay đổi.
- Bổ sung scope, quốc gia hoặc tổ chức.
- Chuyển công cụ/landscape hoặc thêm tenant theo phương án được cung cấp.
- Đổi activity, ứng dụng hoặc khả năng mở rộng liên quan.
- Thay quyền, tích hợp hoặc dữ liệu làm ảnh hưởng ca.

Không mặc định mọi thay đổi release buộc cấu hình lại mọi activity. Dùng thông tin thay đổi để xác định phần liên quan, kiểm điều kiện và chọn ca hồi quy có lý do.

Giữ lịch sử hồ sơ để biết một kết luận áp dụng cho trạng thái nào. Ví dụ, “chưa triển khai vào test tại thời điểm T1” khác với “không được sản phẩm hỗ trợ”. Khi trạng thái thay đổi, cập nhật kết luận bằng bằng chứng mới.

## 15. Hồ sơ phạm vi có thể bàn giao

Một bộ hồ sơ gọn có thể gồm:

| Thành phần | Nội dung |
|---|---|
| Nhận diện | Product, edition, release, landscape và tenant/hệ thống |
| Nguồn cấu hình | Công cụ, workspace/project, target và vai trò nguồn/đích |
| Phạm vi nghiệp vụ | Quốc gia, quy trình, tổ chức cùng giả định |
| Hoạt động | Tên/ID đã xác nhận, documentation và phân loại vòng đời |
| Trạng thái | Đã chọn, triển khai, duy trì, kiểm thử hay còn thiếu |
| Trách nhiệm | Ai cấu hình, ai dữ liệu, ai kiểm chứng và ai cung cấp bằng chứng |
| Giao dịch thử | Đầu vào, trạng thái mong đợi, lượng/giá trị và chứng từ |
| Khoảng trống | Phần chưa đủ cùng bước tiếp theo và người phụ trách |

Liên kết một activity đến quy trình hoặc yêu cầu cụ thể. Một danh sách hàng trăm activity được export chưa có nghĩa đã xác định phạm vi cấu hình cần cho dự án.

Khi nhiệm vụ chỉ là khảo sát, hồ sơ cùng kết luận là đầu ra. Khi được giao triển khai tiếp, dùng hồ sơ để hoàn thiện bản sửa, phụ thuộc và kiểm chứng theo đúng hệ thống được cấp.

## 16. Bài tập tự đối chiếu

Bạn được cấp TRN-Q với quyền xem cấu hình và thực hành mua hàng. Người hướng dẫn cho biết đây là test của landscape ba hệ thống. Một tài liệu online đang ở Latest có activity A; tại TRN-Q bạn không tìm thấy A.

Chưa xác nhận:

- Release cụ thể của TRN-Q và phiên bản content liên quan.
- A có áp dụng cho quốc gia/scope của bài không.
- Activity A thuộc quyền xem được cấp không.
- Phạm vi liên quan đã tới TRN-Q chưa.
- A có là activity khác tên/ứng dụng ở phiên bản đang dùng không.

Hãy trả lời trước khi xem đối chiếu:

1. Có thể kết luận Public Edition không hỗ trợ A không?
2. Có nên tự xác nhận thêm scope hoặc tìm cách sửa trực tiếp ở test không?
3. Những thông tin nào cần thu trước?
4. Sau khi A được xác nhận là cấu hình vận chuyển được tại nguồn, học viên cần làm gì nếu chỉ có TRN-Q?
5. Cần bằng chứng gì để kết luận quy trình đã sẵn sàng thay vì chỉ activity xuất hiện?

### Tự đối chiếu

Chưa thể kết luận không hỗ trợ. Cần hoàn tất nhận diện release/content, tài liệu đúng phiên bản, quốc gia/scope, công cụ, trạng thái triển khai cùng quyền ứng với tác vụ.

Không tự thay scope hoặc tìm đường ghi trực tiếp để làm activity xuất hiện. Scope có vòng đời và ràng buộc; test trong mô hình được giao không tự là nơi thay mọi cấu hình vận chuyển được.

Học viên có thể đọc thiết kế, chuẩn bị dữ liệu/ca, ghi giá trị mục tiêu và nhận bằng chứng nguồn–transport từ nhóm phụ trách. Sau triển khai, đọc lại đích và thực hiện ca nghiệp vụ theo quyền được giao.

Bằng chứng sẵn sàng phải gồm dữ liệu chủ, tổ chức, quyền/ngày/kỳ phù hợp, chứng từ được tạo đúng tham chiếu, trạng thái xử lý và số lượng/giá trị cùng bút toán liên quan. Activity xuất hiện chỉ xác nhận một phần điều kiện truy cập/khả năng.

## 17. Tiêu chí hoàn tất xác định phạm vi

Bạn cần chỉ rõ đang cấu hình hoặc kiểm thử sản phẩm/release nào, trên loại hệ thống nào, bằng công cụ nào và cho quy trình/tổ chức nào. Mỗi phần phải có trạng thái cùng bằng chứng; các giới hạn của tài khoản hoặc hệ thống được cấp được nêu riêng với giới hạn của sản phẩm.

Kết quả này giúp functional chọn đúng hoạt động, triển khai theo vòng đời phù hợp và viết kỳ vọng kiểm thử có căn cứ. Khi chứng từ, lượng, giá trị và trạng thái ở môi trường đích khớp với yêu cầu trong phạm vi đã xác nhận, mới có cơ sở nói cấu hình đó đáp ứng được quy trình của bài hoặc dự án.