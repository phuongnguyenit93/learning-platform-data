# Tổ chức transport hoặc cơ chế chuyển cấu hình phù hợp nền tảng

Một thay đổi cấu hình chỉ hoàn tất khi đến đúng môi trường, đi cùng các điều kiện cần thiết và tạo ra kết quả nghiệp vụ đã thống nhất. Việc lưu thành công ở hệ phát triển chưa chứng minh hệ kiểm thử có cùng thiết lập. Import không báo lỗi cũng chưa chứng minh chứng từ mua hàng, bán hàng, sản xuất hoặc kế toán được xử lý đúng.

Trong SAP Functional, tổ chức chuyển cấu hình là nối quyết định nghiệp vụ với vòng đời triển khai: nhận diện nền tảng, phân loại nội dung, kiểm soát phạm vi và phụ thuộc, chuyển bằng công cụ phù hợp, rồi đối chiếu cấu hình, dữ liệu chủ, chứng từ và bút toán tại đích. Bài học phân biệt ECC, SAP S/4HANA on-premise hoặc Private Edition dùng CTS cổ điển với SAP S/4HANA Cloud Public Edition. Tên ứng dụng, quyền và quy tắc chi tiết phải được xác nhận theo release cùng landscape thực tế.

Sau bài học, người học cần lập được một gói thay đổi có thể bàn giao: cái gì được chuyển, cái gì phải chuẩn bị riêng, ai thực hiện, thứ tự nào được phép và bằng chứng nào xác nhận quy trình hoạt động.

## 1. Bắt đầu bằng hồ sơ nền tảng và đích nhận

Trước khi tạo request, ghi rõ hệ nguồn và hệ đích. Không dùng các tên gọi “cloud”, “DEV” hoặc “test” làm thông tin duy nhất: môi trường cloud có thể thuộc những mô hình triển khai khác nhau; một hệ thống cũng có thể có nhiều client hoặc tenant.

| Thông tin cần xác nhận | Câu hỏi thực hành | Sai lệch cần ngăn ngừa |
|---|---|---|
| Sản phẩm, edition, release | ECC hay S/4HANA? On-premise, Private Edition hay Public Edition? | Dùng hướng dẫn của nền tảng khác |
| Landscape | Có những hệ nào, vai trò từng hệ là gì? | Nhầm nơi cấu hình với nơi chỉ kiểm thử |
| Client hoặc tenant | Nguồn ghi thay đổi và đích chạy test cụ thể là gì? | Import đúng system nhưng kiểm tra nhầm client |
| Môi trường cấu hình | IMG, Central Business Configuration hay công cụ được hỗ trợ nào? | Tìm thay đổi trong sai kênh ghi nhận |
| Loại nội dung | Business configuration, key-user extension, developer extension hay dữ liệu? | Đưa nội dung vào sai loại gói chuyển |
| Tuyến chuyển và quyền | Ai được release, import, forward và nghiệm thu? | Gói đã xuất nhưng chưa có người nhận |
| Lịch vận hành | Có nâng cấp, khóa thay đổi, job hoặc đóng kỳ liên quan không? | Kiểm thử trên môi trường đang biến động |

Với Public Edition, xác nhận riêng mô hình hai hệ thống (2SL) hay ba hệ thống (3SL). SAP mô tả 2SL có môi trường cấu hình dựa trên SAP Central Business Configuration hoặc Manage Your Solution tùy cài đặt; 3SL tách Development, Test và Production, với CBC gắn với Development. Không áp nguyên hướng dẫn customizing tenant của 3SL cho mọi hệ Public Edition. Tham khảo [SAP Learning: Choosing the System Landscape Type](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/choosing-the-system-landscape-type_b60e440b-5e23-400e-9b73-0840ae21a977).

Một hồ sơ minh họa: “S/4HANA Private Edition, tuyến CTS do đội vận hành quản lý; nguồn DEV/client 110; kiểm thử QAS/client 210; Production/client 310; thay đổi MM–FI áp dụng cho company code 1000 và plant 1000”. Các mã này không phải cấu trúc client bắt buộc của SAP.

Nếu chưa xác định được đích nhận hoặc loại nội dung, chưa đủ cơ sở để quyết định cách chuyển. Người Functional cần làm rõ với quản trị nền tảng trước khi ghi thêm thay đổi vào một request được đề xuất sẵn.

## 2. Phân biệt thay đổi nghiệp vụ với vật chứa kỹ thuật

Một yêu cầu nghiệp vụ có thể cần nhiều gói kỹ thuật. Ngược lại, một request có thể chứa việc của nhiều người. Cần duy trì liên kết giữa hai lớp thay vì coi số transport là toàn bộ tài liệu thay đổi.

| Khái niệm | Ý nghĩa trong kế hoạch triển khai | Bằng chứng cần giữ |
|---|---|---|
| Yêu cầu thay đổi | Mục tiêu nghiệp vụ và phạm vi được chấp nhận | Quy tắc trước/sau, đơn vị tổ chức, tình huống ảnh hưởng |
| Request hoặc collection | Đơn vị chứa nội dung theo cơ chế nền tảng | ID, loại, chủ sở hữu, nội dung và đích |
| Task trong request | Phần ghi nhận công việc của người tham gia | Người thực hiện và nội dung được ghi nhận |
| Release hoặc export | Hoàn tất bước phát hành/xuất ở nguồn | Trạng thái và log xuất |
| Import | Xử lý gói tại một đích xác định | Hệ, client/tenant, thời điểm và log |
| Kích hoạt hoặc hậu xử lý | Bước bổ sung mà loại đối tượng yêu cầu | Trạng thái hoạt động và kết quả xử lý |
| Nghiệm thu Functional | Chứng minh kết quả của phiên bản đã chuyển | Giá trị tại đích, dữ liệu test, chứng từ và bút toán |

Trong CTS cổ điển, người thực hiện thường có task bên dưới request. Release task và release request cha là hai bước khác nhau; hoàn tất task chưa đồng nghĩa request đã được xuất và import tại QAS. Tham khảo thủ tục tại [SAP Learning: Customizing Procedure](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-procedure-1).

Khi cập nhật tiến độ, viết trạng thái đầy đủ: “request B đã export; chưa import QAS/210”, hoặc “đã import QAS/210; MM đã đọc lại cấu hình; FI chưa xác nhận bút toán”. Câu “đã transport” thiếu thông tin để người khác biết bước nào thực sự hoàn thành.

## 3. Chọn cơ chế theo loại nội dung và nền tảng

### 3.1. ECC và S/4HANA dùng CTS cổ điển

Customizing phụ thuộc client thường được ghi vào Customizing request; thay đổi repository và Customizing liên client thuộc Workbench request theo cơ chế đối tượng. Không phân loại chỉ theo chức danh: thay đổi do Functional thực hiện vẫn có thể cần Workbench. Xem [SAP Help: Recording Customizing Changes](https://help.sap.com/docs/SAP_NETWEAVER_AS_ABAP_FOR_SOH_740/4a368c163b08418890a406d413933ba7/5738e0c74eb711d182bf0000e829fbfe.html?version=7.40.15).

SE09/SE10 là điểm quản lý request trong Transport Organizer ở các hệ dùng cơ chế này. SAP giới thiệu việc tạo, xem, phân tích và release request tại [Transport Requests for Customizing](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/transport-requests-for-customizing-1).

Khi bàn giao cho đội Basis hoặc quản lý phát hành, Functional cung cấp danh sách request đúng loại, đúng mục tiêu và tuyến được dự án hỗ trợ. Việc nhập tại đích thường được đội vận hành xử lý qua TMS theo thiết kế thực tế, chẳng hạn công cụ STMS ở landscape CTS cổ điển. Nhìn thấy request ở nguồn không chứng minh mọi đích đã nhận nội dung.

Bài học không hướng dẫn thiết lập transport domain, sửa route hoặc thay đổi client change options. Những lựa chọn đó cần chủ sở hữu nền tảng vì ảnh hưởng vượt quá một cấu hình nghiệp vụ. Functional cần hiểu đầu vào và đầu ra để phối hợp, đồng thời làm đúng quyền được giao.

### 3.2. Public Edition: nhận diện đúng kênh trong 3SL

Trong 3SL, các luồng điển hình là:

| Nội dung | Kênh phát hành ở nguồn | Kênh nhận tại đích |
|---|---|---|
| Business configuration từ CBC và fine-tuning | Export Customizing Transports | Import Collection, đúng loại collection |
| Key-user extensibility | Export Software Collection | Import Collection cho key-user extensibility |
| Developer extensibility | Release Workbench request trong ADT | Import Collection cho developer extensibility |

Các luồng được SAP trình bày tại [Processing Transports in SAP S/4HANA Cloud Public Edition](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/processing-transports-in-sap-s-4hana-cloud-public-edition_cb8abf97-aab1-4c3f-b5dc-b12bd8b2ad67).

Business configuration có cả nội dung phụ thuộc client và cross-client với kiểu kỹ thuật tương ứng. Business configuration, key-user extensibility và developer extensibility là những nhóm riêng; không gộp tùy ý các loại khác nhau thành một container. Xem [Describing Types of Transport Requests](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/describing-types-of-transport-requests_a62ec46a-cc56-4bb6-8124-89bda8bbaab4).

Ví dụ, một thay đổi biểu mẫu mua hàng có thể cần extension của mẫu và cấu hình chọn mẫu. Cách tổ chức phù hợp là liên kết các gói với cùng yêu cầu nghiệp vụ, ghi loại từng gói và quan hệ phụ thuộc. Không đưa mọi thứ vào software collection chỉ vì ứng dụng có chữ “Export”.

KBA trung tâm của SAP giới hạn phạm vi ở 3SL, lưu ý transport CBC tuân theo thứ tự deployment; các nhóm transport khác loại không thể merge tùy ý. Cần kiểm tra thêm điều kiện release và lịch nâng cấp trước khi chuyển. Xem [SAP KBA 3482742: Transport Management in S/4HANA Cloud](https://userapps.support.sap.com/sap/support/knowledge/en/3482742).

### 3.3. Tính đến transport mode và tự động hóa

Public Edition có Simple Transport Mode và Flexible Transport Mode. Mode ảnh hưởng tạo, export, import và forward; Flexible cho phép nhiều business configuration transport song song, làm tăng nhu cầu quản lý phụ thuộc. Khi hệ thống hạn chế số request mở, cần kiểm tra mode trước khi cho rằng ứng dụng lỗi. Xem [SAP KBA 3508741 về transport mode](https://userapps.support.sap.com/sap/support/knowledge/en/3508741).

Functional không nên tự thay mode chỉ để chia một yêu cầu thành nhiều request. Đây là quyết định vận hành landscape. Kế hoạch cần phù hợp cơ chế đang dùng và thể hiện phần chưa sẵn sàng để tránh phát hành nhầm.

Public Edition hỗ trợ tự động hóa import thông qua thiết lập của Import Collection. Kế hoạch phải ghi có automation hay không, lịch chạy và người theo dõi; “chưa bấm import” không luôn đồng nghĩa đích chưa đổi. SAP mô tả khả năng này tại [Processing Transports in SAP S/4HANA Cloud Public Edition](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/processing-transports-in-sap-s-4hana-cloud-public-edition_cb8abf97-aab1-4c3f-b5dc-b12bd8b2ad67).

## 4. Tổ chức đơn vị phát hành theo kết quả nghiệp vụ

Chọn phạm vi theo kết quả có thể kiểm thử. “Bổ sung mua nguyên liệu nhóm mới tại plant 1000” rõ hơn “các thay đổi MM tháng này”. Đơn vị phát hành nên đủ gọn để người nhận hiểu, đồng thời đủ đầy để không thiếu điều kiện tạo thành hành vi nghiệp vụ.

Không nhất thiết mỗi trường cấu hình có một request riêng. Tách quá nhỏ khiến người điều phối khó nhận ra quan hệ giữa các giá trị. Gộp mọi việc vào một request lớn khiến hạng mục chưa xong có thể chặn nhiều hạng mục khác, hoặc bị đưa sang đích cùng phần đã hoàn tất.

Để quyết định tách hay gộp, xét bốn câu hỏi:

1. Các thay đổi phục vụ cùng hành vi và cùng mốc triển khai không?
2. Chúng có thể kiểm thử độc lập và triển khai độc lập không?
3. Có dùng chung đối tượng hoặc khóa đang được người khác sửa không?
4. Nền tảng cho phép tổ chức theo cách dự kiến không?

Nếu không thể triển khai độc lập, phải thể hiện phụ thuộc dù công cụ buộc dùng nhiều gói. Nếu nội dung thuộc loại kỹ thuật khác, giữ nhiều gói và quản lý chúng trong cùng đợt phát hành nghiệp vụ. Khả năng merge của công cụ không phải tiêu chí duy nhất.

Mỗi gói cần tên mô tả mục đích, phạm vi tổ chức và mã yêu cầu, chẳng hạn “CR-MM-027 | nguyên liệu 3900 | plant 1000 | xác định tài khoản”. ID request trong hệ thống vẫn là định danh chính thức; tên dễ đọc giúp tránh chọn nhầm khi nhiều request cùng mở.

Khi nhiều người tham gia, thống nhất phần họ được thêm và thời điểm dừng thay đổi. Người phụ trách gói cần biết toàn bộ nội dung, kể cả phần không do mình cấu hình. Không release chỉ vì task của bản thân xong trong khi việc FI hoặc kỹ thuật vẫn đang dở.

## 5. Kiểm soát đối tượng, khóa và phiên bản xuất

Mô tả request đúng không bảo đảm mọi nội dung bên trong đúng. Cùng một hoạt động cấu hình có thể chứa nhiều dòng cho nhiều company code, plant hoặc tổ hợp quy tắc. Vì vậy, danh sách đối tượng phải được xem cùng phạm vi khóa.

Trong Customizing CTS, việc ghi nhận lưu khóa dòng; khi export, dữ liệu tương ứng được lấy theo trạng thái nguồn. Request không phải nhật ký trước/sau đầy đủ. Phải đối chiếu giá trị tại thời điểm phát hành, không chỉ ngày tạo task. Cơ chế được SAP giải thích tại [Transport Requests for Customizing](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/transport-requests-for-customizing-1).

| Điểm kiểm tra | Bằng chứng phù hợp | Ví dụ sai lệch |
|---|---|---|
| Đúng đối tượng | Hoạt động cấu hình và loại đối tượng | Có thêm đối tượng đang thử nghiệm |
| Đúng khóa | Tổ hợp khóa thực tế trong danh sách | Dòng cho plant khác cùng nằm trong gói |
| Đúng giá trị cuối | Giá trị nguồn đã được xác nhận | Người thứ hai sửa cùng khóa trước export |
| Thêm, sửa, xóa có chủ đích | Lý do cho từng nhóm thay đổi | Dòng bị xóa trong thử nghiệm vẫn được chuyển |
| Không bỏ sót | Liên kết yêu cầu và phụ thuộc | Có định nghĩa nhưng thiếu quan hệ gán |
| Đúng phiên bản đã test | Liên kết export, import và kết quả test | Đã test bản trước nhưng phát hành bản bổ sung |

Không xóa đối tượng khỏi request chỉ để làm danh sách “sạch” khi chưa biết việc đó được ghi nhận ở đâu. Nếu tổ chức lại, dùng thao tác được hỗ trợ, xác nhận quyền sở hữu và kiểm tra tính đầy đủ sau khi chuyển nội dung giữa các gói. Bỏ đối tượng khỏi danh sách chưa chắc hoàn nguyên thay đổi tại nguồn.

Với key-user extension, SAP hướng dẫn thêm các item cần thiết, dùng Check để tìm lỗi hoặc dependency thiếu, rồi xử lý trước export. Add Missing Items hỗ trợ bổ sung; người phụ trách vẫn cần xem phạm vi cuối. Xem [Transporting Key-User In-App Extensions](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/transporting-key-user-in-app-extensions_bea5683e-7dcc-434b-ab3e-19087079aa3f).

## 6. Tách nội dung được chuyển khỏi điều kiện chuẩn bị riêng

Transport cấu hình không phải bản sao hoàn chỉnh của môi trường nguồn. Phân loại từng hạng mục theo cơ chế thực của đối tượng; không mặc định dữ liệu đang thấy ở DEV sẽ có tại QAS sau import.

| Nhóm nội dung | Cách đưa vào kế hoạch | Xác minh tại đích |
|---|---|---|
| Cấu hình được ghi nhận | ID request/collection, đối tượng và khóa | Giá trị đúng phạm vi tổ chức |
| Repository hoặc extension | Gói kỹ thuật và phụ thuộc | Trạng thái hoạt động, khả năng sử dụng |
| Dữ liệu chủ | Phương pháp tạo, mở rộng hoặc phân phối được hỗ trợ | Đủ dữ liệu theo đơn vị tổ chức |
| Dữ liệu giao dịch thử | Kịch bản và chứng từ mới tại test | Số dư, kỳ và trạng thái phù hợp |
| Người dùng và quyền | Người phụ trách, tài khoản test, phạm vi quyền | Người nghiệp vụ thực hiện được các bước |
| Thiết lập riêng từng môi trường | Runbook theo đối tượng và hệ đích | Kết nối, endpoint, tham số hoặc current settings phù hợp |

Với G/L account, không khẳng định mọi phần dữ liệu luôn đi cùng Customizing hoặc luôn phải tạo thủ công. Xác định phần nào là cấu hình, phần nào là dữ liệu chủ, công cụ hỗ trợ và mức mở rộng theo chart of accounts/company code. Tiêu chí nghiệm thu vẫn là tài khoản dùng được đúng trong hệ đích.

Tương tự, number range không có quy tắc chung “tất cả transport” hay “tất cả làm tay”. Xem hướng dẫn đúng đối tượng để phân biệt định nghĩa, khoảng số, trạng thái hiện tại và current settings. Nếu phải làm riêng tại đích, ghi người thực hiện và bằng chứng; không xem đây là việc ngoài kế hoạch.

Chẳng hạn, cấu hình xác định tài khoản đã tới QAS nhưng material chưa mở rộng ở plant, G/L chưa sẵn sàng tại company code hoặc cost center hết hiệu lực ở ngày test. Các thiếu hụt này không được giải quyết bằng cách import lại vô điều kiện cùng request.

Với tích hợp, xác nhận endpoint đúng môi trường và điều kiện kết nối theo cơ chế thực tế. Kế hoạch không được bỏ sót cấu hình riêng của test. Việc thiết lập kết nối, lưu bí mật và cấp quyền cần chủ sở hữu tương ứng; không sao chép mặc định thông tin Production sang QAS.

## 7. Lập danh sách phụ thuộc và thứ tự thực hiện

Có hai nhóm phụ thuộc. Phụ thuộc kỹ thuật xuất hiện khi đối tượng cần một đối tượng khác. Phụ thuộc nghiệp vụ xuất hiện khi quy trình cần dữ liệu, quyền hoặc điều kiện vận hành mà công cụ transport không nhất thiết kiểm tra được.

Hệ thống có thể phát hiện quan hệ giữa hai đối tượng cấu hình nhưng không bảo đảm cost center phù hợp đã có hiệu lực tại ngày hạch toán. Kết quả kiểm tra dependency của công cụ là một đầu vào của kế hoạch, không phải toàn bộ kế hoạch.

Một dependency manifest có thể dùng cấu trúc sau:

| Mã | Hạng mục | Cơ chế | Phải xong trước | Người xác nhận | Bằng chứng tại đích |
|---|---|---|---|---|---|
| A | Cấu hình nền của nhóm mới | Gói đúng loại | B | Functional chủ quản | Giá trị nền tồn tại |
| B | Quy tắc dùng nhóm mới | Gói đúng loại | T1 | Functional thực hiện | Khóa và giá trị khớp |
| D1 | Dữ liệu chủ | Quy trình dữ liệu chủ | T1 | Data owner | Mã, phạm vi, hiệu lực hợp lệ |
| R1 | Quyền người dùng test | Quy trình quyền | T1 | Security owner | Thực hiện được thao tác |
| T1 | Test đầu cuối | Kịch bản tại đích | Nghiệm thu | Các nhóm nghiệp vụ | Chứng từ và đối chiếu |

“A trước B” không luôn có nghĩa hai lần import thủ công. Tùy cơ chế, có thể cần nhập cùng nhóm hoặc theo thứ tự được hỗ trợ. Điều cần giữ là trạng thái cuối và các bước xử lý đều đáp ứng phụ thuộc.

Public Edition kiểm soát overtaking và phụ thuộc đối tượng. Nếu A rồi B chứa cùng đối tượng, nhập B trước rồi A có thể đưa giá trị về phiên bản cũ. Công cụ có kiểm soát trình tự để hạn chế việc này; extension và cấu hình tham chiếu extension cũng có thể phụ thuộc nhau. Xem [Resolving Transport Dependencies](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/resolving-transport-dependencies_ddda732c-843d-45e7-9b59-1f2e0949ba14).

Không sắp request chỉ theo người yêu cầu hoặc nhãn “khẩn”. Nếu sửa cùng khóa, xác nhận thứ tự phiên bản và trạng thái ở từng đích. Bản sửa gấp có thể cần đồng bộ về luồng phát triển đang mở theo quy trình dự án; nếu bỏ qua, đợt phát hành sau có thể làm mất hiệu lực sửa gấp.

Khi công cụ báo dependency, đọc đối tượng và quan hệ rồi phân công người xử lý. Không dùng bỏ qua dependency như bước tiêu chuẩn. Gói import được nhưng thiếu tham chiếu có thể chỉ lộ lỗi khi người dùng chạy giao dịch.

## 8. Chuẩn bị hồ sơ trước release và import

Functional chịu trách nhiệm ý nghĩa nội dung. Đội vận hành chịu trách nhiệm bước chuyển theo quyền và quy trình. Hai bên cần cùng một hồ sơ, tránh việc vận hành chỉ nhận ID còn Functional không biết gói nào đến đích nào.

Hồ sơ tối thiểu gồm:

- Mã yêu cầu, mục tiêu, quy tắc trước/sau và đơn vị tổ chức bị ảnh hưởng.
- Nền tảng, release, nguồn, đích và client/tenant cụ thể.
- ID, loại, chủ sở hữu và phiên bản/lần export của từng gói.
- Đối tượng, khóa, thay đổi có chủ đích và lý do các thao tác xóa.
- Phụ thuộc, thứ tự và những việc không nằm trong transport.
- Dữ liệu test, kết quả mong đợi, người xác nhận và bằng chứng.
- Thời điểm thực hiện, điều kiện dừng, đầu mối xử lý lỗi.
- Phương án sửa hoặc khôi phục hành vi nếu kết quả không đạt.

Trước Production, bổ sung kết quả kiểm thử đúng phiên bản tại môi trường phù hợp và trạng thái điều kiện dữ liệu. Nếu nội dung đổi sau lần test, đánh giá phần cần kiểm tra lại trước khi chấp nhận phiên bản mới.

Mẫu sau chỉ là hồ sơ tổ chức công việc, không phải lệnh SAP:

    CHANGE: CR-MM-027
    PURPOSE: Bổ sung xác định tài khoản cho nhóm nguyên liệu mới
    SOURCE: DEV / client 110
    TARGET: QAS / client 210
    PACKAGES: A, B (thay bằng ID thực tế)
    ORDER: A trước B; D1 và R1 sẵn sàng trước T1
    CONFIG_SCOPE: chart ZVN; valuation grouping 0001; valuation class 3900
    EXCLUSIONS: B không chuyển số dư, material master hoặc người dùng
    READBACK: đối chiếu khóa/giá trị với thiết kế đã xác nhận
    TEST: nhập kho, hóa đơn, xuất dùng; đối chiếu MM-FI-CO
    STOP: sai đích; thiếu dependency; import lỗi; bút toán sai
    OWNERS: MM / FI / CO / Data / Security / Transport coordinator

“Import giúp các transport sau” chưa đủ để người nhận đánh giá thứ tự hoặc xử lý cảnh báo. Hồ sơ không cần chép toàn bộ thiết kế nếu liên kết rõ tới phiên bản đang phát hành.

## 9. Kiểm chứng theo ba lớp sau chuyển

### 9.1. Lớp kỹ thuật: gói đã được xử lý đến đâu?

Kiểm tra đúng ID, đích, thời điểm và log lần import. Đọc các bước xử lý thay vì chỉ xem màu tổng hợp. Trong log CTS/ABAP, các mã thường gặp là:

| Return code | Ý nghĩa khái quát | Dùng trong bàn giao |
|---|---|---|
| 0 | Transport thành công | Tiếp tục đọc cấu hình và kiểm thử |
| 4 | Có cảnh báo, đối tượng đã được chuyển | Đọc cảnh báo và xác định ảnh hưởng |
| 6 | Cần hậu xử lý đối tượng tài liệu theo log | Xử lý nguyên nhân cụ thể |
| 8 | Có đối tượng không chuyển thành công | Phân tích phạm vi đã/chưa xử lý |
| Từ 12 | Transport bị kết thúc do lỗi nghiêm trọng | Phối hợp quản trị và xác định trạng thái đích |

Bảng không thay thông báo của mọi công cụ cloud. Nguồn: [SAP Help: Return Codes in the Transport Log](https://help.sap.com/docs/ABAP_PLATFORM_NEW/c238d694b825421f940829321ffa326a/71ba2f1c922146d2b0b41371d1fa632c.html).

RC 8 không có nghĩa mọi thay đổi đều chưa vào đích. Cần xác định phần đã nhập, phần thất bại và hậu xử lý trước khi chạy lại hoặc sửa. Trạng thái đó phải được ghi cho nhóm test; không tiếp tục giả định môi trường vẫn nguyên trạng.

### 9.2. Lớp cấu hình: giá trị tại đích có đúng không?

Đọc lại bằng công cụ được hỗ trợ tại đúng client/tenant. Chọn các khóa thuộc phạm vi phát hành và so với giá trị đã xác nhận. Ảnh chụp nguồn không đủ chứng minh trạng thái đích.

Với xác định tài khoản, xem đúng tổ hợp khóa thực sự dùng trong giao dịch. Với SD, xem đúng phạm vi bán hàng và điều kiện áp dụng. Với PP, xem thiết lập của plant, loại lệnh hoặc quy tắc tính toán theo thay đổi. Giá trị “có ở đâu đó trong hệ” chưa đủ chứng minh quy trình chọn đúng.

Nếu không thấy giá trị mới, kiểm tra lần lượt: đúng đích; đúng gói và phiên bản; import hoàn tất; khóa thuộc gói; có gói khác nhập sau cùng khóa. Sau đó mới kết luận lỗi ở thao tác cấu hình hay chuyển cấu hình.

### 9.3. Lớp nghiệp vụ: chứng từ và bút toán có đúng không?

Chạy với người dùng và dữ liệu đại diện, từ điểm khởi phát đến kết quả bị tác động. Cần ca đi đúng nhánh mới, ca biên hoặc lỗi phù hợp, và ca chứng minh nhánh cũ cần giữ vẫn hoạt động.

| Phạm vi | Bằng chứng có thể cần |
|---|---|
| FI và CO | Tài khoản, đối tượng chi phí, kỳ, số tiền, báo cáo đối chiếu |
| MM | PO, nhập kho, hóa đơn, số lượng, giá trị, tài khoản |
| SD | Đơn bán, giao hàng, xuất kho, billing, chứng từ kế toán |
| PP | Lệnh, xuất vật tư, xác nhận, nhập thành phẩm, chi phí |
| Logistics | Tồn kho, trạng thái hàng, chứng từ kho, tích hợp bị tác động |

Chọn bằng chứng theo thay đổi; không bắt mọi release chạy toàn bộ ERP. Khi cùng khóa ảnh hưởng nhiều phân hệ, mở rộng kiểm tra tới các nhánh liên quan. Test MM tạo chứng từ được nhưng không đối chiếu FI có thể bỏ sót sai tài khoản hoặc giá trị.

## 10. Ví dụ xuyên suốt: nhóm nguyên liệu mới trong MM–FI–CO

### 10.1. Dữ kiện và giả định

Đây là tình huống học tập trên S/4HANA on-premise hoặc Private Edition dùng CTS. Các mã và số liệu đều minh họa. Dự án bổ sung nhóm nguyên liệu tại plant 1000, thuộc company code 1000, chart of accounts ZVN, valuation grouping code 0001. Nhóm mới dùng valuation class 3900.

Giả định các khóa xác định tài khoản trong thiết kế thực sự áp dụng cho giao dịch test. Tài khoản tồn kho là 152200; chi phí xuất dùng là 621200; GR/IR được chọn đúng theo thiết kế hiện hữu. Không suy rằng chỉ valuation class quyết định toàn bộ bút toán trong mọi hệ.

Material M-3900 được chuẩn bị riêng tại plant và valuation area cần thiết. Tồn đầu bằng 0; giá chuẩn và giá PO đều 500.000 VND/đơn vị. Mua 10 đơn vị, nhận đủ, hóa đơn bằng giá PO, rồi xuất dùng 4 đơn vị cho cost center P100. Bỏ qua thuế, ngoại tệ, phụ phí, chênh lệch giá và xử lý cuối kỳ để tập trung vào kiểm chứng chuyển cấu hình.

### 10.2. Phân rã gói triển khai

| Hạng mục | Nội dung | Điều kiện hoàn tất |
|---|---|---|
| Request A | Cấu hình nền để sử dụng valuation class 3900 | Giá trị nền và quan hệ cần thiết có tại đích |
| Request B | Quy tắc xác định tài khoản của nhóm mới | Đúng khóa/tài khoản, không thêm dòng ngoài phạm vi |
| D1 | G/L 152200, 621200 và thuộc tính liên quan | FI xác nhận dùng được trong company code 1000 |
| D2 | Material M-3900, nhà cung cấp, cost center P100 | Đủ phạm vi tổ chức, hiệu lực và giá trị cho test |
| R1 | Người test MM, FI và CO | Đủ quyền thực hiện và đọc chứng từ |
| T1 | Quy trình và đối chiếu | Chứng từ đầu cuối cùng số liệu khớp |

A và B là nhãn minh họa; khi làm thật phải thay bằng ID và xác định loại đối tượng. D1, D2, R1 được theo dõi riêng, không khẳng định nằm trong B. Nếu một phần được chuyển qua công cụ khác, ghi công cụ, phạm vi và bằng chứng tương ứng.

Trước release B, MM xem danh sách khóa, FI xác nhận tài khoản, CO xác nhận điều kiện nhận chi phí. Đội vận hành nhận thứ tự A trước B. Data owner hoàn tất D1, D2 trước T1. Nếu công cụ tìm thấy dependency bổ sung, cập nhật manifest và xử lý trước khi tiếp tục.

### 10.3. Kiểm tra tại QAS

Xác nhận import đúng QAS/client 210 theo hồ sơ. Đọc log A và B; đọc lại cấu hình; kiểm tra dữ liệu D1, D2 và quyền R1. Khi điều kiện đủ, chạy T1 để kết quả có thể giải thích được.

Với những giả định trên, kết quả mong đợi là:

| Bước | Giá trị nghiệp vụ | Bút toán khái quát |
|---|---|---|
| Nhập kho 10 đơn vị | 10 × 500.000 = 5.000.000 VND | Nợ tồn kho 152200: 5.000.000; Có GR/IR: 5.000.000 |
| Hóa đơn đủ 10 đơn vị | Công nợ 5.000.000 VND | Nợ GR/IR: 5.000.000; Có nhà cung cấp: 5.000.000 |
| Xuất dùng 4 đơn vị | 4 × 500.000 = 2.000.000 VND | Nợ chi phí 621200: 2.000.000; Có tồn kho 152200: 2.000.000; đối tượng nhận P100 |
| Cuối ca | Còn 6 đơn vị, trị giá 3.000.000 VND | Tồn kho khớp; GR/IR của ca cân bằng; P100 nhận 2.000.000 chi phí |

Đây là kết quả của ca có giả định cụ thể, không phải sơ đồ cho mọi loại mua hàng. Trong S/4HANA, xác nhận loại G/L và thuộc tính CO liên quan đến chi phí; không áp nguyên thủ tục cost element của ECC. Nếu thực hành tương tự trên ECC, xác nhận điều kiện cost element của thiết kế ECC.

Mỗi kết quả cần số chứng từ, ngày hạch toán, material, đơn vị tổ chức và liên kết giữa chứng từ MM với FI/CO. Tổng tiền đúng nhưng sai tài khoản hoặc cost center vẫn là test không đạt.

### 10.4. Ca bổ sung và giới hạn kết luận

Ca dương tính: M-3900 chạy được luồng mới với số liệu trên. Ca hồi quy: material thuộc valuation class cũ vẫn chọn tài khoản cũ. Ca điều kiện: dùng dữ liệu test chưa mở rộng đầy đủ để nhóm nhận diện đúng lỗi dữ liệu; việc chuẩn bị ca này phải thuộc phạm vi test được quản lý.

Nếu QAS báo tài khoản chưa sẵn sàng tại company code, kiểm tra D1 trước. Nếu vào tài khoản cũ, xem khóa xác định thực tế, phiên bản B và các gói nhập sau B. Nếu thiếu chi phí ở P100, xem bước xuất dùng, ngày hiệu lực, đối tượng nhận và chứng từ; không kết luận ngay transport thất bại.

Ca này dùng material mới với tồn đầu bằng 0. Nó không chứng minh cách xử lý tồn kho cũ khi đổi tài khoản của material đang vận hành. Yêu cầu đó cần phân tích riêng số dư, giao dịch mở, thời điểm chuyển và đối chiếu kế toán; không mở rộng kết luận của ca này sang tình huống khác.

## 11. Xử lý lỗi và thay đổi khẩn

Khi có lỗi, giữ ID, đích, thời điểm, log, bước giao dịch và thông báo đầy đủ. Phân loại để giao đúng người:

| Hiện tượng | Hướng kiểm tra đầu tiên | Phối hợp |
|---|---|---|
| Chưa xuất hoặc chưa đến hàng chờ | Trạng thái nguồn, export log, tuyến | Transport coordinator/Basis |
| Import lỗi đối tượng | Bước lỗi, dependency, phần đã xử lý | Nền tảng và chủ đối tượng |
| Import xong nhưng thiếu giá trị | Client/tenant, khóa, phiên bản, lịch import | Functional và quản lý transport |
| Có giá trị nhưng lỗi dữ liệu | Dữ liệu chủ, phạm vi, hiệu lực | Functional và Data owner |
| Chạy được nhưng bút toán sai | Quy tắc thực sự được chọn, đầu vào | Nhóm nghiệp vụ và FI/CO |
| Người cấu hình chạy được, người dùng không | Quyền và phạm vi dữ liệu | Security owner và Functional |

Không có một thao tác “undo transport” phổ quát đưa toàn bộ nghiệp vụ về trước import. Có thể cần sửa tiếp bằng gói mới hoặc khôi phục giá trị trước qua thay đổi được hỗ trợ. Quyết định dựa trên trạng thái đích cùng ảnh hưởng đã phát sinh.

Khôi phục cấu hình không tự đảo các chứng từ đã hạch toán theo giá trị mới. Nếu có giao dịch, đánh giá chứng từ, số dư và quy trình điều chỉnh tương ứng; liên kết xử lý cấu hình với xử lý nghiệp vụ. Import lại request cũ không phải phương án khôi phục mặc định.

Với sửa khẩn, ghi phạm vi đáp ứng mục tiêu, dependencies, bằng chứng test và đường đồng bộ về luồng phát triển đang mở. Nếu quy trình dự án dùng Transport of Copies hoặc gói thử nghiệm khác, phân biệt với phát hành chính thức và theo đúng workflow. Một lần thử thành công không thay thế kiểm chứng phiên bản cuối.

Trong Public Edition, bỏ qua dependency có thể để lại tham chiếu thiếu dù import không báo lỗi; trạng thái preimport còn có quy tắc theo loại collection. Đây là ngoại lệ cần xem đúng hướng dẫn, không phải bước thông thường. Xem [SAP KBA 3126032: Export/import Software Collections — FAQ](https://userapps.support.sap.com/sap/support/knowledge/en/3126032).

## 12. Phân công để không bỏ sót nghiệm thu

Functional không nhất thiết có quyền import Production nhưng vẫn xác định tiêu chí nghiệp vụ và xác nhận kết quả sau chuyển. Phân công phải gắn với đầu ra:

| Vai trò | Trách nhiệm | Đầu ra |
|---|---|---|
| Functional chủ quản | Quy tắc, phạm vi, khóa, dependency nghiệp vụ | Thiết kế và manifest cập nhật |
| Functional liên phân hệ | Kiểm tra tác động giao nhau | Đối chiếu FI/CO/MM/SD/PP/logistics phù hợp |
| Data owner | Dữ liệu không nằm trong gói cấu hình | Dữ liệu tại đích và trạng thái sẵn sàng |
| Security owner | Quyền cho đúng người dùng | Người dùng thực hiện được bước cần thiết |
| Quản lý transport/nền tảng | Chuyển kỹ thuật và xử lý log | Trạng thái từng gói tại từng đích |
| Chủ quy trình/test owner | Chấp nhận phiên bản đã chuyển | Test, điểm tồn tại, quyết định nghiệm thu |

Tên vai trò có thể khác giữa tổ chức. Điều cần tránh là một mục có nhiều người liên quan nhưng không ai xác nhận hoàn tất. Dùng manifest cập nhật từng điều kiện; “nhóm khác sẽ lo” chưa phải trạng thái xong.

## 13. Bài tập thực hành độc lập

### Đề bài

Dự án S/4HANA Private Edition dùng CTS, nguồn DEV/client 110 và QAS/client 210. CR-048 bổ sung xác định tài khoản cho nhóm vật tư mới tại plant 1000. Request A chứa cấu hình nền; B dùng giá trị đó. G/L mới phải sẵn sàng tại company code 1000 theo quy trình dữ liệu chủ riêng.

Dữ kiện:

- B đã import QAS/client 210 với RC 0; A chưa được xác nhận import.
- FI chưa xác nhận G/L được mở rộng tại company code 1000.
- MM xem ảnh DEV và báo cấu hình đúng, chưa đọc lại QAS.
- C phát hành trước B, chứa cùng khóa với giá trị cũ; C được lên lịch import muộn hơn B.
- Người test tạo PO thành công và muốn kết luận CR-048 hoàn tất.

Hãy thực hiện trên giấy:

1. Lập bảng điều kiện còn thiếu, người xử lý và bằng chứng.
2. Đánh giá việc dùng RC 0 làm căn cứ nghiệm thu.
3. Đề xuất xử lý kế hoạch C và xác minh giá trị cuối.
4. Lập ba ca test: nhánh mới, nhánh cũ và điều kiện lỗi hoặc biên.
5. Viết trạng thái bàn giao khi chưa đủ điều kiện nghiệm thu.

Tình huống thứ hai độc lập: Public Edition 3SL có custom field trên đơn bán và business configuration dùng field trong quy tắc nghiệp vụ. Nhóm muốn đưa cả hai vào Export Software Collection rồi bỏ qua dependency nếu bị chặn. Xác định vấn đề và thông tin cần bổ sung trước khi chuyển. Không cộng dồn dữ liệu tình huống này với CR-048.

### Gợi ý tự đối chiếu

Với CR-048, cần theo dõi A, dữ liệu G/L, đọc lại QAS, thứ tự C/B và test đầu cuối. Quản lý transport xác nhận A và lịch; FI/Data owner xác nhận G/L; MM đọc khóa tại QAS; các nhóm liên quan đối chiếu chứng từ. Tạo PO chưa kiểm chứng nhập kho, hóa đơn hoặc bút toán nằm trong mục tiêu.

RC 0 của B cho biết kết quả kỹ thuật theo log lần đó. Nó không thay A, dữ liệu G/L hay bằng chứng quy tắc được chọn. Phải đọc trạng thái đích thay vì suy từ ảnh nguồn.

C và B là rủi ro ghi đè cùng khóa. Không giữ lịch C muộn hơn B chỉ vì đã được lên lịch. Người điều phối xác nhận nội dung xuất và trình tự phiên bản, dùng cơ chế dự án để giữ trạng thái cuối đã kiểm thử. Nếu đã nhập sai thứ tự, đọc giá trị hiện tại, đánh giá các thay đổi cùng đối tượng và xây dựng cách sửa; không tự import lặp.

Ba ca có thể gồm: vật tư mới chọn đúng tài khoản cùng chứng từ liên kết; nhóm cũ giữ kết quả cũ; dữ liệu thiếu được nhận diện đúng thay vì quy thành lỗi transport. Mỗi ca phải có đầu vào, bước, kết quả dự kiến và bằng chứng. Nếu phạm vi có CO, kiểm tra thêm đối tượng nhận chi phí.

Trạng thái phù hợp: “B đã import QAS/210, kỹ thuật thành công; CR-048 chưa nghiệm thu do A, G/L và test đầu cuối chưa xác nhận; lịch C/B đang cần xử lý”. Người nhận thấy rõ phần đã xong và phần còn chặn.

Ở tình huống Public Edition, tách loại nội dung của custom field và business configuration sử dụng field. Xác nhận item phụ thuộc, loại gói, tenant nguồn, phiên bản export và cách nhóm/thứ tự import được hỗ trợ. Không coi software collection là vật chứa chung, cũng không bỏ qua dependency để kịp lịch. Kết quả phải chứng minh field dùng được và quy tắc tạo đúng hành vi tại Test.

## 14. Tiêu chí hoàn tất một lần chuyển cấu hình

Một lần chuyển đủ cơ sở bàn giao khi người khác xác định được mục tiêu đã triển khai; gói và phiên bản đến đúng đích; dependencies cùng điều kiện riêng sẵn sàng; cấu hình đã đọc lại; quy trình và bút toán đã đối chiếu; điểm tồn tại có người xử lý.

Functional bảo vệ mối liên hệ giữa thiết kế và hành vi thực tế. Chọn đúng công cụ là bước đầu; kiểm soát phạm vi, thứ tự, dữ liệu và bằng chứng giúp đội dự án biết thay đổi đã tạo ra điều gì trong FI, CO, MM, SD, PP và logistics.
