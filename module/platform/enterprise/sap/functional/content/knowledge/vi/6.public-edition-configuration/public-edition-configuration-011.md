# Thực hành thêm một đơn vị bán rồi kiểm chứng đơn hàng, quyền truy cập và chứng từ liên quan

## Mục tiêu và kết quả cần bàn giao

Bài thực hành kết nối cấu hình tổ chức với dữ liệu chủ, phân quyền và một luồng bán hàng từ tồn kho trong SAP S/4HANA Cloud Public Edition. Kết quả cần chứng minh là đơn vị bán mới được sử dụng đúng trong đơn hàng, người dùng có phạm vi truy cập phù hợp và các chứng từ tiếp theo phản ánh đúng giao dịch.

Sau bài này, bạn có thể:

- Thêm một sales organization trong cấu trúc đã có và thiết lập sales area cùng quan hệ cung ứng cần thiết.
- Chuẩn bị dữ liệu khách hàng, sản phẩm và giá cho phạm vi mới.
- Kiểm tra riêng quyền mở ứng dụng, xem dữ liệu và tạo/sửa chứng từ.
- Truy vết đơn bán hàng đến giao hàng, xuất kho, hóa đơn và kế toán.
- Ghi bằng chứng để phân biệt lỗi cấu hình, dữ liệu chủ, quyền và trạng thái triển khai.

Trong bài, **đơn vị bán** được hiểu là **sales organization**. Sales area là tổ hợp sales organization, distribution channel và division; sales organization cùng distribution channel tạo thành distribution chain. Không dùng “đơn vị bán”, “sales area” và “sales office” như các tên thay thế cho cùng một đối tượng. [SAP Help – Sales Organization trong CBC](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/dcc34e55aa0c4444a14ba8e969b88561.html?locale=en-US).

Các dữ kiện dưới đây được đặt riêng để học tập. Đây là hướng dẫn thực hành và tiêu chí đối chiếu, không phải báo cáo đã tạo tổ chức hay chạy chứng từ trên một hệ thống SAP thực tế.

## 1. Đề bài và bộ dữ liệu

### 1.1. Yêu cầu nghiệp vụ

Doanh nghiệp đã có một đơn vị bán dùng cho kênh hiện tại. Cần thêm sales organization 2100 để quản lý một nhóm hoạt động bán khác trong **cùng company code 1000**. Nhóm mới dùng nhà máy hiện có để giao hàng. Người dùng của đơn vị cũ không được mặc nhiên có quyền xử lý đơn vị mới.

Phạm vi là bán hàng nội bộ trong cùng công ty theo quy trình bán từ tồn kho đã được chuẩn bị. Không đưa vào ca này nghiệp vụ intercompany, hàng ký gửi, sản xuất theo đơn bán, thu tiền hay các xử lý doanh thu đặc biệt.

### 1.2. Cấu trúc tổ chức của ca

| Thành phần | Giá trị quy ước | Tình trạng đầu bài |
|---|---|---|
| Company code | 1000 | Đã tồn tại và được dùng cho ca |
| Sales organization cũ | 1100 | Đã hoạt động trong company code 1000 |
| Sales organization mới | 2100 | Chưa có, cần bổ sung |
| Tên đơn vị bán mới | Bán hàng Nhóm 2100 | Tên minh họa |
| Distribution channel | 10 | Đã tồn tại, được phép dùng lại |
| Division | 00 | Đã tồn tại, được phép dùng lại |
| Sales area cũ | 1100 / 10 / 00 | Đã hoạt động |
| Sales area mới | 2100 / 10 / 00 | Cần có sau thay đổi |
| Nhà máy giao hàng | 1100 | Đã thuộc company code 1000 |
| Vị trí lưu kho | 0001 | Đã có trong nhà máy 1100 |
| Shipping point | SH01 | Đã được chuẩn bị cho luồng của ca |
| Tiền tệ chứng từ | VND | Đã được thống nhất cho dữ liệu học tập |

Các mã là quy ước của bài. Nếu môi trường được cấp có bộ mã khác, lập bảng ánh xạ trước khi thực hiện và dùng nhất quán trong toàn bộ bằng chứng. Không đổi sang mã khác giữa chừng chỉ để tránh một lỗi.

### 1.3. Dữ liệu chủ và giá trị giao dịch

| Dữ kiện | Giá trị/điều kiện |
|---|---|
| Khách hàng | CUST-011, đã có dữ liệu tài chính phù hợp tại company code 1000 |
| Sales data của khách hàng trước thay đổi | Đã dùng cho 1100 / 10 / 00; cần chuẩn bị cho phạm vi mới |
| Đối tác trong ca | Cùng CUST-011 cho sold-to, ship-to, bill-to và payer, theo dữ liệu đã được chuẩn bị |
| Sản phẩm | PROD-011, vật tư tồn kho có định giá |
| Dữ liệu sản phẩm trước thay đổi | Đã có ở nhà máy 1100 và distribution chain 1100 / 10 |
| Distribution chain mới cần kiểm tra | 2100 / 10 |
| Đơn vị bán và tồn kho | EA; không có quy đổi trong ca |
| Tồn đầu của ca | 50 EA ở nhà máy 1100, vị trí 0001 |
| Lượng bán chính | 10 EA |
| Giá bán thuần | 200.000 VND/EA, giá tính cho 1 EA |
| Giá định giá dùng trong phép đối chiếu | Standard price 120.000 VND cho 1 EA |
| Chiết khấu, phụ phí | Không có trong ca chính |
| Thuế | Xác định theo dữ liệu và cấu hình thử nghiệm đã chuẩn bị; ký hiệu tổng thuế đúng là T |
| Ngày giao và hạch toán | Ngày hợp lệ do môi trường thực hành cấp, thuộc kỳ phù hợp đang mở |

Tồn đầu 50 EA phải được đọc ngay trước lần chạy chính. Không có giao dịch khác cùng làm thay đổi lượng hoặc giá trong khoảng đối chiếu của ca. Nếu điều kiện đó không giữ được, cần dùng lịch sử chuyển động để giải thích chênh lệch thay vì so hai ảnh tổng tồn một cách máy móc.

Không thay dữ liệu thuế thành 0 để làm phép tính đơn giản. T là giá trị phải được kiểm tra theo dữ liệu thử đã chuẩn bị; phần tự đối chiếu sẽ tách giá thuần và thuế.

### 1.4. Người dùng và quyền mong đợi

Dùng các tài khoản thử được phân công. Tên dưới đây là ký hiệu vai trò trong bài, không phải yêu cầu tạo đúng tên đăng nhập.

| Người dùng | Quyền đơn bán tại 1100 / 10 / 00 | Quyền đơn bán tại 2100 / 10 / 00 |
|---|---|---|
| U-OLD | Tạo, sửa, xem trong phạm vi ca | Không tạo/sửa/xem |
| U-NEW | Không tạo/sửa/xem | Tạo, sửa, xem trong phạm vi ca |
| U-READ | Không tạo/sửa/xem | Chỉ xem, không tạo/sửa |
| Người phụ trách logistics | Theo quyền được giao cho giao hàng và xuất kho | Đủ quyền xử lý phần logistics của ca |
| Người phụ trách billing/FI | Theo quyền được giao | Đủ quyền lập hóa đơn, kiểm tra hạch toán và công nợ của ca |

Ma trận chỉ định nghĩa kết quả đối với **đơn bán hàng**. Không tự suy cùng một restriction sẽ kiểm soát mọi ứng dụng logistics, hóa đơn và tài chính. Phải kiểm tra riêng các vai trò thực hiện những bước đó.

Trước thực hành, cần có một đơn bán cũ thuộc 1100 / 10 / 00 làm chứng từ đối chứng. Ghi số thực tế do môi trường cung cấp; không dùng một số giả rồi coi việc tìm không thấy là kiểm tra quyền đạt.

## 2. Điều kiện tiên quyết và điểm dừng

Thực hiện trong môi trường thực hành được phân công. Trước khi tạo đơn vị mới, xác nhận:

- Workspace và target đúng với nhiệm vụ; loại landscape đã rõ.
- Scope cho luồng bán từ tồn kho đã có và phù hợp phạm vi quốc gia của môi trường.
- Company code, channel, division, nhà máy và shipping point của ca đã được xác minh.
- Các thiết lập nền cho loại đơn, giao hàng, picking, billing và xác định tài khoản đã có theo luồng được cấp.
- Dữ liệu thuế, kỳ hạch toán và tiền tệ dùng cho ca đã được chuẩn bị.
- Có người hoặc tài khoản thực hiện cấu hình CBC, duy trì dữ liệu chủ, phân quyền và các bước nghiệp vụ tương ứng.
- Mã sales organization mới chưa được dùng cho một mục đích khác.
- Có quyền xem các chứng từ liên quan để thu thập bằng chứng mà không cấp thêm quyền nghiệp vụ ngoài ca.

Nếu thiếu một thông tin bắt buộc, ghi rõ mục thiếu trước khi chuyển mốc xác nhận. Không tự tạo thêm công ty, mở hàng loạt kỳ hoặc cấp toàn quyền để làm bài chạy được.

SAP phân biệt quyền thực hiện các hoạt động CBC như Changes via Edit, xác nhận hoạt động và cấu hình. Người có quyền tạo đơn bán không mặc nhiên có quyền thay đổi tổ chức trong CBC. [SAP Help – Standard Roles and Authorizations for Business Configuration](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/2c6051e1ad32425c981dae29b8cf598d.html).

### Bằng chứng trước thay đổi

Tạo bản ghi gồm:

| Nội dung | Cần ghi |
|---|---|
| Ngữ cảnh | CBC environment, workspace, target, system/tenant |
| Tổ chức cũ | Sales area 1100 / 10 / 00 và quan hệ đang dùng |
| Chứng từ đối chứng | Số đơn cũ, sales area và trạng thái |
| Dữ liệu chủ | Phạm vi khách hàng và sản phẩm đang có |
| Quyền | Vai trò đang gán cho ba người dùng thử |
| Tồn và giá | 50 EA, standard price và đơn vị giá tại thời điểm bắt đầu |
| Điều kiện thuế | Dữ kiện xác định T của bộ dữ liệu thực hành |

Chụp ảnh có ngữ cảnh hoặc ghi các giá trị đọc được. Chưa có dữ liệu thì ghi “chưa xác minh”, không điền kết quả kỳ vọng vào cột quan sát.

## 3. Phần A — Thêm sales organization và các quan hệ cần thiết

### Bước A1 — Mở đúng hoạt động tổ chức

Trong CBC, vào Set Up Organizational Structure của workspace được giao. Nếu cấu trúc đã được xác nhận, người có quyền sử dụng cơ chế Edit phù hợp để bổ sung theo quy trình.

SAP nêu Changes via Edit có thể làm thu hồi trạng thái xác nhận của một hoặc nhiều hoạt động và thay đổi giai đoạn hiện hành; các hoạt động liên quan cần được xác nhận lại theo thứ tự. Vì vậy, không xem Edit như chỉ đổi nhãn của một đối tượng. [SAP Help – SAP Central Business Configuration, Changes via Edit](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=95).

Đọc lại workspace, company code 1000 và tập thay đổi dự kiến trước khi tạo.

### Bước A2 — Tạo sales organization 2100

Trong cấu trúc của company code 1000, chọn chức năng tạo Sales Organization theo giao diện hiện hành. Nhập mã 2100, tên và các trường bắt buộc của môi trường. Đọc lại quan hệ với company code.

Không tạo một company code mới chỉ vì bài thêm đơn vị bán. Trong ca này, công ty 1000 là nền đã có, sales organization 2100 là phần bổ sung.

Hướng dẫn CBC cho phép tạo Sales Organization dưới company code tùy scope, đồng thời cung cấp chức năng tạo các đơn vị nhiều gán như channel và division khi cần. Cần kiểm tra quan hệ trong công cụ thay vì coi trùng tên là đã được gán. [SAP Help – SAP Central Business Configuration, Creating Organizational Units and Relations](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=78).

### Bước A3 — Tạo distribution chain và sales area mới

Dùng các chức năng của công cụ để thiết lập:

- Distribution chain: 2100 / 10.
- Sales area: 2100 / 10 / 00.

Dùng lại channel 10 và division 00 đã được xác nhận trong đầu bài; không tạo thêm mã chỉ vì thêm một sales organization.

Đọc lại từng tổ hợp. Chỉ thấy 2100, 10 và 00 xuất hiện riêng trong danh sách không chứng minh sales area 2100 / 10 / 00 đã tồn tại.

### Bước A4 — Kiểm tra quan hệ với nhà máy

Xác minh nhà máy 1100 được phép phục vụ tổ hợp sales organization/distribution channel 2100 / 10 qua quan hệ tương ứng trong công cụ. Kiểm tra tiếp các thiết lập giao hàng của ca, gồm shipping point và dữ liệu cần để xác định nó.

SAP mô tả quan hệ Plant to Sales Organization and Distribution Channel trong CBC và khả năng chọn nhiều channel trong một quan hệ. Đây là quan hệ giữa plant và distribution chain; không nhầm nó với việc chỉ tạo sales area. [SAP Help – SAP Central Business Configuration, Creating Organizational Units and Relations](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=78).

Trong ca này, sales organization và nhà máy đều thuộc company code 1000. Nếu quan sát nhà máy thuộc công ty khác, điều kiện ca không còn đúng; không tiếp tục theo kỳ vọng của luồng nội bộ cùng công ty.

### Bước A5 — Rà soát, xác nhận và triển khai

Trước Confirm, đối chiếu:

| Mục | Kỳ vọng |
|---|---|
| Sales organization | 2100, đúng tên và company code 1000 |
| Distribution chain | 2100 / 10 |
| Sales area | 2100 / 10 / 00 |
| Nhà máy phục vụ | 1100 theo quan hệ cần thiết |
| Shipping point và thiết lập giao hàng | Phù hợp với luồng đã chuẩn bị |
| Phạm vi cũ | 1100 / 10 / 00 không bị thay quan hệ ngoài yêu cầu |

Chỉ xác nhận tập đối tượng thuộc thay đổi. CBC hỗ trợ chuẩn bị và rà soát cấu trúc trước kích hoạt, có kiểm tra các đơn vị và quan hệ bắt buộc theo scope. Không dùng Confirm như thao tác thử để xem sau đó có sửa được không. [SAP – Central Business Configuration Overview, Set Up Organizational Structure](https://help.sap.com/doc/sap-central-business-configuration-overview/SHIP3.0/en-US/SAP_Central_Business_Configuration_Overview.pdf#page=12).

Hoàn tất các hoạt động và triển khai theo trạng thái thực tế. Sau đó xác minh nội dung đã có tại nơi chạy bài:

- Với 3-system landscape, cần đưa nội dung từ customizing tenant của development system sang test qua quy trình vận chuyển và import phù hợp.
- Với 2-system landscape, kiểm tra nội dung tại quality, nơi thực hiện cấu hình và kiểm thử.

CBC deployment tới nguồn của 3-system không tự chứng minh test đã nhận. Đối chiếu request/collection và trạng thái tại đích trước khi chuyển sang tạo chứng từ. [SAP Help – System Landscapes in SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/aa60b129af7b4ce8ae052618c8315d29.html?locale=en-US).

## 4. Phần B — Chuẩn bị dữ liệu chủ cho phạm vi mới

Thêm tổ chức không tự chứng minh khách hàng, sản phẩm, giá và tài khoản đã sẵn sàng. Rà soát từng phần tại đúng môi trường chạy nghiệp vụ.

### Bước B1 — Mở rộng khách hàng

Trong ứng dụng duy trì khách hàng phù hợp, kiểm tra CUST-011 và chuẩn bị sales area 2100 / 10 / 00. Đối chiếu:

- Sold-to, ship-to, bill-to, payer của ca.
- Dữ liệu giao hàng, thanh toán và các trường bán hàng bắt buộc.
- Dữ liệu thuế thử nghiệm.
- Dữ liệu tài chính sẵn có ở company code 1000.
- Trạng thái chặn nếu có.

Không tạo một khách hàng mới để né thông báo khách hàng chưa có trong sales area. SAP mô tả chính trường hợp khách hàng có dữ liệu nhưng chưa được gán sales area, khiến việc tạo đơn bị từ chối. [SAP KBA 3503718 – No customer master record exists for sold-to party](https://userapps.support.sap.com/sap/support/knowledge/en/3503718).

Trong bài này, cùng khách hàng có thể đảm nhiệm các partner function đã nêu vì dữ liệu học tập được chuẩn bị như vậy. Không coi đây là quy tắc bắt buộc cho mọi doanh nghiệp.

### Bước B2 — Mở rộng sản phẩm

Kiểm tra PROD-011 cho distribution chain 2100 / 10, đồng thời giữ các dữ kiện cần ở nhà máy 1100:

- Đơn vị EA và giá tính theo 1 EA.
- Dữ liệu bán hàng, trạng thái bán và phân loại liên quan.
- Nhà máy giao hàng.
- Dữ liệu giao nhận và thuế.
- Dữ liệu định giá của ca.

SAP tổ chức dữ liệu sales delivery của sản phẩm theo khóa Product, ProductSalesOrg và ProductDistributionChnl; vì vậy dữ liệu đã có tại 1100 / 10 chưa tự chứng minh phạm vi 2100 / 10 đã được chuẩn bị. [SAP Help – Sales Organization Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/4810355824b1a107e10000000a441470.html).

Nếu hệ thống dùng cơ chế tham chiếu hoặc chia sẻ dữ liệu, phải ghi rõ nguồn dữ liệu thực tế. Không mặc định mọi môi trường đều cần bản sao độc lập, cũng không mặc định phạm vi mới được kế thừa toàn bộ.

### Bước B3 — Giá, thuế và xác định tài khoản

Chuẩn bị và đọc lại dữ liệu để hệ thống xác định giá bán thuần 200.000 VND/EA cho khách hàng, sản phẩm, phạm vi và ngày của ca. Kiểm tra ngày hiệu lực và đơn vị giá.

Rà soát các yếu tố cần cho xác định doanh thu và kết quả kế toán theo thiết kế. Không sửa tài khoản hoặc nhóm phân loại tùy ý chỉ để hóa đơn hạch toán được.

Với thuế, ghi căn cứ dữ liệu và tổng T mong đợi của môi trường thực hành. Nếu chưa có kỳ vọng T, phần đối chiếu tổng phải thu còn thiếu dữ kiện và cần được bổ sung trước khi kết luận.

## 5. Phần C — Chuẩn bị và kiểm thử quyền

### Bước C1 — Tách quyền ứng dụng khỏi quyền dữ liệu

Kiểm tra ba lớp:

1. Người dùng có business role và chức năng ứng dụng cần thiết không?
2. Có quyền thực hiện hành động tạo, sửa hoặc xem không?
3. Có quyền trong đúng sales area và loại chứng từ của ca không?

SAP cho phép định nghĩa restriction theo Write, Read và Value Help. Nhìn thấy ứng dụng hoặc chọn được một giá trị trong value help chưa chứng minh có quyền lưu chứng từ. [SAP Help – How to Define Authorizations Based on Restrictions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/c926d691d7144f7dba16f8e12ad81d28.html?locale=en-US&state=PRODUCTION&version=2608.500).

Dùng Maintain Business Roles cùng các công cụ thông tin quyền phù hợp để đối chiếu catalog, IAM app nếu áp dụng và restriction mà chức năng thực tế hỗ trợ. Không tự giả định mọi trường tổ chức trên màn hình đều là restriction khả dụng.

### Bước C2 — Kiểm tra toàn bộ vai trò hiệu lực

U-OLD, U-NEW và U-READ phải có phạm vi như ma trận đầu bài. Kiểm tra các vai trò khác đang gán cho từng người, không chỉ vai trò vừa sửa.

SAP nêu hệ thống tổng hợp quyền từ nhiều business role; một role có quyền rộng hơn có thể làm kết quả thực tế vượt phạm vi của role bạn đang kiểm tra. Vì vậy, một tài khoản quản trị có thêm role nghiệp vụ không phải tài khoản đối chứng tốt cho ca bị từ chối. [SAP Help – Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html).

Sau thay đổi, thực hiện các bước cập nhật phiên được môi trường yêu cầu rồi đọc lại quyền. Ghi rõ tài khoản dùng cho từng ca; không đổi tài khoản giữa chừng mà giữ nguyên tên người dùng trong bằng chứng.

### Bước C3 — Chạy ma trận quyền trước khi xử lý tiếp đơn chính

| Mã kiểm tra | Người dùng và hành động | Kỳ vọng |
|---|---|---|
| Q-01 | U-OLD mở đơn đối chứng thuộc 1100 / 10 / 00 | Xem được |
| Q-02 | U-NEW truy cập đơn đối chứng cũ bằng số thật | Không xem được theo ma trận |
| Q-03 | U-OLD thử tạo đơn ở 2100 / 10 / 00 với dữ liệu hợp lệ | Không tạo được do quyền |
| Q-04 | U-NEW tạo đơn chính ở 2100 / 10 / 00 | Tạo được |
| Q-05 | U-READ mở đơn chính bằng số đã tạo | Xem được |
| Q-06 | U-READ thử sửa đơn chính khi đơn còn ở trạng thái cho phép sửa | Không lưu thay đổi |
| Q-07 | U-READ thử tạo đơn mới ở sales area mới | Không tạo được |
| Q-08 | U-OLD truy cập đơn chính bằng số thật | Không xem được theo ma trận |

Q-04 tạo **một đơn chính** dùng cho phần sau, không tạo thêm một đơn giống hệt để thử quyền lần nữa.

Với ca không được phép tạo, dùng dữ liệu hợp lệ để việc thất bại có thể được quy về quyền. Nếu nhập một khách hàng chưa mở rộng rồi nhận lỗi dữ liệu chủ, bạn chưa kiểm tra được quyền tạo.

Với Q-06, thực hiện trước giao hàng để tránh nhầm một giới hạn trạng thái chứng từ với giới hạn quyền. Nếu việc tạo hoặc sửa ngoài quyền mong đợi lại thành công, ghi nhận lỗi và số chứng từ phát sinh, dừng nhánh kiểm tra đó rồi xử lý theo quy trình bài thực hành. Không tiếp tục xuất hàng cho các chứng từ phát sinh ngoài kế hoạch.

### Bước C4 — Phân biệt lỗi tìm kiếm với kiểm soát truy cập

Không thấy đơn trong danh sách có thể do bộ lọc, ngày, trạng thái hoặc biến thể. Cần đối chiếu số chứng từ thật và thử cách truy cập được hỗ trợ, đồng thời đọc thông báo thực tế.

Ngược lại, việc một user bị từ chối mở chi tiết chưa chứng minh dữ liệu không tồn tại. Dùng tài khoản được phép để xác nhận chính chứng từ ấy có ở đúng môi trường.

Không yêu cầu mọi thông báo phải có cùng câu chữ ở mọi release. Bằng chứng cần nêu hành động, đối tượng, kết quả và nguyên nhân đã xác minh.

## 6. Phần D — Tạo và kiểm tra đơn bán hàng chính

### Bước D1 — Nhập dữ liệu bằng U-NEW

Dùng ứng dụng tạo đơn được cấp, chẳng hạn Create Sales Orders hoặc Manage Sales Orders – Version 2 tùy chức năng của môi trường. Chọn loại đơn tiêu chuẩn đã chuẩn bị cho ca, không tự suy mã loại đơn từ một hệ thống khác.

Nhập:

- Sales area 2100 / 10 / 00.
- CUST-011 và các partner function đúng dữ liệu.
- PROD-011, lượng 10 EA.
- Ngày yêu cầu giao hợp lệ.
- Tham chiếu riêng để nhận diện ca, ví dụ LAB-SO-011.

Đọc lại đơn vị bán từ đầu. Nếu mặc định của user đưa về 1100, sửa lựa chọn về đúng phạm vi trước khi tiếp tục. Một đơn lưu được ở sales area cũ không hoàn thành yêu cầu.

SAP Help phân biệt các ứng dụng tạo/quản lý đơn và cho phép xem process flow với chuỗi chứng từ liên quan. Hãy dùng ứng dụng sẵn có, không coi mọi phiên bản ứng dụng có cùng vị trí nút. [SAP Help – Manage Sales Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ce158e56ba281e5ee10000000a4450e5.html).

### Bước D2 — Kiểm tra trước và sau Save

Đọc lại:

| Trường hoặc kết quả | Cần xác minh |
|---|---|
| Sales area | 2100 / 10 / 00 |
| Khách hàng và đối tác | Khớp dữ liệu của ca |
| Sản phẩm, lượng và đơn vị | PROD-011, 10 EA |
| Giá thuần và đơn vị giá | 200.000 VND cho 1 EA |
| Nhà máy | 1100 |
| Lượng/ngày xác nhận | Đáp ứng ca giao đủ 10 EA theo dữ liệu chuẩn bị |
| Shipping point | SH01 theo thiết kế ca |
| Thuế | Kết quả T khớp dữ kiện thử |
| Trạng thái | Không còn thiếu dữ liệu hoặc chặn ngoài dự kiến |
| Số đơn | Ghi số thực tế do hệ thống cấp |

Nếu lượng xác nhận khác 10 EA, không sửa tồn hoặc tắt kiểm tra chỉ để đạt số lượng. Xác định nguyên nhân trước khi thực hiện giao hàng.

Lưu đơn và đọc lại nội dung bằng số vừa cấp. Ghi trạng thái đơn, người tạo và tham chiếu. Ở bước này, việc có số đơn chưa chứng minh đã xuất kho hay có công nợ.

Trong ca bán tiêu chuẩn được giả định, chưa có chuyển động hàng hoặc bút toán doanh thu chỉ vì tạo đơn. Những đối tượng và sự kiện đặc biệt khác nằm ngoài ca này.

Sau Save, thực hiện Q-05, Q-06 và Q-08 khi đơn còn phù hợp để kiểm tra quyền, rồi mới tiếp tục luồng logistics.

## 7. Phần E — Giao hàng, xuất kho và kiểm chứng tồn

### Bước E1 — Tạo outbound delivery có tham chiếu

Người phụ trách logistics tạo giao hàng từ đúng đơn chính theo ứng dụng và ngày giao phù hợp. Xác minh:

- Tham chiếu về số đơn đã ghi.
- Dòng sản phẩm và lượng giao 10 EA.
- Nhà máy 1100, vị trí lưu kho 0001.
- Ship-to và shipping point đúng.
- Các trạng thái cần thiết cho picking và goods issue.

Không lập một giao hàng không tham chiếu rồi kết luận luồng của đơn chính đã chạy được.

### Bước E2 — Hoàn tất picking và post goods issue

Thực hiện picking 10 EA và các bước kho mà môi trường của ca yêu cầu. Sau đó post goods issue đúng một lần cho giao hàng chính.

SAP mô tả goods issue giảm lượng và giá trị tồn kho, tạo material document và các chứng từ kế toán liên quan theo nghiệp vụ. Document flow được cập nhật để liên kết các bước. [SAP Learning – Executing the Shipping Process](https://learning.sap.com/courses/executing-basic-erp-processes-with-sap-s-4hana/executing-the-shipping-process).

Đọc kết quả thực tế:

- Trạng thái goods issue của delivery.
- Số material document.
- Lượng và nơi xuất.
- Chứng từ kế toán liên quan.
- Tồn sau theo cùng phạm vi dùng để đọc tồn đầu.

Nếu không đủ quyền xem bút toán, người phụ trách FI cung cấp bằng chứng; không cấp cho người tạo đơn mọi quyền kế toán để thuận tiện.

### Bước E3 — Đối chiếu lượng và giá trị

Tính kết quả từ dữ kiện đầu bài trước khi xem phần gợi ý:

1. Tồn cuối theo lượng là bao nhiêu?
2. Giá trị xuất kho theo standard price là bao nhiêu?
3. Giá trị tồn còn lại theo các giả định của ca là bao nhiêu?
4. Nhóm tài khoản nào tăng/giảm theo kỳ vọng?

Không dùng giá bán để tính giá trị xuất kho. Một đơn bán có giá cao hơn giá vốn không làm giá trị tồn bị giảm theo giá bán.

Khi đọc kế toán, đối chiếu tổng theo vai trò tài khoản; số dòng thực tế có thể khác tùy thiết kế sổ cái hoặc phân tách. Nếu có cơ chế định giá hay xử lý ngoài giả định ca, ghi rõ trước khi đánh giá.

## 8. Phần F — Hóa đơn và kết quả kế toán

### Bước F1 — Tạo billing document cho đúng luồng

Người phụ trách billing dùng chứng từ đến hạn hoặc tham chiếu giao hàng chính theo quy trình đã chuẩn bị. Kiểm tra:

- Đúng delivery và lượng đã giao.
- Sales organization liên quan là 2100.
- Customer/payer và tiền tệ đúng.
- Giá thuần, thuế và tổng tiền.
- Loại billing phù hợp, không dùng pro forma để thay cho hóa đơn phải hạch toán.

Luồng Sell from Stock được SAP mô tả đi từ đơn, giao hàng, goods issue đến billing và các kết quả tài chính tương ứng. Đây là luồng dùng cho ca, không phải mô hình cho mọi loại bán hàng. [SAP Learning – Understanding the Sell from Stock Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-fundamental-business-processes/understanding-the-sell-from-stock-process_f487b5b8-429f-4f14-bacf-39d063789bad).

### Bước F2 — Kiểm tra chuyển sang FI

Sau khi tạo billing, kiểm tra trạng thái posting. Hệ thống có thể hạch toán tự động theo thiết lập hoặc cần bước release/post phù hợp. Không mặc định tạo được billing là đã có journal entry.

SAP hướng dẫn kiểm tra posting và cho biết nếu chuyển sang FI thành công thì có journal entry; khi không thành công, cần đọc lý do còn thiếu hoặc lỗi. [SAP Help – Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Mở chính journal entry liên quan để đối chiếu:

| Nội dung | Cần kiểm tra |
|---|---|
| Company code | 1000 |
| Tham chiếu | Liên kết đúng billing của ca |
| Khách hàng | CUST-011 hoặc định danh tài chính tương ứng đã xác minh |
| Doanh thu thuần | Theo 10 EA và giá đã chuẩn bị |
| Thuế | T, đúng dữ liệu thử |
| Tổng phải thu | Giá thuần cộng T |
| Ngày và kỳ | Đúng ngày được cấp cho ca |
| Tài khoản/đối tượng liên quan | Đúng thiết kế tài chính đã chuẩn bị |

Bài không thực hiện thu tiền. Sau hóa đơn đã hạch toán, công nợ có thể vẫn mở theo trạng thái mong đợi. Không gọi “chưa được thanh toán” là lỗi của việc thêm sales organization.

### Bước F3 — Truy vết document flow

Từ đơn chính, theo dõi liên kết:

**Sales order → outbound delivery → goods issue/material document → billing document → journal entry liên quan.**

Không giả định mọi màn hình process flow hiển thị tất cả các đối tượng theo cùng cách. SAP lưu ý process flow có thể giản lược theo bối cảnh, trong khi document flow của ứng dụng khác có thể hiển thị chuỗi đầy đủ hơn. Cần dùng điều hướng và quyền phù hợp để lấy bằng chứng. [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output).

Ghi số thực tế và mối liên hệ giữa chứng từ. Một ảnh hóa đơn cùng số tiền nhưng không có tham chiếu chưa chứng minh nó thuộc đơn chính.

## 9. Phần G — Kiểm tra hồi quy phạm vi cũ

Sau khi ca mới hoàn thành, kiểm tra các điều kiện của đơn vị cũ:

- Sales area 1100 / 10 / 00 vẫn tồn tại và quan hệ cần thiết không bị thay ngoài yêu cầu.
- U-OLD vẫn truy cập được đơn đối chứng cũ.
- U-NEW và U-READ không nhận thêm quyền ở sales area cũ.
- Dữ liệu khách hàng/sản phẩm trong phạm vi cũ không bị ghi đè sai.
- Quy tắc giá cũ và phạm vi hiệu lực không bị thay ngoài ca.

Không cần tạo thêm giao hàng và bút toán chỉ để chứng minh một cấu hình cũ vẫn hiển thị đúng. Chọn ca hồi quy đủ để đánh giá những phần có khả năng bị ảnh hưởng; nếu phạm vi thay đổi thực tế rộng hơn, bổ sung kiểm thử tương ứng.

Ghi nhận cả kết quả đúng và sai. Việc đơn mới hoàn tất không bù cho một lỗi quyền làm người dùng xem được chứng từ ngoài phạm vi.

## 10. Bộ bằng chứng cần nộp

| Nhóm | Bằng chứng tối thiểu |
|---|---|
| Ngữ cảnh | Workspace, target, môi trường chạy, landscape và thời điểm |
| Tổ chức | Sales organization 2100, sales area 2100 / 10 / 00 và quan hệ nhà máy |
| Triển khai | Trạng thái và định danh thay đổi có mặt tại môi trường chạy |
| Dữ liệu chủ | Phạm vi khách hàng, sản phẩm và giá dùng cho ca |
| Quyền | Tài khoản, vai trò hiệu lực, hành động Q-01 đến Q-08 và kết quả |
| Đơn chính | Số đơn, sales area, sản phẩm, lượng, giá, plant và trạng thái |
| Logistics | Số delivery, material document, lượng xuất và tồn sau |
| Billing/FI | Số billing, posting status, journal entry, company code và số tiền |
| Chuỗi tham chiếu | Quan hệ từ đơn chính đến các chứng từ liên quan |
| Hồi quy | Kết quả kiểm tra phạm vi cũ |
| Vấn đề | Thông báo, dữ liệu đầu vào, nguyên nhân và trạng thái khắc phục |

Mẫu ghi cho từng kiểm tra:

> Mã kiểm tra: …  
> Người dùng và môi trường: …  
> Đầu vào/chứng từ: …  
> Kết quả kỳ vọng: …  
> Kết quả quan sát: …  
> Bằng chứng: …  
> Kết luận: đạt / chưa đạt / chưa xác minh.  
> Việc còn lại: …

Không điền số chứng từ mẫu vào báo cáo như số thực tế. Không ghi mật khẩu hoặc mã xác thực trong bằng chứng quyền.

## 11. Câu hỏi tự xử lý trước khi xem gợi ý

1. Từ bộ dữ liệu chính, hãy tính giá thuần của đơn, giá trị xuất kho, tồn cuối và giá trị tồn còn lại.
2. Tổng phải thu được biểu diễn thế nào khi thuế đúng của ca là T?
3. U-NEW tạo được đơn ở 1100 / 10 / 00 nhưng không tạo được ở 2100 / 10 / 00. Điều đó có hoàn thành ca mới không?
4. Q-03 thất bại vì CUST-011 chưa có sales area mới. Có thể kết luận U-OLD bị hạn chế quyền đúng không?
5. U-READ không sửa được một đơn đã hoàn tất. Vì sao bằng chứng ấy chưa đủ cho ca chỉ đọc?
6. Billing có số nhưng chưa có journal entry. Cần phân loại trạng thái và kiểm tra gì?
7. Tồn sau là 40 EA nhưng delivery chính ghi xuất từ vị trí khác 0001. Có thể kết luận logistics đạt không?
8. Role vừa sửa đã hạn chế 2100 nhưng U-OLD vẫn xem được đơn mới. Cần kiểm tra lớp nào trước khi sửa tổ chức?
9. Một ứng dụng không hiện toàn bộ chuỗi FI. Vì sao không thể chỉ từ đó kết luận chưa phát sinh bút toán?
10. Nếu đã tạo nhầm thêm một đơn thử, có nên đưa đơn ấy qua giao hàng để “hoàn tất hết” không?

## 12. Gợi ý tự đối chiếu và kết quả mong đợi

### 12.1. Số lượng và giá trị của ca chính

| Đại lượng | Phép tính | Kết quả |
|---|---|---:|
| Giá thuần đơn/billing đủ lượng | 10 × 200.000 | 2.000.000 VND |
| Giá trị xuất kho | 10 × 120.000 | 1.200.000 VND |
| Tồn cuối | 50 − 10 | 40 EA |
| Giá trị tồn đầu theo giả định | 50 × 120.000 | 6.000.000 VND |
| Giá trị tồn cuối theo giả định | 40 × 120.000 | 4.800.000 VND |
| Chênh giữa doanh thu thuần và giá vốn của ca | 2.000.000 − 1.200.000 | 800.000 VND |
| Tổng phải thu | 2.000.000 + T | Phụ thuộc T đã xác minh |

800.000 VND chỉ là chênh giữa doanh thu thuần và giá vốn trong giả định đơn giản. Không gọi đó là lợi nhuận sau mọi chi phí của doanh nghiệp.

Kỳ vọng kế toán tổng quát của ca:

- Tại goods issue: giảm tồn kho và ghi nhận giá vốn tổng 1.200.000 VND theo thiết kế đã giả định.
- Khi billing được hạch toán FI: ghi nhận phải thu 2.000.000 + T, doanh thu thuần 2.000.000 và thành phần thuế T theo cấu hình thử nghiệm.

Đối chiếu đúng company code 1000, tài khoản và ngày. Tổng Nợ bằng tổng Có chưa đủ nếu company code hoặc tài khoản sai.

### 12.2. Tổ chức và đơn hàng

Đơn đúng phải mang sales area **2100 / 10 / 00**, cùng dữ liệu 10 EA và các tham chiếu của ca. Đơn được tạo ở 1100 / 10 / 00 không thay thế kết quả này dù lượng và tiền giống nhau.

Quan hệ sales organization–company code, distribution chain–plant và dữ liệu chủ phải được kiểm tra riêng. Tạo một sales organization mới không tự bảo đảm mọi phần còn lại đã sẵn sàng.

### 12.3. Quyền truy cập

Q-03 bị chặn bởi dữ liệu khách hàng chưa mở rộng chưa chứng minh quyền đúng. Cần hoàn thiện đầu vào hợp lệ rồi kiểm tra lại với tài khoản có phạm vi quyền đã xác minh.

U-READ không sửa được đơn đã hoàn tất có thể do trạng thái. Vì vậy ca chỉ đọc được thực hiện khi đơn chính còn có thể sửa bởi U-NEW. Cần chứng minh cùng một đối tượng, ở trạng thái tương đương, user được phép sửa được còn U-READ không lưu sửa được.

Nếu U-OLD vẫn xem được đơn mới, kiểm tra toàn bộ role, quyền đọc và chức năng thực tế của tài khoản. Không sửa mã tổ chức để che một cấu hình quyền rộng hơn.

### 12.4. Logistics và tài chính

Tổng tồn đúng nhưng xuất sai vị trí vẫn là sai ca. Phải đọc material document và vị trí thực tế. Cùng một tổng số không chứng minh phân bố tồn đúng.

Billing có số nhưng chưa có journal entry cần được xem theo posting status và thông báo. Không gán nhãn “đã hạch toán” chỉ vì trạng thái ứng dụng trông hoàn tất. Cần mở đúng chứng từ tài chính và kiểm tra tham chiếu.

Nếu process flow không hiển thị mọi đối tượng, dùng ứng dụng hoặc document flow phù hợp, đồng thời kiểm tra quyền xem. Không nhầm cách hiển thị giản lược với việc không phát sinh bút toán.

### 12.5. Chứng từ phát sinh ngoài kế hoạch

Không đưa một đơn thử thừa qua giao hàng chỉ để làm nó trông hoàn tất. Ghi nhận số, trạng thái và nguyên nhân; xử lý theo quy trình thực hành phù hợp với chứng từ hiện có. Nếu đã có chứng từ tiếp theo, phải xem chuỗi phụ thuộc trước khi điều chỉnh.

## 13. Bảng chẩn đoán khi ca chưa đạt

| Hiện tượng | Hướng kiểm tra ban đầu |
|---|---|
| Không thấy sales organization mới ở môi trường chạy | Workspace/target, trạng thái triển khai và import theo landscape |
| Có 2100 nhưng không dùng được sales area | Tổ hợp 2100 / 10 / 00 và trạng thái các quan hệ |
| Khách hàng không dùng được | Phạm vi sales area, partner function, trạng thái và quyền dữ liệu |
| Sản phẩm không nhập được hoặc plant sai | Distribution chain, plant data và các giá trị mặc định |
| Không có giá hoặc giá sai | Điều kiện giá, hiệu lực, đơn vị giá, khóa dữ liệu và phân tích giá |
| Không tạo giao hàng | Lượng/ngày xác nhận, block, plant, shipping point và thiết lập ca |
| Không post goods issue | Trạng thái picking/kho, lượng, vị trí, kỳ và quyền |
| Billing không sang FI | Posting status, thông báo, xác định tài khoản, dữ liệu tài chính và kỳ |
| User xem được ngoài phạm vi | Toàn bộ quyền hiệu lực và restriction của chức năng |
| Không thấy chứng từ trong danh sách | Đúng môi trường, số thật, bộ lọc và quyền truy cập |

Đây là hướng điều tra, không phải kết luận tự động. Cần ghi thông báo và dữ liệu thực tế để xác định nguyên nhân.

Khi sửa lỗi, sửa đúng lớp rồi kiểm tra lại ca bị ảnh hưởng. Không nới quyền, đổi tài khoản hoặc thay tổ chức hàng loạt để đạt một bước. Nếu thay đổi làm rộng phạm vi, cập nhật bản kê và các ca hồi quy cần thiết.

## 14. Điều kiện hoàn tất bài thực hành

Bài đạt khi đủ các kết quả:

- Sales organization mới, sales area và các quan hệ của ca đã được xác minh ở môi trường chạy.
- Khách hàng, sản phẩm, giá và dữ liệu liên quan phù hợp phạm vi mới.
- Các ca quyền tạo, sửa, xem và bị từ chối có bằng chứng đúng nguyên nhân.
- Đơn chính đi qua chuỗi chứng từ dự kiến với lượng, giá trị và tham chiếu đúng.
- Tồn kho, giá vốn, billing và phải thu được đối chiếu theo giả định đã nêu.
- Phạm vi cũ vẫn đáp ứng các tiêu chí hồi quy.
- Chứng từ thử thừa và vấn đề còn lại được nhận diện, không bị bỏ qua trong báo cáo.

Kết quả cuối cùng phải nối được ba phần: tổ chức nào xử lý giao dịch, ai được phép thực hiện và chứng từ nào chứng minh nghiệp vụ đã được ghi nhận đúng. Đó là cơ sở để đánh giá một thay đổi tổ chức trong SAP Functional vượt ra ngoài việc chỉ tạo thêm một mã trên màn hình.
