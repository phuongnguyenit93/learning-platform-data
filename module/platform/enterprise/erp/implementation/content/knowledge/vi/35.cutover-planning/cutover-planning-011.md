# Duy trì nghiệp vụ trong cửa sổ dừng và nhập bù giao dịch có kiểm soát

## 1. Mục tiêu và nguyên tắc

Trong dự án **ERP_IMPLEMENTATION**, cutover là giai đoạn chuyển từ hệ thống đang vận hành sang hệ thống ERP đích. Để chốt dữ liệu, dừng tác vụ, chuyển số dư, kiểm tra tích hợp và xác nhận hệ thống mới, dự án thường phải giới hạn hoặc tạm dừng một số giao dịch. Nếu doanh nghiệp không chuẩn bị cách duy trì nghiệp vụ trong thời gian này, đơn hàng, yêu cầu mua, giao dịch kho, hóa đơn và hoạt động tại hiện trường có thể bị gián đoạn hoặc được ghi nhận trùng sau khi hệ thống mở lại.

**Duy trì nghiệp vụ trong cửa sổ dừng và nhập bù giao dịch có kiểm soát** là việc xác định giao dịch nào được phép tiếp tục, giao dịch nào phải tạm giữ, cách ghi nhận ngoại tuyến trong thời gian hệ thống dừng, cách bảo toàn chứng từ và phê duyệt, rồi nhập bù đúng một lần vào hệ thống được chọn sau cutover. Hoạt động này phải gắn với thời điểm chốt dữ liệu, quyết định go/no-go, phương án quay lui và đối soát sau mở hệ thống.

Mục tiêu là:

1. Duy trì các hoạt động thiết yếu đã được phê duyệt trong cửa sổ dừng.
2. Bảo đảm mỗi giao dịch có một mã nhận diện, thời điểm và người chịu trách nhiệm.
3. Tránh ghi nhận trùng hoặc bỏ sót khi chuyển từ hệ thống cũ sang ERP mới.
4. Bảo toàn phê duyệt, chứng từ gốc, kiểm soát tồn kho và dấu vết kiểm toán.
5. Phân biệt dữ liệu tại thời điểm chốt với giao dịch phát sinh sau thời điểm chốt.
6. Có tiêu chí rõ để tiếp tục cutover hoặc quay lui trước khi hết cửa sổ phục hồi.
7. Đối chiếu và bàn giao đầy đủ sau khi hệ thống được mở lại.

Nguyên tắc quan trọng là một giao dịch chỉ được ghi nhận chính thức một lần trên một hệ thống được chỉ định. Sổ ghi nhận ngoại tuyến là cơ chế kiểm soát tạm thời và nguồn bằng chứng cho nhập bù; nó không phải một hệ thống sổ cái thứ hai.

## 2. Phạm vi và các trạng thái hệ thống

### 2.1. Phân biệt các mốc

| Mốc | Ý nghĩa | Kiểm soát cần có |
|---|---|---|
| Freeze start | Bắt đầu hạn chế giao dịch và thay đổi dữ liệu nguồn. | Thông báo phạm vi, dừng job/interface theo kế hoạch. |
| Source snapshot | Ảnh dữ liệu được chốt tại thời điểm xác định. | Ghi thời điểm, timezone, tổng kiểm soát và người xác nhận. |
| Downtime window | Khoảng thời gian một phần hoặc toàn bộ chức năng không được sử dụng. | Quy định hoạt động được phép, hoạt động phải dừng và kênh hỗ trợ. |
| Migration/load | Nạp dữ liệu, số dư và khoản mở vào môi trường đích. | Kiểm soát batch, dependency, log và chống nạp trùng. |
| Validation | Đối chiếu dữ liệu, quyền, tích hợp và khả năng phục hồi. | Bằng chứng và chữ ký của các owner. |
| Go/no-go decision | Quyết định mở hệ thống đích hoặc quay lui. | Mốc quyết định cuối và người có thẩm quyền. |
| Reopen | Cho phép giao dịch chính thức trên hệ thống đã chọn. | Công bố hệ thống ghi nhận chính thức và thời điểm hiệu lực. |
| Back-entry/reconciliation | Nhập bù và đối chiếu giao dịch phát sinh trong downtime. | Mã ngoại tuyến, nhập đúng một lần và đối soát sau nhập. |

### 2.2. Không đồng nhất freeze, downtime và reopen

Freeze có thể bắt đầu trước khi hệ thống ngừng truy cập. Trong thời gian freeze, người dùng có thể chỉ được tra cứu hoặc hoàn tất một số giao dịch đang dở. Downtime là thời gian các chức năng bị khóa hoặc không được dùng để ghi nhận. Reopen chỉ xảy ra sau quyết định chính thức và thông báo rõ hệ thống nào là nơi ghi nhận giao dịch.

Nếu hệ thống cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp, phải quy định rõ hệ thống nào là system of record cho từng loại giao dịch và mốc thời gian. Không để người dùng tự chọn hệ thống theo sự tiện lợi.

### 2.3. Phân loại giao dịch trong cửa sổ dừng

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Dừng hoàn toàn | Thanh toán, ghi sổ, thay đổi master data nhạy cảm, giao dịch làm thay đổi số dư đang được chốt. | Chờ hệ thống được mở và quy trình được phê duyệt. |
| Có thể ghi nhận ngoại tuyến | Đơn hàng hoặc yêu cầu vận hành đã được cho phép trong kế hoạch cutover. | Ghi vào sổ ngoại tuyến có mã duy nhất, người duyệt và chứng từ. |
| Chỉ được tra cứu | Kiểm tra trạng thái, đối chiếu thông tin đã chốt. | Chỉ đọc, không tạo hoặc sửa giao dịch. |
| Phải giữ chờ | Giao dịch thiếu phê duyệt, dữ liệu không đủ hoặc có rủi ro kiểm soát. | Ghi nhận yêu cầu, không thực hiện bước tạo tác động tài chính/kho. |
| Giao dịch khẩn cấp | Hoạt động ảnh hưởng an toàn, tuân thủ hoặc duy trì sản xuất. | Dùng phương án khẩn cấp đã phê duyệt, có xác nhận và hậu kiểm. |

Danh sách giao dịch được phép phải do process owner, vận hành và các control owner phê duyệt trước cutover. Không mặc định mọi giao dịch có thể chuyển sang biểu mẫu giấy.

## 3. Thiết kế phương án duy trì nghiệp vụ

### 3.1. Phân tích mức độ thiết yếu

Với từng quy trình, đánh giá:

- Tác động nếu dừng trong 30 phút, 2 giờ, một ca hoặc một ngày.
- Có ảnh hưởng tới an toàn, sản xuất, giao hàng hoặc nghĩa vụ pháp lý không.
- Có thể trì hoãn giao dịch mà không gây hậu quả không thể khắc phục không.
- Có phương án thay thế đã được kiểm soát không.
- Số lượng giao dịch dự kiến trong downtime.
- Ai có thể phê duyệt và ai có thể thực hiện ngoại tuyến.
- Cần dữ liệu nào để nhập bù sau reopen.

Ưu tiên bảo đảm an toàn, kiểm soát tài chính và tính toàn vẹn dữ liệu. Không duy trì một giao dịch chỉ vì người dùng quen thực hiện hằng ngày nếu giao dịch đó có thể tạo ra số dư không thể đối chiếu.

### 3.2. Lập danh mục giao dịch

| Quy trình | Giao dịch | Trong downtime | Người ghi nhận | Người phê duyệt | Cách nhập bù |
|---|---|---|---|---|---|
| Bán hàng | Tiếp nhận yêu cầu/đơn khẩn | Chỉ nếu được phê duyệt | Sales operator | Sales supervisor | Tạo order sau reopen, giữ mã offline |
| Kho | Xuất hàng thiết yếu | Chỉ theo danh sách/phiếu đã duyệt | Thủ kho | Warehouse supervisor | Ghi goods issue theo chứng từ ngoại tuyến |
| Mua hàng | Yêu cầu mua khẩn | Có thể ghi yêu cầu, chưa tạo PO chính thức nếu không được phép | Requester | Budget/process owner | Tạo PR/PO sau reopen theo phê duyệt |
| Sản xuất | Ghi nhận sản lượng tại hiện trường | Dùng biểu mẫu đã duyệt | Tổ trưởng/production clerk | Production supervisor | Nhập confirmation sau reopen |
| AP/AR | Nhận chứng từ hoặc ghi nhận thông tin | Tiếp nhận và đánh dấu chờ | AP/AR clerk | Process owner theo chính sách | Hạch toán sau khi hệ thống được mở |
| Tài chính | Thanh toán/ghi sổ | Thường phải dừng trừ phương án khẩn cấp đã duyệt | Vai trò được ủy quyền | Finance controller | Ghi nhận theo quy trình được chọn |

Đây là mẫu thiết kế, không phải danh sách mặc định. Dự án phải xác định chính xác giao dịch nào được phép ngoại tuyến và giới hạn số tiền/số lượng nếu cần.

### 3.3. Quyết định có dùng biểu mẫu ngoại tuyến hay không

Chỉ cho phép giao dịch ngoại tuyến khi:

- Nhu cầu kinh doanh được xác nhận là thiết yếu.
- Có biểu mẫu hoặc sổ ghi nhận được kiểm soát.
- Có mã giao dịch duy nhất và quy tắc chống trùng.
- Có người thực hiện và người phê duyệt theo phân nhiệm.
- Có cách xác minh dữ liệu, chứng từ và số lượng.
- Có owner nhập bù và người kiểm tra sau nhập.
- Có thể đối soát với hệ thống nguồn/đích.

Nếu không đáp ứng các điều kiện này, chuyển giao dịch sang trạng thái chờ thay vì cho phép xử lý tùy ý.

## 4. Sổ giao dịch ngoại tuyến

### 4.1. Mục đích

Sổ giao dịch ngoại tuyến (offline transaction register) là danh sách kiểm soát mọi giao dịch được phép phát sinh trong downtime. Mỗi giao dịch phải được ghi ngay khi phát sinh, không chờ tới cuối ca mới tổng hợp từ trí nhớ.

Sổ có thể là biểu mẫu đánh số, file được bảo vệ quyền truy cập hoặc công cụ continuity đã được phê duyệt. Phải có người quản lý sổ, quyền sửa, lịch sử thay đổi và cơ chế khóa phiên bản. Không dùng nhiều file cá nhân rời rạc mà không có danh sách tổng hợp chính thức.

### 4.2. Trường dữ liệu tối thiểu

| Trường | Mục đích |
|---|---|
| Offline ID | Mã duy nhất, ví dụ OFF-09. |
| Source/reference ID | Mã đơn/chứng từ gốc nếu có. |
| Transaction type | Loại giao dịch và quy trình. |
| Business unit/legal entity | Pháp nhân, nhà máy, kho hoặc đơn vị. |
| Event timestamp | Thời điểm phát sinh, kèm timezone. |
| Recorded timestamp | Thời điểm được ghi vào sổ. |
| Requester/operator | Người yêu cầu và người thực hiện. |
| Approver | Người phê duyệt theo chính sách. |
| Counterparty | Khách hàng, nhà cung cấp hoặc đơn vị liên quan. |
| Item/service | Mã hàng/dịch vụ và mô tả. |
| Quantity/UOM | Số lượng và đơn vị. |
| Amount/currency | Giá trị và tiền tệ nếu có. |
| Source document | Phiếu, email hoặc bằng chứng gốc được phép lưu. |
| Status | Draft, approved, held, ready for entry, entered, reconciled, cancelled. |
| Target system | Hệ thống sẽ ghi nhận sau reopen. |
| Target document ID | ID chứng từ được tạo sau nhập bù. |
| Entered by/at | Người và thời điểm nhập bù. |
| Checked by/at | Người và thời điểm kiểm tra. |
| Exception/reference | Lý do giữ, từ chối hoặc xử lý đặc biệt. |

Không phải mọi loại giao dịch đều cần mọi trường. Chủ quy trình có thể bổ sung trường bắt buộc theo nghiệp vụ, nhưng không được bỏ các trường định danh, thời điểm, người chịu trách nhiệm và trạng thái.

### 4.3. Mã giao dịch duy nhất

Mã offline phải:

- Duy nhất trong toàn bộ đợt cutover, không chỉ trong một phòng ban.
- Không tái sử dụng sau khi hủy.
- Được ghi trên chứng từ nguồn và khi nhập bù.
- Có thể tra cứu để xác định đã nhập hay chưa.
- Không phụ thuộc vào tên người dùng hoặc mô tả tự do.

Nếu có nhiều địa điểm, có thể phân dải mã theo đơn vị nhưng vẫn phải có cơ chế kiểm tra duy nhất toàn đợt. Một mã bị hủy vẫn giữ lại để audit và không cấp lại cho giao dịch khác.

### 4.4. Kiểm soát chỉnh sửa

- Người ghi không tự phê duyệt giao dịch nếu vi phạm SoD.
- Mọi sửa đổi phải có lý do, người sửa và thời điểm.
- Không xóa dòng đã phê duyệt hoặc đã nhập.
- Hủy giao dịch phải có trạng thái và người phê duyệt.
- Sổ được chốt theo từng mốc và lưu bản read-only.
- Người nhập bù không tự xác nhận đối soát nếu cần kiểm tra độc lập.

## 5. Duy trì kiểm soát khi thao tác ngoại tuyến

### 5.1. Phê duyệt

Nếu quy trình yêu cầu phê duyệt, downtime không làm mất yêu cầu đó. Có thể dùng chữ ký hoặc phương thức thay thế được tổ chức phê duyệt, nhưng phải lưu người duyệt, thời điểm, phạm vi và căn cứ. Không dùng tài khoản của người khác hoặc chấp nhận một tin nhắn không xác thực làm phê duyệt chính thức nếu chính sách không cho phép.

### 5.2. Kiểm soát số lượng và giá trị

Với giao dịch kho, ghi mã hàng, batch/serial, kho, vị trí, số lượng, đơn vị và người giao/nhận. Với giao dịch tài chính, ghi tiền tệ, số tiền, đối tượng, chứng từ nguồn và phê duyệt. Khi không thể xác minh, giữ giao dịch chờ.

Nếu có giới hạn ngoại tuyến, ghi rõ ngưỡng số lượng/giá trị và người được quyền phê duyệt ngoại lệ. Không tự chia một giao dịch lớn thành nhiều giao dịch nhỏ để né hạn mức.

### 5.3. An toàn và bảo mật

- Dùng biểu mẫu được phê duyệt, không ghi mật khẩu/token.
- Bảo vệ sổ và chứng từ khỏi truy cập trái phép.
- Không gửi dữ liệu khách hàng, nhân viên hoặc tài khoản qua kênh cá nhân.
- Có bản sao dự phòng và người quản lý bản chính.
- Ghi nhận sự cố mất biểu mẫu hoặc sai lệch ngay khi phát hiện.
- Bảo đảm quy trình ngoại tuyến không tạo rủi ro an toàn tại kho/nhà máy.

### 5.4. Hàng hóa và vật tư trong thời gian dừng

Nếu có xuất/nhập ngoại tuyến được phép, phải có phiếu vật lý hoặc bằng chứng giao nhận, người giao và người nhận, batch/serial và thời điểm. Khu vực hàng chờ nhập bù cần được nhận diện để tránh cấp phát hoặc xuất lần nữa khi ERP chưa phản ánh số lượng.

Không tự điều chỉnh số dư ERP trước khi hệ thống mở lại. Sau khi nhập bù, đối chiếu tồn vật lý, sổ ngoại tuyến và số dư hệ thống.

## 6. Lập lịch cutover và cửa sổ quyết định

### 6.1. Lập đồng hồ cutover

Một kế hoạch cần có các mốc:

1. Freeze và thông báo người dùng.
2. Dừng job, interface và giao dịch theo danh sách.
3. Chụp snapshot nguồn, xác nhận backup/restore point.
4. Chuẩn hóa khóa và nạp theo thứ tự phụ thuộc.
5. Đối chiếu dữ liệu và xử lý lỗi.
6. Kiểm tra quyền, kết nối, tác vụ nền và nhân sự trực.
7. Đạt mốc go/no-go.
8. Mở giao dịch và nhập bù có kiểm soát.

### 6.2. Tính ngược thời gian quay lui

Thời điểm quyết định cuối phải tính từ thời gian cần để quay lui, xác minh và dự phòng:

~~~text
Rollback window = Restore duration
                + Restore verification
                + Contingency buffer

Latest rollback decision = Service deadline - Rollback window
~~~

Không đặt mốc quyết định bằng thời điểm dự kiến hoàn thành migration. Phải để đủ thời gian khôi phục, kiểm tra và thông báo trước thời hạn mở lại.

### 6.3. Các cổng quyết định

| Gate | Câu hỏi | Bằng chứng |
|---|---|---|
| Freeze gate | Tác vụ và giao diện đã dừng đúng phạm vi chưa? | Job/interface stop log, user communication. |
| Snapshot gate | Ảnh nguồn có đủ và có thể khôi phục không? | Snapshot timestamp, control totals, restore point. |
| Load gate | Dữ liệu đã nạp theo dependency và không trùng chưa? | Batch log, source-target counts, error log. |
| Reconciliation gate | Số dư theo đối tác, chứng từ, tài khoản và lượng có khớp không? | Reconciliation reports và sign-off. |
| Operational gate | Quyền, kết nối, tác vụ nền, hỗ trợ và phục hồi đã sẵn sàng chưa? | Access test, interface test, monitoring, roster. |
| Go/no-go gate | Có đủ cửa sổ còn lại và đủ chữ ký không? | Decision pack, risk register, approvals. |
| Reopen gate | Hệ thống chính thức nào nhận giao dịch sau mở? | Reopen notice, timestamp và system-of-record decision. |

## 7. Thực hành CD-09: dữ liệu chốt và đối tượng chuyển đổi

### 7.1. Bối cảnh

Doanh nghiệp CT09 dùng VND, giờ Việt Nam. Nguồn được chốt lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng triệu đồng. Bộ dữ liệu này dùng để diễn tập chuyển đổi/đối chiếu; hai phương án có công cụ và nhật ký riêng, không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử:

| Bên Nợ | Giá trị | Bên Có | Giá trị |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng** | **350** | **Tổng** | **350** |

Giá trị còn lại của tài sản FA-01 là 90 triệu = nguyên giá 120 triệu trừ hao mòn lũy kế 30 triệu. Sổ cái ghi nguyên giá bên Nợ 120 và hao mòn bên Có 30. Không ghi thêm 90 triệu vào sổ cái. Khi chuyển tài sản, hồ sơ TS-01 phải giữ nguyên giá, hao mòn và giá trị còn lại theo đúng trường đích. Nếu khoản mở đã tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

### 7.2. Snapshot là mốc cắt dữ liệu

Ảnh nguồn 20:00 ngày 30/09 là mốc đối chiếu. Các khoản AR-01, AR-02, AP-01, tồn ST-01, tài sản FA-01 và tiền BK-01 phản ánh trạng thái tại thời điểm đó. Mọi giao dịch phát sinh sau 20:00 phải được phân loại là giao dịch trong cửa sổ cutover, không tự ý sửa số snapshot.

AR-01 có hạn 25/09 nên đã quá hạn tại thời điểm chốt; AR-02 có hạn 12/10 nên chưa đến hạn. Khi đối chiếu phải giữ đúng đối tác và hạn thanh toán, không chỉ so tổng công nợ 130 triệu.

## 8. Phát hiện và xử lý lỗi R1

### 8.1. Lỗi chuẩn hóa khóa

Trong lượt R1, bước chuẩn hóa sai rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

| Khoản mở | Đối tác nguồn đúng | Đích đúng | Đích bị ghép ở R1 |
|---|---|---|---|
| AR-01, 80 triệu, quá hạn | A-09 | BP-A | BP-B |
| AR-02, 50 triệu, chưa đến hạn | B-09 | BP-B | BP-A |

R1 vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái cân. Tuy nhiên, chi tiết theo đối tác sai:

| Đối tác | Số dư nguồn mong đợi | R1 thực tế | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Khoản quá hạn AR-01 bị gắn vào sai khách hàng. Đây là lỗi nghiêm trọng dù tổng công nợ và cân đối thử vẫn đúng. Tổng cân không chứng minh khóa đối tác đúng.

### 8.2. Cách phát hiện

Đối chiếu phải thực hiện tối thiểu theo:

- Khóa nguồn và khóa đích.
- Đối tác và pháp nhân.
- Số chứng từ và loại khoản mở.
- Hạn thanh toán/trạng thái quá hạn.
- Số tiền và tiền tệ.
- Tài khoản đối chiếu.

Nếu chỉ so tổng AR 130 triệu, lỗi hoán đổi BP-A/BP-B sẽ không được phát hiện. Phải kiểm tra chi tiết từng khóa nguồn và từng đối tác đích.

### 8.3. Giữ nhật ký và đặt lại đúng cách

Khi phát hiện R1 sai:

1. Dừng việc ký nghiệm thu và dừng nạp thêm các khoản mở liên quan.
2. Giữ nguyên log R1, bảng ánh xạ sai, báo cáo chênh lệch và bằng chứng người thực hiện.
3. Đánh dấu hai dòng sai và liên kết tới lỗi chuẩn hóa khóa.
4. Sửa bảng ánh xạ theo cross-reference đã xác minh.
5. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2.
6. Xác minh các dòng R1 đã được xử lý theo đúng thủ tục và không còn số dư trùng.
7. Chạy lại cùng đầu vào trong lượt R2.

Không xóa nhật ký R1 và không nạp chồng hai khoản mới lên các dòng R1. Việc giữ lịch sử giúp giải thích vì sao số dư thay đổi giữa hai lượt.

### 8.4. Quy tắc thiết kế khóa

- Giữ nguyên mã nguồn đầy đủ, kể cả tiền tố và hậu tố.
- Không rút mã xuống phần số cuối nếu phần đó không duy nhất.
- Dùng cross-reference có phạm vi hệ thống nguồn, pháp nhân và ngày hiệu lực.
- Kiểm tra khóa nguồn có đúng một ánh xạ đích theo quy tắc đã duyệt.
- Kiểm tra khóa đích không bị gán nhầm do trùng tên hoặc hậu tố.
- Lưu cả source key và target key để truy vết.
- Từ chối bản ghi không có mapping rõ ràng thay vì tự ghép gần đúng.

## 9. Chạy R2 và xử lý bản ghi bị từ chối

### 9.1. Tiêu chí R2

R2 phải dùng cùng đầu vào và bảng ánh xạ đã sửa. Kết quả cần có đúng một khoản mở cho từng khóa nguồn:

| Khóa nguồn | Đích mong đợi | Giá trị |
|---|---|---:|
| AR-01 | BP-A | 80 |
| AR-02 | BP-B | 50 |

Không chỉ kiểm tra tổng 130. Phải xác nhận AR-01 vẫn gắn khách A-09/BP-A và giữ hạn 25/09; AR-02 vẫn gắn khách B-09/BP-B và giữ hạn 12/10. Kiểm tra tài khoản đối chiếu, chứng từ và trạng thái.

### 9.2. Chống nạp trùng

Sau khi chạy R2:

- Số dòng theo từng khóa nguồn phải đúng một.
- Mỗi khoản mở phải có một ID đích truy vết được.
- Không còn dòng R1 chưa được đảo/reset hợp lệ.
- Không có khoản mở mới trùng số chứng từ và đối tác.
- Tổng theo đối tác và tổng sổ cái đều khớp.
- Log R1 và R2 được giữ riêng.

Nếu chạy lại cùng đầu vào R2, hệ thống/quy trình phải nhận biết bản ghi đã được xử lý hoặc dùng môi trường đã reset hợp lệ. Không nạp lại để tạo thêm dòng thứ hai.

### 9.3. Nhánh thử thiếu trường bắt buộc của BP-B

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra cơ chế từ chối. Kết quả mong đợi:

1. Bản ghi liên quan bị từ chối với lỗi có thể nhận diện.
2. Không tạo khoản mở thiếu dữ liệu hoặc bản ghi mồ côi.
3. Bản ghi khác không bị nhân đôi do chạy lại.
4. Lưu reject log, khóa nguồn và trường bị thiếu.
5. Bổ sung trường theo nguồn được xác minh.
6. Tải lại đúng bản ghi sau khi sửa, theo cùng quy tắc chống trùng.
7. Đối chiếu lại BP-B, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Nhánh reject này là phép thử riêng, không làm thay đổi kết quả của R2 chính đã được xác minh. Không bỏ trường bắt buộc trong dữ liệu chính để mô phỏng lỗi.

## 10. Kiểm tra sau chuyển đổi và giao dịch phát sinh sau snapshot

### 10.1. Đối chiếu khoản mở và số dư

| Đối tượng | Kiểm tra chi tiết | Tổng/giá trị phải khớp |
|---|---|---:|
| AR | AR-01/BP-A 80; AR-02/BP-B 50; due date và overdue status đúng. | 130 |
| AP | AP-01/BP-C chưa thanh toán. | 70 |
| Inventory | 100 chiếc tại PL1/K01/M01/L01, đơn giá 600.000. | 60 |
| Fixed asset | TS-01 gross 120, accumulated depreciation 30, net book value 90. | 90 giá trị còn lại; GL gross/contra accounts 120/30 |
| Bank | NH-01 khớp sao kê. | 40 |
| Trial balance | Tổng Nợ bằng tổng Có. | 350 mỗi bên |

Đối chiếu khoản mở với tài khoản đối chiếu để tránh nạp số dư hai lần. Dòng tài sản giá trị còn lại 90 không được ghi thêm ngoài nguyên giá 120 và hao mòn 30.

### 10.2. Giao dịch thử thu tiền 20 triệu

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

- BP-A giảm từ 80 xuống 60.
- BP-B giữ nguyên 50.
- Tiền gửi tăng từ 40 lên 60.
- Tổng AR còn 110.

Đây là giao dịch thử sau snapshot, dùng để xác minh luồng thu tiền và clearing. Phải loại giao dịch thử này khỏi biên bản số dư chốt lúc 20:00 ngày 30/09. Không sửa ảnh nguồn thành AR 110 hoặc tiền gửi 60.

### 10.3. Phân biệt opening balance với post-snapshot transaction

Opening balance phản ánh trạng thái tại mốc chốt. Giao dịch phát sinh sau mốc chốt phải đi theo quy trình vận hành sau reopen hoặc quy trình ngoại tuyến được phê duyệt. Không cộng giao dịch sau snapshot vào file opening balance nếu không có thiết kế delta migration riêng, được phê duyệt và chống trùng.

## 11. Nhập bù giao dịch ngoại tuyến OFF-09

### 11.1. Dữ kiện và nguyên tắc

Trong diễn tập CD-09, đơn ngoại tuyến OFF-09 phát sinh lúc 21:55, tức sau snapshot 20:00. OFF-09 phải được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00.

Dữ kiện diễn tập không nêu loại nghiệp vụ, số lượng hoặc giá trị của OFF-09. Vì vậy, khi thực hành phải lấy các trường này từ chứng từ ngoại tuyến gốc đã được phê duyệt; không tự suy ra hoặc đưa một số tiền giả định vào bảng cân đối thử.

### 11.2. Quy trình nhập bù

1. **Đăng ký:** xác nhận OFF-09 có trong sổ ngoại tuyến, thời điểm 21:55 và người ghi nhận.
2. **Xác minh:** kiểm tra chứng từ gốc, đối tượng, loại giao dịch, số lượng/giá trị và phê duyệt theo quy trình thực tế.
3. **Kiểm tra trùng:** tra cứu cả hệ thống cũ, hệ thống đích, hàng đợi interface và sổ ngoại tuyến để xác nhận giao dịch chưa được ghi nhận.
4. **Chọn hệ thống:** theo quyết định go-live hoặc rollback, xác định một hệ thống chính thức tiếp nhận OFF-09.
5. **Nhập:** tạo giao dịch một lần trên hệ thống được chọn và ghi OFF-09 vào reference/field được quy định.
6. **Đối chiếu:** ghi ID chứng từ đích, số lượng/giá trị và trạng thái sau nhập.
7. **Kiểm tra độc lập:** người khác xác nhận nội dung chứng từ và không có bản ghi trùng.
8. **Đóng:** chuyển OFF-09 sang Reconciled, lưu bằng chứng và cập nhật danh sách giao dịch ngoại tuyến.

### 11.3. Nếu quyết định go-live hoặc rollback

| Quyết định | Hệ thống tiếp nhận OFF-09 | Kiểm soát |
|---|---|---|
| Go-live ERP mới | ERP mới sau khi reopen được công bố. | Nhập một lần, giữ OFF-09 làm external reference và đối chiếu chứng từ đích. |
| Rollback về hệ thống cũ | Hệ thống cũ sau khi restore và mở lại. | Nhập một lần trên hệ thống cũ; giữ nguyên sổ ngoại tuyến và liên kết reference. |

Không nhập OFF-09 vào cả hai hệ thống. Nếu giao dịch đã được ghi nhận thành công trước khi phát hiện trạng thái offline, phải tra cứu và liên kết với chứng từ hiện có, không tạo mới.

### 11.4. Theo dõi sau nhập

- Đếm số giao dịch ngoại tuyến được phê duyệt, nhập, từ chối, hủy và còn chờ.
- Đối chiếu từng Offline ID với Target Document ID.
- Kiểm tra không có Offline ID chưa nhập nhưng đã bị đóng.
- Kiểm tra không có Target Document ID được liên kết với nhiều Offline ID ngoài quy tắc cho phép.
- Đối chiếu tồn kho, công nợ, đơn hàng hoặc sổ kế toán theo loại giao dịch.
- Báo cáo chênh lệch và giao dịch còn tồn cho cutover manager.

## 12. Quyết định go/no-go và quay lui trong CD-09

### 12.1. Đồng hồ diễn tập

| Giờ | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử. |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

### 12.2. Tính mốc quyết định cuối

Thời gian quay lui:

| Thành phần | Thời lượng |
|---|---:|
| Khôi phục | 45 phút |
| Xác minh sau khôi phục | 15 phút |
| Dự phòng | 15 phút |
| **Tổng** | **75 phút** |

Hạn phục vụ là 00:00 ngày 01/10. Vì vậy:

~~~text
00:00 - 45 phút - 15 phút - 15 phút = 22:45
~~~

22:45 là mốc quyết định cuối để bắt đầu quay lui, không phải thời điểm bắt đầu xem xét quay lui. Nếu đợi qua mốc này, dự án không còn đủ 75 phút cho khôi phục, xác minh và dự phòng.

### 12.3. Vì sao R1 không được ký và R2 ban đầu không kịp?

R1 có lỗi hoán đổi BP-A/BP-B. Chủ nghiệp vụ không ký số liệu R1, dù tổng công nợ 130 và trial balance vẫn cân. Ước lượng từ 22:10:

- Sửa và chạy R2: 40 phút, dự kiến xong lúc 22:50.
- Kiểm chứng lại: 20 phút, dự kiến xong lúc 23:10.

23:10 muộn hơn mốc quyết định cuối 22:45. Trưởng vận hành xác nhận không còn đủ cửa sổ dự phòng. Ban chỉ đạo phải quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10 mới quyết định.

### 12.4. Lịch quay lui

Nếu bắt đầu lúc 22:45:

| Mốc | Thời gian | Kết quả |
|---|---:|---|
| Restore | 22:45–23:30 | Khôi phục hệ thống cũ |
| Verification | 23:30–23:45 | Xác minh khả năng hoạt động và dữ liệu |
| Contingency | 23:45–00:00 | Dự phòng và chuẩn bị mở phục vụ |

Đây là lịch theo đúng giả định 45 + 15 + 15 phút của diễn tập. Nếu khôi phục hoặc xác minh chậm hơn, phải kích hoạt phương án truyền thông và ưu tiên giao dịch thiết yếu đã được phê duyệt.

### 12.5. Diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi đồng thời xác nhận:

- Số dư và khoản mở đúng theo đối tác, chứng từ, hạn và tài khoản.
- Phân quyền và segregation of duties đúng.
- Kết nối và interface hoạt động.
- Khả năng phục hồi đã được kiểm chứng.
- Nhân sự trực và tuyến hỗ trợ sẵn sàng.
- Không còn lỗi nghiêm trọng chưa có quyết định.
- Giao dịch ngoại tuyến có sổ và kế hoạch nhập bù.

Không lấy kết quả R2 thành công của một lần diễn tập độc lập để hợp thức hóa R1 hoặc bỏ qua các bước kiểm tra của lượt hiện tại.

## 13. Quy trình mở lại và nhập bù sau cutover

### 13.1. Trước khi mở

- Ban chỉ đạo ký quyết định go/no-go.
- Công bố hệ thống chính thức và thời điểm reopen.
- Xác nhận user/role, interface, job và monitoring.
- Khóa quyền ghi nhận trên hệ thống không được chọn.
- Chốt sổ ngoại tuyến và danh sách giao dịch đang chờ.
- Phân công người nhập, người kiểm tra và người xử lý ngoại lệ.

### 13.2. Thứ tự nhập bù

Thứ tự phụ thuộc loại giao dịch và quy trình. Ví dụ:

1. Xác minh master data và mã đối tượng.
2. Nhập các chứng từ nền hoặc tham chiếu bắt buộc nếu chưa tồn tại.
3. Nhập giao dịch ngoại tuyến theo thứ tự thời gian và dependency.
4. Kiểm tra trạng thái phê duyệt và posting.
5. Đối chiếu tồn, công nợ, đơn hàng, sản lượng hoặc tài khoản.
6. Chuyển trạng thái sổ ngoại tuyến sang Reconciled.

Không nhập theo thứ tự tiện lợi nếu chứng từ sau phụ thuộc vào chứng từ trước. Không dùng Migration Cockpit để nạp lại dữ liệu migration vào hệ thống vừa chuyển đổi khi phương án diễn tập quy định công cụ và nhật ký riêng.

### 13.3. Quy tắc nhập một lần

Trước mỗi lần nhập:

- Tìm Offline ID trong sổ và hệ thống đích.
- Tìm source/reference ID trong hệ thống nguồn nếu có.
- Kiểm tra interface queue và trạng thái xử lý.
- Xác nhận chưa có Target Document ID.
- Ghi người nhập và thời điểm.

Sau khi nhập:

- Lưu Target Document ID vào sổ.
- Gắn Offline ID vào chứng từ đích nếu hệ thống hỗ trợ.
- Đánh dấu Entered, chờ đối chiếu.
- Người kiểm tra xác minh số liệu và trạng thái.
- Chỉ chuyển Reconciled khi khớp và không trùng.

Nếu timeout hoặc không rõ kết quả, không nhập lại ngay. Tra cứu trạng thái trước để tránh giao dịch kép.

## 14. Đối soát và bàn giao

### 14.1. Các lớp đối soát

**Đối soát dữ liệu chuyển đổi**

- Số lượng bản ghi theo object và batch.
- Giá trị tổng theo tài khoản.
- Giá trị chi tiết theo đối tác, chứng từ và hạn thanh toán.
- Số lượng/giá trị tồn theo plant, storage location, batch và UOM.
- Nguyên giá, hao mòn và giá trị còn lại tài sản.
- Số dư tiền theo sao kê.

**Đối soát giao dịch ngoại tuyến**

- Tổng số Offline ID theo trạng thái.
- Số giao dịch đã nhập và số giao dịch còn chờ.
- Mỗi Offline ID liên kết một Target Document ID phù hợp.
- Không có giao dịch trùng hoặc bị bỏ sót.
- Chênh lệch có owner, nguyên nhân và quyết định.

**Đối soát vận hành**

- Tác vụ nền và interface chạy đúng.
- Người dùng có quyền đúng phạm vi.
- Giao dịch đầu tiên sau reopen được kiểm tra.
- Hỗ trợ và monitoring đã nhận bàn giao.

### 14.2. Bằng chứng bàn giao

| Nhóm bằng chứng | Nội dung |
|---|---|
| Cutover log | Run ID, mốc thời gian, người thực hiện, hệ thống và quyết định. |
| Snapshot | Thời điểm chốt, control totals, nơi lưu và restore point. |
| Migration | Batch ID, object, mapping version, log và reject. |
| Reconciliation | Báo cáo trước/sau, chi tiết chênh lệch và chữ ký. |
| Offline register | Danh sách giao dịch, trạng thái và target document reference. |
| Rollback | Quyết định, restore log, verification và thời điểm mở lại. |
| Operational handover | Job/interface status, access, monitoring, support roster. |
| Decision record | Quyết định go/no-go, người ký, lý do và rủi ro còn lại. |

### 14.3. Trách nhiệm ký xác nhận

| Vai trò | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ, số dư và sổ cái. |
| Trưởng kho | Số lượng, đơn vị, vị trí và giá trị tồn. |
| Trưởng vận hành | Thời gian, khả năng phục hồi và mức sẵn sàng hoạt động. |
| IT/cutover lead | Log kỹ thuật, kết nối, tác vụ nền, quyền và backup/restore. |
| Chủ nghiệp vụ | Định nghĩa dữ liệu, khoản mở và khả năng vận hành quy trình. |
| Ban chỉ đạo | Quyết định cuối cùng và chấp nhận rủi ro theo thẩm quyền. |

Không dùng biên bản quyết định dự án thay cho nhật ký kỹ thuật hoặc xác nhận nghiệp vụ. Mỗi loại bằng chứng phải được lưu và liên kết riêng.

## 15. Kiểm thử phương án duy trì và nhập bù

### 15.1. Ma trận test

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CUT-01 | Freeze lúc 20:00 và chụp snapshot. | Ghi đúng timestamp, timezone và control totals. |
| CUT-02 | Người dùng thử ghi giao dịch bị cấm trong downtime. | Hệ thống/chính sách chặn; có log. |
| CUT-03 | Tạo giao dịch được phép bằng sổ ngoại tuyến. | Có Offline ID, timestamp, operator và approver. |
| CUT-04 | Ghi một Offline ID hai lần. | Phát hiện trùng, không tạo hai giao dịch. |
| CUT-05 | Chạy R1 với mapping sai. | Phát hiện sai BP-A/BP-B dù tổng AR và TB cân. |
| CUT-06 | Giữ log, reset/đảo R1 hợp lệ rồi chạy R2. | Một dòng đúng cho mỗi source key, không nạp chồng. |
| CUT-07 | Bỏ trường bắt buộc của BP-B trên nhánh riêng. | Record bị reject, không có bản ghi mồ côi; sửa và tải lại một lần. |
| CUT-08 | Chạy lại cùng input R2. | Không tạo dòng trùng. |
| CUT-09 | Thử thu 20 triệu cho AR-01 trên bản sao sau R2. | BP-A còn 60, BP-B 50, bank 60; loại khỏi snapshot 20:00. |
| CUT-10 | Quyết định go/no-go tại mốc 22:45. | Nếu chưa đủ điều kiện, bắt đầu rollback trong cửa sổ. |
| CUT-11 | Nhập OFF-09 sau reopen. | Nhập một lần trên hệ thống được chọn, liên kết target ID, không vào snapshot. |
| CUT-12 | Timeout sau khi nhập bù. | Tra cứu trạng thái trước retry; không tạo giao dịch kép. |

### 15.2. Tiêu chí nghiệm thu

- Snapshot được xác định và bảo toàn.
- R1 sai được giữ log và không được ký.
- R2 đúng khóa, đúng số dư chi tiết và không trùng.
- Nhánh reject có bằng chứng từ chối và tải lại thành công.
- Go/no-go được quyết định trước mốc cuối.
- Khả năng rollback và thời gian phục hồi được kiểm chứng.
- OFF-09 được nhập đúng một lần trên hệ thống được chọn.
- Giao dịch sau snapshot không bị cộng vào số dư chốt.
- Các owner ký đúng phạm vi và bàn giao đầy đủ.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Không phân loại giao dịch được phép trong downtime | Người dùng tự tạo giao dịch ngoài kiểm soát. | Phê duyệt danh mục giao dịch và vai trò trước cutover. |
| Ghi giao dịch ngoại tuyến nhưng không có ID | Không thể phát hiện bỏ sót hoặc nhập trùng. | Cấp Offline ID duy nhất và giữ xuyên suốt. |
| Dùng snapshot sau cutover để thay snapshot nguồn | Mất khả năng giải thích chênh lệch theo thời điểm. | Giữ timestamp và nguồn chốt bất biến. |
| Chỉ đối chiếu tổng sổ cái | Bỏ sót hoán đổi đối tác nhưng tổng vẫn cân. | Đối chiếu theo khóa, đối tác, chứng từ và hạn. |
| Xóa R1 trước khi chạy R2 | Mất audit trail và không giải thích được thay đổi. | Giữ log và reset/đảo hợp lệ. |
| Nạp R2 chồng lên R1 | Tạo khoản mở trùng. | Reset/đảo đúng trước khi nạp lại. |
| Gộp A-09 và B-09 theo hậu tố | Sai đối tác và tuổi nợ. | Giữ khóa nguồn đầy đủ và cross-reference rõ. |
| Đợi hết thời gian chạy R2 mới quyết định rollback | Không còn cửa sổ phục hồi. | Tính ngược mốc quyết định và escalate trước hạn. |
| Nhập OFF-09 vào cả hai hệ thống | Ghi nhận giao dịch hai lần. | Chỉ một system of record sau quyết định. |
| Cộng giao dịch sau snapshot vào opening balance | Số dư đầu kỳ sai hoặc trùng giao dịch. | Tách opening balance và post-snapshot transaction. |
| Retry khi timeout chưa rõ trạng thái | Tạo chứng từ trùng. | Tra cứu reference và trạng thái trước retry. |
| Thiếu sign-off theo chức năng | Không ai chịu trách nhiệm về số liệu hoặc vận hành. | Tài chính, kho, vận hành và ban chỉ đạo ký riêng. |

## 17. Bài tập thực hành CD-09

Doanh nghiệp CT09 dùng VND và giờ Việt Nam. Snapshot nguồn được chốt lúc 20:00 ngày 30/09/2026. Giá trị trong bảng tính bằng triệu đồng:

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Gross 120, accumulated depreciation 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Trial balance: Nợ gồm AR 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40; Có gồm hao mòn lũy kế 30, AP 70 và vốn 250. Tổng mỗi bên 350. Giá trị còn lại tài sản là 90; không ghi thêm 90 vào sổ cái.

Trong R1, A-09 và B-09 bị rút thành cùng khóa 09 rồi ánh xạ hoán đổi. R1 vẫn có tổng AR 130 và cân sổ cái, nhưng BP-A lệch âm 30 và BP-B lệch dương 30 theo quy ước đích trừ nguồn. Giữ log R1, sửa mapping và reset/đảo hợp lệ trước R2. Chạy R2 cùng input phải có đúng một dòng theo từng source key. Nhánh thử riêng bỏ trường bắt buộc của BP-B để kiểm tra reject và tải lại.

Trong bản sao sau R2, thử thu 20 triệu cho AR-01: BP-A còn 60, BP-B còn 50 và tiền gửi tăng từ 40 lên 60. Loại giao dịch thử khỏi ảnh chốt 20:00.

Đồng hồ: 20:00–20:30 freeze/snapshot/restore check; 20:30–21:40 chuẩn hóa và nạp; 21:40–22:10 đối chiếu R1; từ 22:10, sửa/chạy R2 40 phút và kiểm chứng 20 phút, dự kiến 23:10. Hạn mở hệ thống đã xác minh là 00:00. Quay lui cần 45 phút restore, 15 phút verify và 15 phút dự phòng; mốc quyết định cuối là 22:45. Ban chỉ đạo hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ 23:10. Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35; chỉ phê duyệt khi số dư, quyền, kết nối, phục hồi và nhân sự trực được xác nhận.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải nhập đúng một lần trên hệ thống được chọn sau reopen. Dữ kiện không cung cấp loại giao dịch hoặc giá trị; dùng chứng từ gốc để xác minh, không tự đặt số liệu. Không cộng OFF-09 vào snapshot 20:00.

**Yêu cầu:**

1. Xác định hoạt động được phép và phải dừng trong cửa sổ cutover.
2. Lập sổ ngoại tuyến cho OFF-09 và các trường bắt buộc.
3. Tính lại chênh lệch BP-A/BP-B ở R1 và giải thích vì sao tổng vẫn cân.
4. Nêu cách giữ log, reset/đảo R1 và chạy R2 không trùng.
5. Xác định kết quả nhánh reject BP-B và cách tải lại.
6. Tính mốc quyết định cuối và lịch quay lui.
7. Nêu cách nhập OFF-09 theo cả hai khả năng go-live và rollback.
8. Xác định các báo cáo, chữ ký và bằng chứng bàn giao.

### 17.1. Hướng tự đối chiếu

| Nội dung | Kết quả |
|---|---|
| AR nguồn | BP-A 80; BP-B 50; tổng 130 |
| R1 sai | BP-A 50, chênh -30; BP-B 80, chênh +30; tổng vẫn 130 |
| R2 đúng | AR-01 -> BP-A 80; AR-02 -> BP-B 50; một dòng mỗi source key |
| AP | BP-C 70 chưa thanh toán |
| Inventory | 100 chiếc, 60 triệu tại PL1/K01/M01/L01 |
| Fixed asset | Gross 120, accumulated depreciation 30, net 90 |
| Bank | NH-01 40 |
| Trial balance | Nợ 350 = Có 350 |
| Sau thu thử 20 | BP-A 60; BP-B 50; bank 60; loại khỏi snapshot |
| Rollback window | 45 + 15 + 15 = 75 phút |
| Latest decision | 00:00 - 75 phút = 22:45 |
| R2 ban đầu | 22:10 + 40 + 20 = 23:10, muộn hơn mốc 22:45 |
| OFF-09 | Phát sinh 21:55, nhập một lần sau reopen vào hệ thống được chọn; không vào snapshot 20:00 |

## 18. Checklist duy trì nghiệp vụ và nhập bù

### Trước cutover

- [ ] Có danh mục giao dịch được phép, bị cấm và chỉ được tra cứu.
- [ ] Process owner và control owner phê duyệt phương án ngoại tuyến.
- [ ] Có Offline ID, biểu mẫu, người ghi, người duyệt và người nhập bù.
- [ ] Có giới hạn số lượng/giá trị và điều kiện dừng.
- [ ] Có danh sách hệ thống chính thức cho từng kịch bản go-live/rollback.
- [ ] Có snapshot, backup/restore point và control totals.
- [ ] Có mốc quyết định cuối tính từ cửa sổ quay lui.

### Trong cửa sổ dừng

- [ ] Freeze và stop job/interface đúng kế hoạch.
- [ ] Ghi mọi giao dịch được phép ngay khi phát sinh.
- [ ] Không thực hiện giao dịch bị cấm hoặc vượt quyền.
- [ ] Giữ chứng từ gốc, timestamp và approval.
- [ ] Theo dõi số lượng giao dịch offline và các giao dịch chờ.
- [ ] Báo cáo sự cố và sai lệch ngay cho cutover lead.

### Go/no-go và quay lui

- [ ] Đối chiếu theo khóa, đối tác, chứng từ, hạn, tài khoản và giá trị.
- [ ] R1 lỗi được giữ log và không được ký.
- [ ] R2 không nạp chồng và có một dòng cho mỗi khóa nguồn.
- [ ] Reject được xử lý trên nhánh riêng, có log và tải lại đúng một lần.
- [ ] Quyền, kết nối, tác vụ nền, phục hồi và nhân sự trực được xác nhận.
- [ ] Ban chỉ đạo quyết định trước latest rollback decision.
- [ ] Nếu no-go, bắt đầu restore và verify trong cửa sổ còn đủ.

### Sau reopen

- [ ] Công bố system of record và thời điểm hiệu lực.
- [ ] Tra cứu trước khi nhập bù để tránh trùng.
- [ ] Nhập mỗi Offline ID đúng một lần.
- [ ] Ghi Target Document ID, người nhập và người kiểm tra.
- [ ] Đối chiếu giao dịch offline với tồn, công nợ, tài chính và đơn hàng.
- [ ] Loại giao dịch sau snapshot khỏi biên bản số dư chốt.
- [ ] Bàn giao log, quyết định, chênh lệch và vấn đề còn mở.

**Đầu ra cần đạt:** kế hoạch duy trì nghiệp vụ theo loại giao dịch, sổ ngoại tuyến có mã duy nhất và phân quyền, runbook freeze/snapshot/migration/validation/reopen/rollback, báo cáo đối chiếu R1/R2, danh sách giao dịch nhập bù và bằng chứng sign-off. Mỗi giao dịch phát sinh trong downtime phải được truy vết từ chứng từ ngoại tuyến tới đúng một chứng từ trên hệ thống được chọn, trong khi ảnh chốt nguồn vẫn được bảo toàn để đối chiếu.
