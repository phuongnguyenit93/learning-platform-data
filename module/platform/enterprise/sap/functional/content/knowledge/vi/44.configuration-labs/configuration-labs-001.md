# Cấu hình và kiểm chứng chu trình mua hàng từ yêu cầu đến thanh toán

## 1. Mục tiêu và giới hạn của bài thực hành

Một chu trình mua hàng chỉ được coi là khép kín khi nhu cầu đã được phê duyệt, hàng thực nhận khớp đơn mua, hóa đơn được kiểm tra, công nợ đúng đối tác và khoản chi được đối chiếu đến ngân hàng. Tạo được đơn mua hoặc thấy thông báo tạo tệp thanh toán thành công chưa đủ để kết luận.

Bài này thuộc phạm vi SAP Functional: thiết kế các điểm cấu hình và kiểm chứng sự liên kết giữa mua hàng, kho và kế toán. Người học cần chứng minh được **cả luồng đúng lẫn luồng bị chặn**, thay vì chỉ chụp màn hình của một giao dịch thành công.

Sau bài học, người học cần có khả năng:

- Lập một bảng cấu hình tối thiểu cho chu trình mua hàng tồn kho.
- Phân biệt dữ liệu chung, dữ liệu mua hàng và dữ liệu kế toán của nhà cung cấp.
- Giải thích tác động riêng của yêu cầu mua, đơn mua, nhận hàng, hóa đơn và thanh toán.
- Thiết kế kiểm tra nhận từng phần và xác minh hóa đơn theo hàng đã nhận.
- Tách khóa mua mới, khóa thanh toán cấp đối tác và khóa riêng hóa đơn.
- Đối chiếu số lượng, GR/IR, công nợ và hai khoản ghi nợ ngân hàng khi một lệnh phải gửi bù.

Đây là thiết kế và bài tập trên dữ liệu giả lập **TM-08**, không phải biên bản đã chạy SAP. Chỉ thực hiện trên hệ thống thử được phép sử dụng; không gửi tệp tới ngân hàng thật và không nhập tài khoản thật. Các kỳ vọng dưới đây phải được người học kiểm chứng trong đúng phiên bản triển khai.

SAP mô tả procure-to-pay là một chuỗi liên kết mua hàng với kế toán phải trả, từ nhu cầu đến trả tiền; PO, nhận hàng và hóa đơn cung cấp những điểm kiểm tra khác nhau. [SAP Learning: Exploring the Procure-to-Pay Process](https://learning.sap.com/courses/explaining-payables-invoice-processing/exploring-the-procure-to-pay-process_d7a4061e-3d6a-44ff-bab5-e548bc258dfc)

## 2. Bộ dữ liệu phải giữ nguyên

### 2.1. Phạm vi tổ chức và quy ước

- Công ty mẫu: **TM01**; kho nghiệp vụ: **K01**; tổ chức mua mẫu: **M01**.
- Hàng **HH-08**, đơn vị chiếc, giá mua ban đầu **100.000 đồng/chiếc**.
- Ca chính dùng VND, tiền thuế, chiết khấu và chênh lệch tỷ giá bằng 0.
- Tồn đầu, phải thu và phải trả của ca chính đều bằng 0.
- Kỳ tháng 06/2026, giờ Việt Nam; chốt sổ 23:59 ngày 30/06/2026.

Các mã trên là định danh nghiệp vụ của đề. Không mặc định K01 chính là một plant, storage location hay EWM warehouse number. Trước khi thực hành, lập bảng ánh xạ K01 tới các đối tượng tổ chức thật trong sandbox. Tương tự, nếu mã company code kỹ thuật khác TM01, phải lưu cả hai mã và dùng nhất quán.

### 2.2. Hồ sơ nhà cung cấp và nhu cầu

**NCC-08** có mã đăng ký mẫu **DK08**, tài khoản thử **TK08**, quyền bán HH-08 cho M01 đến 30/06. Hồ sơ đề nghị tạo mới **NCC-88** cũng có DK08 nhưng khai tài khoản khác. Trường hợp này phải chuyển xác minh, không cấp mã mới chỉ để vượt kiểm soát nhà cung cấp hiện có.

Tách ba trách nhiệm: người yêu cầu, người xác minh và trưởng mua phê duyệt.

**PR-08** được duyệt ngày 01/06 cho 100 chiếc. **PO-08** ngày 02/06 đặt 100 chiếc của NCC-08, tổng 10.000.000 đồng. Lịch giao gồm 60 chiếc ngày 04/06 và 40 chiếc ngày 06/06.

### 2.3. Nhật ký dùng trong bài

| Mốc | Sự kiện chuẩn |
|---|---|
| 04/06 | GR-81 nhận 60 chiếc lô L8, HU-81, vị trí A01; IV-81 đúng 6.000.000, chưa chi |
| 05/06 | HOLD-08 đình chỉ mua mới khi có đề nghị đổi tài khoản; PO-08 còn mở 40 chiếc |
| 07/06 | Sau duyệt tiếp tục đơn cũ, GR-82 nhận 40 chiếc lô L8, HU-82, A02; IV-82 đúng 4.000.000 |
| 15/06 | IN-08: cước mua 1.000.000 của VC-01, phân bổ cho cả 100 chiếc |
| 16/06 | Kiểm soát viên xác minh qua đầu mối đã đăng ký; bác đổi ngân hàng, giữ tài khoản cũ |
| 18/06 | PAY-08 gồm P1 trả NCC-08 10.000.000 và P2 trả VC-01 1.000.000; phải có người duyệt |
| 18/06, 09:03 | P1 mất phản hồi; P2 bị trả vì sai mã thụ hưởng |
| 18/06, 09:10 | BK-81 ghi nợ P1 đúng 10.000.000 |
| 18/06, 10:00 | Duyệt PAY-08R chỉ có P2R, tham chiếu P2 đã bị trả |
| 18/06, 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; thông báo BK-82 được gửi lại |

Giữ nguyên ngày kế hoạch 06/06 và ngày nhận thực tế 07/06 của đợt hai. Sửa lịch kế hoạch thành ngày thực nhận chỉ để báo cáo không còn trễ sẽ làm mất bằng chứng. Tỷ lệ giao đúng hạn theo số chiếc của ca là 60%.

Các mã PR-08, PO-08, GR-81, IV-81... là mã tham chiếu bài tập, không bắt buộc là số chứng từ SAP được cấp. Với mỗi mã, ghi số chứng từ thật, năm tài chính, dòng liên quan và mã tham chiếu ngoài.

## 3. Chốt thiết kế cấu hình trước khi ghi chứng từ

### 3.1. Chọn một tuyến triển khai, không trộn các màn hình

Ghi rõ:

1. SAP S/4HANA Public Edition hay Private Edition/on-premise.
2. Release và phạm vi chức năng của tenant thử.
3. Các ứng dụng được cấp quyền cho từng vai trò.
4. Kho quản lý bằng Inventory Management hay có EWM tích hợp.
5. Đường đi thanh toán: mô phỏng tệp độc lập hay có môi trường thử cho BCM/kết nối ngân hàng.
6. Ngày chứng từ, ngày ghi sổ và kỳ mở dùng để dựng lại tháng 06/2026.

Không mở kỳ sản xuất để phục vụ bài tập. Nếu sandbox không cho ghi lùi kỳ, cần một phương án dữ liệu thử được duyệt và ghi rõ sự khác biệt; không tuyên bố đã tái hiện đúng các mốc tháng 6 khi thực tế dùng kỳ khác.

Ví dụ tên ứng dụng cần tìm theo chức năng:

| Chức năng | Điểm làm việc dự kiến |
|---|---|
| Yêu cầu mua | Ứng dụng tạo/quản lý purchase requisition và hộp thư duyệt |
| Đơn mua | Manage Purchase Orders hoặc ứng dụng PO tương ứng |
| Nhận hàng | Post Goods Receipt for Purchasing Document hoặc điểm nhận hàng được triển khai |
| Hóa đơn | Create/Manage Supplier Invoices và chức năng hiển thị chứng từ kế toán |
| Công nợ | Manage Supplier Line Items hoặc báo cáo sổ chi tiết tương đương |
| Trả tiền | Manage Automatic Payments; công cụ đề xuất, duyệt và theo dõi thanh toán được kích hoạt |
| Truy vết | PO history, document flow, chứng từ vật tư, bút toán và clearing document |

Tên ứng dụng là hướng dẫn tìm chức năng, không phải cam kết mọi tenant đều có cùng nút hoặc cùng business catalog. Phải ghi tên và phiên bản ứng dụng thật trong hồ sơ nghiệm thu.

### 3.2. Bảng cấu hình tối thiểu

Mỗi dòng phải có giá trị trước/sau, người phê duyệt thay đổi và phép thử chứng minh tác dụng. Không chỉ ghi “đã cấu hình”.

| Nhóm | Điều phải quyết định | Kiểm chứng tương ứng |
|---|---|---|
| Tổ chức | Company code, plant, storage location, purchasing organization và quan hệ gán | Tạo PO đúng M01 và nhận đúng kho ánh xạ K01 |
| Hàng hóa | Đơn vị cơ sở/đặt hàng, hệ số đổi, quản lý lô nếu dùng, dữ liệu mua và định giá | 60 + 40 vẫn là 100 chiếc HH-08; truy được lô L8 |
| Nhà cung cấp | Dữ liệu chung, phạm vi company code và purchasing organization | NCC-08 có thể mua và nhận công nợ ở đúng phạm vi |
| Định khoản | Valuation class, cách xác định tài khoản hàng tồn, GR/IR và tài khoản đối ứng | Chứng từ nhận/hóa đơn đi đúng tài khoản đã duyệt |
| Giá | Điều kiện giá 100.000/chiếc; giá kiểm soát của vật tư phải được ghi lại | PO 100 chiếc = 10.000.000, không tự phát sinh chênh lệch |
| Nhận hàng | Nhận từng phần; dung sai giao thừa; trạng thái hoàn tất giao | Đợt 60 không đóng phần 40 còn lại |
| Kiểm tra hóa đơn | Cờ GR-based invoice verification của dòng PO; dung sai áp dụng | Bản 61 chiếc bị phát hiện khi mới nhận 60 |
| Duyệt | PR/PO cần duyệt, người nhận, điều kiện kích hoạt và sửa đổi cần duyệt lại | Người lập không tự duyệt; đơn chưa duyệt chưa được xử lý trái quy tắc |
| Chống trùng | Dữ liệu đối tác và cấu hình kiểm tra trùng cho kênh nhập hóa đơn được chọn | Gửi lại cùng hóa đơn không tạo khoản phải trả thứ hai |
| Khóa | Phân biệt khóa mua, khóa chi cấp đối tác và khóa riêng dòng công nợ | Từng khóa tạo ra kết quả đúng phạm vi |
| Trả tiền | Payment method, dữ liệu ngân hàng thử, hạn thanh toán, ngày chạy và ngân hàng của công ty | Đề xuất chọn đúng hóa đơn, đúng người hưởng và số tiền |
| Ghi nhận phản hồi | Tham chiếu gốc, lịch sử trạng thái, nhận diện thông báo lặp | P1 không bị gửi lại; BK-82 lặp không chi thêm |

SAP xác định tài khoản ở các bước nghiệp vụ thông qua thiết lập định khoản tự động; vì vậy phải kiểm tra bút toán sinh ra, không chỉ xem cấu hình tồn tại. Không sao chép số tài khoản mẫu của một công ty khác vào TM01. [SAP Learning: Describing Automatic Account Determination](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/describing-automatic-account-determination)

### 3.3. Chốt thiết kế nhận hóa đơn

Ca này nhận hai hóa đơn từ NCC-08. Không đồng thời bật một luồng tự lập hóa đơn khác cho cùng hàng nhận nếu chưa thiết kế loại trừ; nếu không, IV-81 có thể bị ghi lần nữa dưới một nguồn tự động.

Chọn GR-based invoice verification trên **dòng PO liên quan**, rồi kiểm tra giá trị thực tế sau khi PO được tạo. Không kết luận rằng đã bật đúng chỉ vì giá trị mặc định ở hồ sơ nhà cung cấp có cờ này.

Khi cơ chế này được áp dụng, dữ liệu hóa đơn được so với hàng nhận liên quan. Dung sai và luồng xử lý sai lệch vẫn phải được kiểm tra riêng; cờ đó không tự thay thế toàn bộ kiểm soát giá, số lượng và chống trùng. [SAP Learning: Working with Invoice Management](https://learning.sap.com/courses/sap-s-4hana-sourcing-procurement-innovations/working-with-invoice-management_b94460d9-dd35-48cc-9c58-8a13ca751cd4)

## 4. Dữ liệu chủ và phân tách trách nhiệm

### 4.1. Kiểm tra NCC-08 trước PR/PO

Lập phiếu kiểm chứng tối thiểu:

- DK08 thuộc NCC-08; hồ sơ NCC-88 trùng định danh được chuyển xác minh.
- TK08 là dữ liệu thử, không chứa thông tin tài khoản thực.
- Phạm vi mua M01 còn hiệu lực theo quy tắc bài tập.
- Dữ liệu company code có tài khoản đối chiếu và điều khoản thanh toán phù hợp.
- Phạm vi purchasing organization có tiền tệ và điều kiện mua cần thiết.
- Việc đổi thông tin nhạy cảm có dấu vết người đề nghị, người xác minh và quyết định độc lập.

S/4HANA quản lý nhà cung cấp qua mô hình business partner; dữ liệu phục vụ kế toán theo company code và dữ liệu mua theo purchasing organization có phạm vi riêng. Có một BP không có nghĩa đã đủ dữ liệu cho cả MM và FI. [SAP Learning: Maintaining Business Partner Master Data](https://learning.sap.com/courses/establishing-core-supply-chain-processes-in-sap-s-4hana-cloud-public-edition/maintaining-business-partner-master-data_c2bba12f-25e4-4ebb-8fc7-590eab92c621)

Quyền bán HH-08 đến 30/06 và kiểm tra trùng DK08 là yêu cầu kiểm soát của tình huống. Phải ghi cơ chế thực hiện trong sandbox: dữ liệu nguồn cung, quy trình phê duyệt, kiểm tra bổ sung hay kiểm soát ngoài hệ thống. Không tự bịa một trường chuẩn duy nhất vừa kiểm soát hạn quyền bán, vừa kiểm soát đổi ngân hàng.

### 4.2. Ma trận vai trò

| Vai trò bài tập | Có thể làm | Không được tự thực hiện |
|---|---|---|
| Người yêu cầu | Lập PR-08, giải trình nhu cầu | Tự duyệt chính PR đó |
| Người mua | Lập PO-08 từ nhu cầu đã duyệt | Tự bỏ HOLD-08 để đặt mới |
| Nhân viên kho | Xác nhận nhận thực tế và chứng từ | Sửa giá PO hoặc dữ liệu ngân hàng |
| Kế toán phải trả | Kiểm tra hóa đơn, đối chiếu công nợ | Tự bác bỏ kiểm soát đổi tài khoản |
| Kiểm soát viên | Xác minh qua đầu mối đã đăng ký | Chỉ dựa vào thông tin mới trong đề nghị thay đổi |
| Trưởng mua | Duyệt nhận nốt đơn cũ theo ngoại lệ | Coi ngoại lệ đó là quyền đặt mới |
| NV-LAP | Lập PAY-08 theo khoản đủ điều kiện | Duyệt lô mình lập |
| NV-DUYET | Kiểm tra và duyệt tổng lô | Bỏ qua lịch sử P1 khi duyệt gửi bù |

Đây là trách nhiệm nghiệp vụ, không phải tên role template SAP bắt buộc. Cần thử bằng tài khoản riêng, có cả phép thử thiếu quyền. Chỉ chụp một màn hình bằng tài khoản quản trị không chứng minh đã phân tách trách nhiệm.

## 5. Cấu hình duyệt và chạy PR-08 → PO-08

### 5.1. Thiết kế điều kiện duyệt

Thiết kế một quy tắc thử bao phủ PR-08 và PO-08, với người duyệt phù hợp. Lưu điều kiện kích hoạt, thứ tự xét quy tắc và hành vi khi không có quy tắc khớp. Ngưỡng tiền nếu tự chọn để chạy thử phải được ghi là cấu hình sandbox, không phải dữ kiện gốc.

Nếu dùng flexible workflow cho PO, SAP cho phép định nghĩa điều kiện bắt đầu, các bước duyệt, người nhận và thứ tự các workflow. Phải kiểm tra cả tuyến mặc định, vì một workflow đúng nội dung nhưng không được chọn vẫn không bảo vệ PO. [SAP Help: How to Configure the Flexible Workflow for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/c1acc9fa4c2041be952bb7c1c8f902ae.html?locale=en-us)

Không áp dụng một thiết lập cho PO rồi mặc định PR cũng được bảo vệ. Hai đối tượng cần được xác định và thử riêng theo giải pháp đang triển khai.

### 5.2. Trình tự thực hành

1. Lập PR-08 cho 100 chiếc HH-08, nêu nhu cầu và kho nhận.
2. Dùng tài khoản người yêu cầu thử tự duyệt; lưu kết quả bị từ chối hoặc không được cấp chức năng.
3. Người có thẩm quyền duyệt PR-08 ngày 01/06 theo dữ liệu bài tập.
4. Tạo PO-08 tham chiếu PR-08, NCC-08, M01, giá 100.000 đồng/chiếc.
5. Duy trì hai mốc lịch: 60 ngày 04/06 và 40 ngày 06/06.
6. Kiểm tra cờ nhận hàng, hóa đơn và GR-based IV ở dòng PO.
7. Hoàn tất phê duyệt, ghi trạng thái và lịch sử.
8. Đọc lại PO: tổng 100 chiếc, 10.000.000, đúng hàng, đơn vị và nguồn nhu cầu.

Sau bước này chưa có hàng thực nhận và chưa có hóa đơn được ghi sổ. Không dùng tổng PO làm số công nợ. Các cập nhật cam kết hoặc quản trị khác nếu hệ thống có phải được trình bày riêng, không gọi nhầm là khoản phải trả NCC-08.

Thử thay đổi một giá trị cần phê duyệt lại trên **bản sao thử độc lập**. Ghi đúng hành vi hệ thống, người duyệt và quyền tiếp tục xử lý; không thay giá ca chính rồi quên khôi phục.

## 6. Nhận hàng từng phần và giữ đúng phần còn mở

### 6.1. Đợt một: GR-81

Trên tuyến kho đã chọn, nhận 60 chiếc ngày 04/06, tham chiếu PO-08. Ghi lô L8, HU-81, A01 ở các đối tượng thực tế mà triển khai hỗ trợ.

Sau xác nhận:

- Lũy kế nhận: 60 chiếc.
- Còn phải nhận: 40 chiếc.
- Giá trị hàng nhận cơ sở theo đề: 6.000.000 đồng.
- Chưa đánh dấu hoàn tất giao chỉ vì đã nhận được một phần.
- Truy được GR-81 sang chứng từ vật tư và bút toán liên quan.

Nếu có EWM, phân biệt xác nhận tác vụ kho với việc chứng từ nhận hàng tương ứng đã được ghi ở ERP. Không ghi một lần ở EWM rồi tạo thêm một nhận hàng trực tiếp chỉ để thấy ERP có số, trừ khi đó chính là quy trình tích hợp được thiết kế và có chống trùng.

### 6.2. HOLD-08 ngày 05/06: tách ngoại lệ đơn cũ khỏi mua mới

Tại thời điểm này, sau khi IV-81 đúng đã ghi sổ, công nợ NCC-08 là 6.000.000 và PO-08 còn mở 40 chiếc. Hãy kiểm tra theo hai hành động khác nhau:

| Hành động | Kỳ vọng nghiệp vụ |
|---|---|
| Đặt mới 10 chiếc NCC-08 tại M01 | Bị chặn |
| Nhận nốt 40 chiếc của PO-08 sau duyệt ngoại lệ | Được tiếp tục đúng đơn cũ |
| Thanh toán IV-81 khi chưa xác minh ngân hàng | Vẫn bị khóa |
| Người đề nghị đổi tài khoản tự bỏ khóa | Bị từ chối |

Purchasing block trong SAP có thể chặn tạo PO cho nhà cung cấp. Tuy nhiên, điều đó không chứng minh sẵn rằng mọi kiểu khóa đều cho phép nhận nốt đơn cũ theo đúng đề. [SAP Support: Supplier blocked in the Manage Purchase Order app](https://userapps.support.sap.com/sap/support/knowledge/en/3621476)

Vì vậy, trước khi chọn khóa, thử tác động của nó lên PO mới, PO cũ, nhận hàng và hóa đơn trong sandbox. Nếu khóa quá rộng chặn cả nhận hàng cũ, thiết kế ngoại lệ có kiểm soát hoặc dùng cơ chế phù hợp hơn. Không tạm mở toàn bộ quyền đặt mới chỉ để nhận 40 chiếc rồi hy vọng không ai đặt thêm trong khoảng đó.

Bằng chứng duyệt cần gắn với **PO-08 và lượng còn lại**, không chỉ một ghi chú “đã mở khóa”.

### 6.3. Đợt hai: GR-82

Ngày 07/06, nhận 40 chiếc theo phê duyệt tiếp tục PO-08. Giữ mốc giao kế hoạch 06/06 để đo trễ.

Đọc lại PO history và chứng từ kho:

- Tổng nhận 60 + 40 = 100 chiếc.
- Phần còn phải nhận bằng 0.
- Có hai tham chiếu nhận khác nhau, không phải hai số chứng từ cho cùng một lần nhận.
- Đợt hai gắn lô L8, HU-82, A02.
- Giá trị nhận cơ sở đợt hai 4.000.000.
- Không sửa GR-81 từ 60 thành 100 để “gộp cho gọn”.

Việc hoàn tất giao và việc hoàn tất hóa đơn là hai điều khác nhau. Đánh dấu kết thúc luồng nhận không được dùng làm bằng chứng rằng đã thanh toán.

## 7. Kiểm chứng hóa đơn đúng, sai lệch và trùng

### 7.1. Giữ bản nháp 61 chiếc

Tại nhánh IV-81, mới nhận 60 chiếc, giá đúng 100.000. Dung sai số lượng theo đề bằng 0.

Chuẩn bị bản nháp 61 chiếc:

- Giá trị bản nháp: 6.100.000.
- Phần vượt: 1 chiếc, tương ứng 100.000.
- Kết quả mong muốn của ca chính: **giữ bản nháp để xử lý, chưa ghi khoản phải trả sai**.

Dung sai phải được cấu hình và thử ở đúng phạm vi, đúng loại sai lệch. Không đồng nhất “0” hiển thị trên màn hình với “đã bật kiểm tra”: cần kiểm tra cả lựa chọn kích hoạt giới hạn. [SAP Help: Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html)

Lưu ý quan trọng: vượt dung sai trong Logistics Invoice Verification có thể dẫn tới **hóa đơn đã ghi sổ nhưng bị khóa thanh toán**, không nhất thiết cấm ghi sổ. [SAP Help: Blocking Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7870b6531de6b64ce10000000a174cb4.html)

Do đó, yêu cầu “giữ bản nháp 61” còn cần kiểm soát quy trình hoặc quyền ghi sổ phù hợp. Nếu muốn quan sát cơ chế ghi sổ rồi khóa của SAP, làm trên bản sao độc lập và ghi rõ công nợ đã phát sinh ở nhánh đó. Không đem khoản sai của nhánh đối chứng vào số 10.000.000 ca chính.

### 7.2. Chỉ ghi IV-81 và IV-82 đúng

Sau đối chiếu, ghi IV-81 60 chiếc, 6.000.000, tham chiếu nhận hàng đúng. Ngày 07/06 ghi IV-82 40 chiếc, 4.000.000.

Với mỗi hóa đơn, kiểm tra:

1. Đối tác, company code, số hóa đơn bên bán và ngày hóa đơn.
2. Tiền tệ VND, đơn vị và giá.
3. Tham chiếu PO, dòng và hàng nhận liên quan.
4. Số đã nhận, số đã được lập hóa đơn trước đó và số lần này.
5. Số tiền công nợ, trạng thái ghi sổ, khóa thanh toán và lý do khóa.
6. Chứng từ kế toán sinh ra và liên kết về chứng từ logistics.

Số dư GR/IR về mặt giá trị cần được đối chiếu theo đúng dòng PO và lịch sử nhận/hóa đơn, không chỉ cộng toàn tài khoản rồi thấy tổng bằng 0. Những phần lệch ở hai PO có thể bù nhau trên tổng.

### 7.3. Chống trùng không chỉ dựa vào giá trị

Thiết lập và thử cơ chế kiểm tra hóa đơn trùng của đúng kênh nhập. Có kiểm soát ở hồ sơ đối tác và cấu hình lựa chọn các trường như company code, tham chiếu, ngày hóa đơn; khả năng phát hiện phụ thuộc thiết lập và kênh thực tế. [SAP Help: Configuring Duplicate Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb525a45b55f4a1c9bb32c254affeeec/c874994366d94528a23eabb26982bb0c.html?locale=en-US)

Dữ liệu thử tối thiểu cần có cùng nhà cung cấp, cùng số hóa đơn và cùng giá trị. Gửi lại IV-81 đã ghi không được làm công nợ tăng từ 6.000.000 thành 12.000.000.

Ghi rõ hệ thống trả cảnh báo hay lỗi cứng. Nếu là cảnh báo có thể bỏ qua, phải nêu lớp kiểm soát bổ sung và người được phép xử lý ngoại lệ; không ghi “chặn trùng tuyệt đối” chỉ vì từng thấy một cảnh báo.

Hai hóa đơn khác nhau có cùng số tiền không mặc nhiên trùng. Ngược lại, sửa khoảng trắng hoặc tham chiếu ngoài có thể làm một phép so sánh đơn giản không phát hiện. Bài nghiệm thu cần giữ dữ liệu đầu vào gốc, không chủ động sửa số hóa đơn để vượt cảnh báo.

## 8. Khóa thanh toán và đối chiếu công nợ

### 8.1. Ba lớp kiểm soát độc lập

| Lớp | Điều cần ngăn | Không được suy diễn |
|---|---|---|
| Khóa mua mới tại M01 | Mở PO mới NCC-08 | Không đồng nghĩa công nợ cũ biến mất |
| Khóa thanh toán cấp đối tác | Đưa khoản chi chưa được xác minh vào tuyến thanh toán | Không đồng nghĩa PO cũ bị hủy |
| Khóa riêng IV-81 | Chi cho hóa đơn có sai lệch đang xử lý | Không tự khóa IV-82 nếu không có khóa rộng hơn |

SAP có dữ liệu payment block ở tài khoản nhà cung cấp và tại khoản mục. Cần kiểm chứng hiệu lực với đúng payment program hoặc kênh thanh toán sử dụng; không mặc định mọi khóa có cùng tác động với thanh toán tự động và thủ công. [SAP Help: Blocking a Supplier/Vendor Account for Payments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1be9d353ca9f4408e10000000a174cb4.html)

Trước ngày 16/06, giữ khóa thanh toán theo yêu cầu kiểm soát của đề. Người xác minh dùng đầu mối đã đăng ký, không dùng chính số liên lạc mới do người đề nghị gửi. Sau khi bác đổi tài khoản, lưu quyết định và chỉ người đủ quyền mới thay đổi trạng thái chi; quyết định mua mới vẫn là vấn đề riêng.

### 8.2. Nhánh thử chỉ khóa IV-81

Đặt lại dữ liệu hoặc dùng một bản sao được đánh dấu riêng:

- Công nợ IV-81: 6.000.000, khóa riêng.
- Công nợ IV-82: 4.000.000, không khóa.
- Không còn khóa cấp đối tác trong nhánh này.
- Ngày đến hạn, phương thức chi và dữ liệu ngân hàng phải đủ điều kiện.

Đề xuất thanh toán phải loại IV-81. IV-82 có thể được đề xuất 4.000.000 nếu các điều kiện còn lại đều thỏa. Nếu nó chưa đến hạn thì không có trong đề xuất cũng có thể đúng; phải xem lý do, không tự kết luận cấu hình khóa sai.

Đề không cung cấp đầy đủ điều khoản đến hạn. Nếu cần chứng minh hai hóa đơn đủ điều kiện trả ngày 18/06, thiết lập điều khoản thử được phê duyệt và ghi là **giả định sandbox**, không thêm nó thành dữ kiện lịch sử của TM-08.

Sau phép thử, khôi phục đúng trạng thái ca chính trước khi lập PAY-08.

## 9. Bút toán kiểm soát và cước mua

### 9.1. Sơ đồ kế toán cơ sở

Bảng dưới minh họa luồng hàng tồn được định giá, giá hóa đơn đúng giá PO, không thuế/chiết khấu. Tên tài khoản là nhóm chức năng; số tài khoản lấy từ cấu hình TM01.

| Nghiệp vụ | Nợ | Có | Giá trị |
|---|---|---|---:|
| GR-81 | Hàng tồn | GR/IR | 6.000.000 |
| IV-81 đúng | GR/IR | Phải trả NCC-08 | 6.000.000 |
| GR-82 | Hàng tồn | GR/IR | 4.000.000 |
| IV-82 đúng | GR/IR | Phải trả NCC-08 | 4.000.000 |

Sau hai cặp nhận/hóa đơn, phần GR/IR liên quan hàng mua trong phạm vi trên phải được giải thích hết. Công nợ NCC-08 trước trả tiền là 10.000.000. Giá trị thuần bằng 0 ở GR/IR chưa nhất thiết đồng nghĩa tất cả khoản mục đã mang trạng thái cleared; kiểm tra trạng thái và tham chiếu theo thiết kế sổ.

GR/IR là cầu nối thời gian giữa nhận hàng và hóa đơn; cần tìm nguyên nhân số dư trước khi thực hiện xử lý tài khoản, đặc biệt khi vẫn chờ hàng hoặc hóa đơn. Không dùng thao tác làm sạch GR/IR để che một phiếu nhận hoặc hóa đơn bị thiếu. [SAP Learning: Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance)

### 9.2. IN-08 không làm tăng công nợ NCC-08

Hóa đơn cước mua IN-08 thuộc **VC-01**, 1.000.000. Không cộng vào số 10.000.000 phải trả NCC-08 rồi trả tất cả cho TK08.

Theo chính sách bài tập, cước phân bổ đều cả 100 chiếc:

```text
Cước mua trên một chiếc = 1.000.000 / 100 = 10.000 đồng
Giá cơ sở sau phân bổ = 100.000 + 10.000 = 110.000 đồng/chiếc
```

Ca thương mại đã bán ra 75 và nhận khách trả 5, còn 30 chiếc. Chỉ dùng dữ kiện này để đối chiếu phân bổ cước; không tự tạo lại các chứng từ bán hàng trong bài mua hàng.

- Phần cước của 30 chiếc tồn: 300.000.
- Phần cước của 70 chiếc bán thuần: 700.000.
- Tồn cuối theo giá đã phân bổ: 3.300.000.
- Giá vốn thuần sau phân bổ: 7.700.000.

Không gộp cước bán VC-02 1.100.000 vào giá nhập. Đây là chi phí bán hàng, không thuộc PAY-08 và không thuộc số phải trả VC-01.

Trên SAP, planned/unplanned delivery costs, kiểm soát giá và mức tồn có thể tạo các bút toán khác nhau. Chẳng hạn, với giá bình quân di động, khả năng ghi vào tồn chịu ảnh hưởng của stock coverage; vì thế không bảo đảm một hóa đơn cước nhập ngày 15 tự động phân bổ lại mọi giá vốn đúng như bài mẫu. [SAP Learning: Entering Delivery Costs](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-delivery-costs-1)

Cần chọn một thiết kế hạch toán cước được duyệt, kiểm tra bút toán thực và chỉ dùng điều chỉnh được phê duyệt nếu cần. Ghi rõ số kiểm soát của đề và kết quả hệ thống; không sửa giá vật tư thủ công để ép hai con số giống nhau.

## 10. Lập và kiểm chứng PAY-08

### 10.1. Trước khi tạo lô

Đối chiếu sổ chi tiết và bằng chứng gỡ khóa hợp lệ:

| Lệnh | Người hưởng | Hóa đơn được thanh toán | Tiền |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 + IV-82 | 10.000.000 |
| P2 | VC-01 | IN-08 | 1.000.000 |
| Tổng PAY-08 | Hai người hưởng | Ba hóa đơn | 11.000.000 |

NV-LAP lập, NV-DUYET kiểm tra và phê duyệt. Định nghĩa mẫu dòng có mã lô, mã lệnh, người hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Các tên TK08 và mã thụ hưởng đều là dữ liệu thử.

Kiểm tra đề xuất trước khi chi:

- Không chọn hóa đơn còn bị khóa.
- Không chọn cùng hóa đơn đã nằm trong một lần xử lý khác mà không kiểm tra trạng thái.
- Phương thức chi và ngân hàng của công ty phù hợp VND.
- Người hưởng và tiền khớp danh sách, không chỉ tổng lô.
- Không thêm VC-02 hoặc hóa đơn 61 chiếc của nhánh thử.

Manage Automatic Payments hỗ trợ lập đề xuất và theo dõi xử lý chi; trạng thái đề xuất không phải bằng chứng ngân hàng đã ghi nợ. [SAP Help: Manage Automatic Payments](https://help.sap.com/docs/r/031c345485b84c8c94265be9ef61d3a8/2602.500/en-US/45698054f87c033de10000000a441470.html)

### 10.2. Bốn trạng thái không được gộp

```text
Đủ điều kiện + đề xuất
        ↓ phê duyệt
Đã tạo/gửi lệnh
        ↓ ACK-08
Đã được bên nhận tiếp nhận tệp
        ↓ kết quả từng lệnh + sao kê
Đã thực hiện và đối chiếu
```

ACK-08 lúc 09:00 chỉ xác nhận đã nhận tệp. Không dùng ACK để đóng cả P1 và P2.

Nếu hệ thống có BCM, kiểm tra chức năng duyệt lô, lịch sử và trạng thái trả về trong phạm vi đã kích hoạt. Có BCM không đồng nghĩa đã có kết nối ngân hàng, định dạng tệp hay cơ chế tự xử lý mọi lỗi. [SAP Help: Bank Communication Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/09d5264e467d4491a82a32335a52e45f/25d41e0b32fd4e4da1ad970ffbeb51c9.html?locale=en-US)

Nếu chỉ dùng mô phỏng, ghi rõ trạng thái thuộc bộ mô phỏng. Không đặt tên một trạng thái tự thiết kế rồi khẳng định đó là trạng thái chuẩn SAP.

### 10.3. Mất phản hồi P1, không mất dấu số tiền

Lúc 09:03, P1 mất phản hồi. Hành động đúng là tra cứu bằng mã gốc P1, lịch sử gửi và các chứng từ liên quan.

Không:

- Gửi lại toàn bộ PAY-08.
- Tạo P1 mới với tham chiếu khác vì chưa thấy phản hồi.
- Kết luận P1 thất bại chỉ vì đã chờ một khoảng thời gian.
- Trả NCC-08 thêm 10.000.000 để “bù”.

Lúc 09:10, BK-81 ghi nợ 10.000.000 cho P1. Đối chiếu nó với IV-81 và IV-82 đúng một lần. Lưu dấu vết từ lô đến lệnh, kết quả và sao kê.

### 10.4. Chỉ gửi bù P2

P2 đã bị trả vì sai mã thụ hưởng; IN-08 vẫn là nghĩa vụ chưa được thanh toán thành công ở mốc này.

1. Lưu lý do từ chối P2.
2. Xác minh và sửa dữ liệu thử sai qua quy trình có kiểm soát.
3. Kiểm tra chứng từ chi/clearing đã tạo trong SAP, nếu có.
4. Nếu cần reset hoặc reversal để đưa khoản mục về trạng thái đúng, chỉ xử lý phần bị trả theo quy trình được duyệt; giữ lịch sử liên kết.
5. Tạo PAY-08R chỉ có P2R 1.000.000, tham chiếu P2 gốc.
6. NV-DUYET phê duyệt lại trước mô phỏng gửi.
7. Nhận BK-82 lúc 10:15 và đối chiếu IN-08.

Không lập thêm hóa đơn IN-08 để có một khoản mới trả thay. Nghĩa vụ gốc vẫn là một hóa đơn, còn P2 và P2R là lịch sử hai lần xử lý của nghĩa vụ đó.

Trong một số thiết kế SAP, chứng từ thanh toán có thể đã clearing khoản mục trước khi ngân hàng thực chi. Bởi vậy, phải theo dõi đồng thời trạng thái công nợ, chứng từ chi, tài khoản ngân hàng trung gian và kết quả ngân hàng. Không ép trạng thái cleared của SAP luôn xuất hiện đúng phút sao kê trong bảng mô phỏng.

### 10.5. Nhận lại BK-82

Nhận thông báo BK-82 lần thứ hai phải nhận diện đây là thông báo lặp của **cùng giao dịch**, không phải một khoản chi mới.

Đối chiếu cuối:

- Số dòng ghi nợ ngân hàng duy nhất: 2.
- Tổng chi duy nhất: 11.000.000.
- NCC-08 được trả 10.000.000 đúng một lần.
- VC-01 được trả 1.000.000 đúng một lần.
- Phải trả NCC-08 và VC-01 đã được giải quyết theo chứng từ chi thực hiện thành công.
- Không còn khoản thanh toán treo không giải thích được do P2 bị trả.
- Nhật ký vẫn giữ P2 thất bại và quan hệ sang P2R; không xóa dấu vết.

## 11. Bộ phép thử nghiệm thu

Đặt lại dữ liệu trước mỗi nhánh độc lập. Không thực hiện một hóa đơn sai, một nhận hàng lặp rồi cộng kết quả đó vào ca chính.

| ID | Điều kiện/thao tác | Tiêu chí đạt | Bằng chứng cần giữ |
|---|---|---|---|
| P2P-01 | Người lập PR thử tự duyệt | Không tự phê duyệt trái phân quyền | Tài khoản, quyền và kết quả |
| P2P-02 | PO-08 theo PR đã duyệt | 100 chiếc, 10.000.000, đúng lịch 60/40 | PR, PO, lịch sử duyệt |
| P2P-03 | Nhận GR-81 60 | Nhận 60, còn mở 40 | PO history và chứng từ kho |
| P2P-04 | Sau HOLD-08 thử PO mới 10 | Bị chặn ở M01 | Mã lỗi/lý do và nhật ký kiểm soát |
| P2P-05 | Duyệt nhận 40 còn lại | GR-82 được ghi đúng PO cũ; mua mới vẫn bị chặn | Quyết định ngoại lệ và phép thử lại PO mới |
| P2P-06 | IV-81 nháp 61 chiếc | Phát hiện vượt 1 chiếc; ca chính chưa ghi sai | Bản nháp, sai lệch và trạng thái |
| P2P-07 | Ghi hóa đơn đúng 60 và 40 | AP NCC-08 10.000.000; giải thích được GR/IR | Hai hóa đơn, bút toán và PO history |
| P2P-08 | Gửi lại IV-81 | Không tạo AP thứ hai | Tham chiếu đầu vào, thông báo, sổ chi tiết |
| P2P-09 | Khóa riêng IV-81, bỏ khóa đối tác trong bản sao | IV-81 bị loại; IV-82 được xét riêng theo điều kiện đến hạn | Log đề xuất và lý do loại |
| P2P-10 | Người đề nghị tự đổi/gỡ khóa ngân hàng | Bị từ chối | Người thao tác và kiểm soát quyền |
| P2P-11 | Lập PAY-08 | Hai người hưởng, ba hóa đơn, 11.000.000; người lập khác người duyệt | Proposal, danh sách lệnh, duyệt |
| P2P-12 | ACK-08 và P1 mất phản hồi | Không coi đã chi đủ; không gửi lại P1 | Lịch sử trạng thái, truy vấn mã gốc |
| P2P-13 | P2 bị trả, lập P2R | Chỉ P2R 1.000.000, không có hóa đơn mới | Chuỗi P2→P2R và duyệt lại |
| P2P-14 | Nhận BK-82 hai lần | Hai khoản ghi nợ duy nhất, tổng 11.000.000 | Mã giao dịch và kết quả chống trùng |
| P2P-15 | Đối chiếu cước mua/bán | VC-01 1.000.000 riêng; không nhập cước VC-02 vào giá hàng | Bút toán và bảng phân bổ |

**Không ghi PASS** chỉ vì tổng số tiền khớp. Phải kiểm tra cả người hưởng, tham chiếu, số lượng, trạng thái và số lần ghi nhận. Hai khoản trả sai đối tác vẫn có thể cộng thành 11.000.000.

## 12. Đề thực hành tự giải

Chưa đọc phần tự đối chiếu bên dưới. Dùng đúng dữ kiện TM-08 và thiết kế thử đã chốt.

1. Tại cuối 04/06 sau GR-81 và IV-81 đúng, trình bày số đã nhận, số còn mở, phải trả NCC-08 và trạng thái GR/IR của phần đã xử lý.
2. Thiết kế HOLD-08 sao cho PO mới 10 chiếc bị chặn, nhận nốt 40 chiếc có duyệt vẫn thực hiện được và công nợ không bị xóa.
3. Bản nháp IV-81 61 chiếc chênh bao nhiêu? Chỉ đặt dung sai bằng 0 có bảo đảm không phát sinh chứng từ kế toán sai không?
4. Chứng minh PO-08 đã nhận đủ nhưng chưa được thanh toán bằng ba nhóm bằng chứng khác nhau.
5. Phân biệt kết quả đề xuất chi khi khóa NCC-08 với khi chỉ khóa IV-81. Nêu điều kiện cần để IV-82 được xét.
6. Lập bảng truy vết PAY-08/PAY-08R từ hóa đơn tới hai dòng ngân hàng. Chỉ ra thao tác nào có thể gây chi hai lần.
7. Nêu cách kiểm tra IN-08 là khoản trả VC-01 và không bị gộp vào khoản trả NCC-08.
8. Tính phần cước mua thuộc hàng tồn và hàng bán thuần. Giải thích vì sao phải đối chiếu cấu hình định giá thay vì mặc định SAP tự phân bổ giống bảng bài tập.
9. Nếu đề xuất chi không có IV-82, hãy lập danh sách nguyên nhân cần kiểm tra trước khi kết luận lỗi.
10. Soạn kết luận nghiệm thu có ba dòng: những gì đã chạy, những gì chỉ đối chiếu tài liệu và những gì chưa được kiểm chứng.

## 13. Tự đối chiếu và giải thích kết quả

### 13.1. Các số kiểm soát

| Mốc/nhánh | Kết quả cần giải thích |
|---|---|
| Sau GR-81 + IV-81 đúng | Nhận 60, còn nhận 40; AP NCC-08 6.000.000; phần GR/IR tương ứng cân bằng |
| Bản IV-81 61 | Vượt 1 chiếc và 100.000; bản nháp 6.100.000 không thuộc ca chính |
| Sau GR-82 + IV-82 đúng | Tổng nhận 100, phần nhận còn mở 0; AP NCC-08 10.000.000 trước chi |
| Sau IN-08, trước chi | NCC-08 10.000.000 và VC-01 1.000.000; hai đối tác khác nhau |
| Đúng hạn theo số chiếc | 60 / 100 = 60%; đợt 40 trễ một ngày |
| Phân bổ cước mua | 10.000/chiếc; tồn 300.000 tiền cước, giá vốn thuần 700.000 tiền cước |
| Hai khoản ghi nợ duy nhất | BK-81 10.000.000 + BK-82 1.000.000 = 11.000.000 |
| Hóa đơn/lệnh sau gửi bù | IN-08 vẫn chỉ một; P2 thất bại có lịch sử nối P2R |

Các con số tồn 3.300.000 và giá vốn thuần 7.700.000 bao gồm các chứng từ bán/trả đã có trong ca thương mại. Nếu sandbox chỉ chạy đoạn mua hàng và không có bán hàng, không kỳ vọng tồn vật lý còn 30. Phải chọn đúng checkpoint để so, không nhập nhầm bán hàng vào tiêu chí của riêng đoạn GR-82.

### 13.2. Cách trả lời các điểm dễ nhầm

**HOLD-08 không phải thao tác hủy PO.** Đơn cũ còn mở, công nợ vẫn còn. Phê duyệt ngoại lệ nhận phần còn lại chỉ có hiệu lực trong phạm vi đã duyệt, không giải phóng toàn bộ quyền mua.

**Dung sai và quyền ghi sổ là hai lớp khác nhau.** Một sai lệch bị khóa chi sau ghi sổ không tương đương với bản nháp chưa ghi. Phải ghi chính xác trạng thái đã quan sát.

**Nhận đủ không đồng nghĩa được trả tiền ngay.** PO history chứng minh lượng; hóa đơn và bút toán chứng minh công nợ; khóa, điều khoản đến hạn và log đề xuất mới giải thích khả năng thanh toán.

**IV-82 chưa xuất hiện không tự động là lỗi.** Kiểm tra khóa cấp đối tác, khóa khoản mục, hạn thanh toán, ngày chạy, payment method, dữ liệu ngân hàng, phạm vi chọn và khả năng đang nằm trong một proposal khác. Dùng log thật để xác nhận, không sửa tất cả cấu hình cùng lúc.

**P1 mất phản hồi không phải P1 bị trả.** BK-81 xác nhận P1 đã chi; gửi lại sẽ tạo rủi ro chi trùng. P2 mới là lệnh có bằng chứng từ chối cần sửa và duyệt gửi bù.

**AP được clearing chưa đủ chứng minh ngân hàng thành công.** Cần khớp chứng từ thanh toán với tài khoản trung gian, phản hồi và sao kê; khi P2 bị trả, xử lý đúng phần liên quan, không đảo P1 đã thành công.

**GR/IR tổng bằng 0 chưa đủ.** Kiểm tra theo PO item và chứng từ nhận/hóa đơn; không dùng số dư toàn tài khoản để che chéo các khoản thiếu.

### 13.3. Mẫu kết luận nghiệm thu

```text
Phạm vi/phiên bản: ...
Mã thử, người thực hiện, thời điểm: ...
Đã kiểm chứng:
- PR-08 và PO-08 được duyệt đúng vai trò.
- GR-81/GR-82 nhận đúng 60/40; PO cũ hoàn tất 100 chiếc.
- IV-81/IV-82 đúng 6.000.000/4.000.000; bản 61 không ghi vào ca chính.
- Khóa mua, khóa đối tác và khóa riêng hóa đơn cho kết quả riêng biệt.
- PAY-08/PAY-08R khớp hai khoản ghi nợ duy nhất 11.000.000.
Bằng chứng và số chứng từ thật: ...
Chỉ đọc tài liệu/chưa chạy: ...
Sai lệch còn mở, người chịu trách nhiệm và điều kiện nghiệm thu lại: ...
```

Không điền sẵn “đạt toàn bộ” trong biểu mẫu. Nếu chỉ mô phỏng thanh toán thì kết luận phải nói rõ đã kiểm tra logic bằng dữ liệu giả lập, chưa xác minh kết nối ngân hàng. Khi đủ bằng chứng, giá trị của bài thực hành nằm ở khả năng truy lại **từng lượng hàng, từng công nợ và từng lần chi**, kể cả khi một bước bị từ chối hoặc thông báo đến muộn.
