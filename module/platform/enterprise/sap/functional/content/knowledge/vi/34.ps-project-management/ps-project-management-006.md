# Truy mua ngoài, nhận hàng, xác nhận hoạt động và chi phí nhân lực đến cam kết hoặc thực tế dự án

## Mục tiêu và phạm vi

Trong quản lý dự án SAP PS, một con số chi phí chỉ đáng tin khi truy được về đúng đối tượng nhận, dòng chứng từ và thời điểm ghi nhận. Bài này thuộc phạm vi SAP_FUNCTIONAL: kiểm chứng liên kết nghiệp vụ giữa PS, MM, CO và FI, thay vì chỉ xem tổng chi phí trên báo cáo.

Sau bài học, bạn có thể:

- Phân biệt kế hoạch, cam kết mua, chi phí thực tế và thanh toán.
- Truy từ WBS hoặc network activity về yêu cầu mua, đơn mua, nhận hàng/nghiệm thu dịch vụ và hóa đơn nhà cung cấp.
- Truy giờ công từ bảng giờ hoặc xác nhận hoạt động đến phân bổ chi phí nội bộ.
- Giải thích chi phí đến sai WBS, thiếu ở kỳ chốt, còn cam kết sau nhận một phần hoặc bị tính trùng.
- Lập bộ bằng chứng đủ để người khác kiểm lại, không phụ thuộc ảnh chụp một số tổng.

**Phạm vi triển khai:** bài dùng cách nhìn PS với WBS, network và activity trong SAP ERP hoặc SAP S/4HANA có chức năng tương ứng. Ứng dụng, giao dịch và cách cập nhật có thể khác giữa phiên bản, mô hình triển khai và cấu hình. Không mặc định các ứng dụng của Professional Services hay mọi chức năng Cloud đều có trong hệ thống PS đang dùng. Mọi thao tác thử phải ở môi trường đào tạo hoặc bản sao được phép.

## 1. Bốn đại lượng không được đánh đồng

| Đại lượng | Câu hỏi nó trả lời | Không được suy ra |
|---|---|---|
| Chi phí kế hoạch | Dự kiến cần bao nhiêu nguồn lực? | Đã đặt mua hoặc đã phát sinh |
| Cam kết mua còn mở | Phần yêu cầu/đơn mua nào còn chiếm nguồn lực dự kiến? | Đã là chi phí hoặc đã trả tiền |
| Chi phí thực tế | Giá trị nào đã được ghi nhận vào đối tượng chi phí? | Nhà cung cấp đã nhận tiền |
| Thanh toán | Khoản phải trả nào đã được thanh toán? | Chi phí chỉ bắt đầu phát sinh lúc trả tiền |

Ngân sách là giới hạn quản trị được phê duyệt, không phải một tên khác của kế hoạch. Trong bài tập giản lược có thể tính mức sử dụng bằng thực tế cộng cam kết mở. Không biến công thức đó thành mô tả đầy đủ cho mọi cấu hình Availability Control.

Ví dụ: nhận đủ một dịch vụ 1,5 triệu có giá trị, chưa có hóa đơn và chưa thanh toán. Chi phí dự án có thể đã tăng tại bước nhận dịch vụ. Chờ đến khi trả tiền mới tìm chi phí sẽ làm sai kỳ. Ngược lại, một đơn mua mới lập không phải bằng chứng dịch vụ đã được thực hiện.

Trong PS tích hợp mua hàng, yêu cầu mua có thể tạo cam kết yêu cầu mua; khi chuyển thành đơn mua, giá trị chuyển sang loại cam kết đơn mua. Các giao dịch tiếp theo làm giảm cam kết. Không cộng cả hai trạng thái của cùng một nhu cầu như hai nghĩa vụ độc lập. [SAP Help: Commitments Management](https://help.sap.com/docs/SAP_ERP/29e1b7170a344430b27643ca050d4247/68cfb9537cceb44ce10000000a174cb4.html?locale=en-US&version=6.17.latest).

## 2. Xác định đối tượng giữ chi phí trước khi xem số

### 2.1. WBS, network và activity

Một cấu trúc minh họa để truy vết có thể là:

```text
Dự án PS-07
├─ WBS-10: Tư vấn
│  └─ Activity nội bộ: ghi giờ tư vấn
└─ WBS-20: Triển khai
   ├─ Activity nội bộ: ghi giờ triển khai
   └─ Activity dịch vụ ngoài: theo dõi phần thuê ngoài trong bản sao thử
```

Tên các activity ở sơ đồ là vai trò minh họa, không phải mã đã có sẵn trong dữ kiện DV-07. Nếu hệ thống thử dùng network, ghi bổ sung mã network và activity thực tế vào bảng ánh xạ trước khi chạy.

**Đối tượng hạch toán trực tiếp** và **nút tổng hợp báo cáo** có thể khác nhau. Chi phí có thể nằm trên activity/network hoặc order được gán cho WBS, rồi được hiển thị khi tổng hợp dự án. Không tìm thấy dòng ghi trực tiếp trên WBS chưa đủ để kết luận mất chi phí. SAP mô tả account assignment là liên kết xác định đối tượng nhận chi phí; order được gán cho WBS vẫn là đối tượng chi phí riêng trong quá trình thực hiện. [SAP Learning: Executing a Project](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/executing-a-project).

Quy tắc kiểm tra:

1. Ghi rõ chi phí được nhận trực tiếp ở WBS, network header hay activity.
2. Xác định báo cáo có bao gồm các đối tượng gán bên dưới không.
3. Chọn hoặc các dòng chi tiết không trùng, hoặc một mức tổng hợp thích hợp.
4. Không cộng tổng dự án với tổng WBS và tiếp tục cộng activity bên dưới.
5. Nếu đã quyết toán, tách phát sinh ban đầu và dòng chuyển đi/nhận về. Số dư sau quyết toán bằng 0 không có nghĩa dự án chưa từng tiêu hao nguồn lực.

### 2.2. Bộ nhận diện tối thiểu

Khi lưu bằng chứng, dùng các cột sau; trường nào không áp dụng phải ghi rõ:

| Nhóm | Nội dung cần giữ |
|---|---|
| Phạm vi | Hệ thống/bản sao, company code, controlling area, dự án, WBS |
| Đối tượng nhận | Loại đối tượng, network, activity/order nếu có |
| Thời gian | Năm tài chính, kỳ, ngày chứng từ, ngày hạch toán, mốc chốt dữ liệu |
| Nguồn | Loại chứng từ, số chứng từ, năm, dòng, tham chiếu nguồn |
| Giá trị | Số lượng, đơn vị, tiền tệ, giá trị có dấu, loại giá trị thực tế/cam kết |
| Phân loại chi phí | Tài khoản hoặc cost element, đối tượng gửi nếu là phân bổ nội bộ |
| Vòng đời | Trạng thái duyệt/ghi sổ, chứng từ đảo, dòng thay thế, phần còn mở |

Số chứng từ một mình không phải khóa an toàn giữa các năm, hệ thống hoặc loại chứng từ. Hai dòng cùng 1,5 triệu cũng chưa chắc là cùng một nghiệp vụ.

## 3. Kiểm tra thiết kế trước khi thử chứng từ

Không bắt đầu bằng cách đổi tài khoản để số báo cáo “khớp”. Trước tiên cần nắm thiết kế và đối tượng đúng.

| Điểm kiểm tra | Bằng chứng nên có | Rủi ro nếu bỏ qua |
|---|---|---|
| WBS/network/activity được phép ghi nhận | Mã đối tượng, trạng thái, phạm vi sử dụng | Chứng từ bị chặn hoặc ghi sang đối tượng khác |
| Account assignment của dòng mua | Đối tượng nhận, tỷ lệ/số lượng chia nếu có nhiều đối tượng | Toàn bộ PO đúng tổng nhưng WBS sai |
| Loại nhận hàng | Nhận có giá trị hay không có giá trị | Tìm chi phí ở sai bước |
| Tuyến dịch vụ | Cách nhập và chấp nhận dịch vụ trong giải pháp đang dùng | Nhầm phiếu nháp với dịch vụ đã nhận |
| Cam kết được cập nhật | Thiết lập và một dòng mẫu trước/sau sự kiện | Cam kết bằng 0 bị hiểu nhầm là không còn nhu cầu |
| Hoạt động nội bộ | Work center, cost center gửi, activity type, đơn vị và giá | Giờ đúng nhưng chi phí bằng 0 hoặc sai giá |
| Tuyến bảng giờ | Điều kiện release/approve, đích transfer, nhật ký xử lý | Bảng giờ có dữ liệu nhưng PS/CO chưa có chi phí |
| Chốt kỳ | Ngày hạch toán, lịch kỳ, xử lý chi phí chưa hoàn tất thủ tục | Chi phí tháng 6 bị đẩy toàn bộ sang tháng 7 |

Với xác nhận trực tiếp trong PS, SAP yêu cầu activity được release và control key cho phép xác nhận. Việc cập nhật chi phí hoặc các xử lý liên quan có thể được thực hiện ngay hoặc qua xử lý nền tùy cấu hình. Vì vậy phải xem cả thông báo và nhật ký xử lý sau khi lưu. [SAP Help: Confirmation Directly in the Project System](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/3565b6531de6b64ce10000000a174cb4.html).

## 4. Truy tuyến mua ngoài

### 4.1. Chuỗi chứng từ và câu hỏi kiểm chứng

Network có thể tạo yêu cầu mua cho hoạt động gia công ngoài, hoạt động dịch vụ hoặc vật tư mua trực tiếp. Yêu cầu mua cũng có thể được tạo thủ công rồi gán vào WBS. Đây là các tuyến khác nhau cần nhận diện, không phải bắt buộc mọi dòng mua đều có một activity sinh nguồn. [SAP Learning: Posting Documents to Networks](https://learning.sap.com/courses/discovering-the-basics-of-sap-s-4hana-project-system/carrying-out-procurement-activities-in-networks_bd30204a-0904-4707-8917-9d8a1bec5997).

| Nấc truy vết | Câu hỏi phải trả lời | Bằng chứng |
|---|---|---|
| Nhu cầu mua | Ai yêu cầu, cho phần việc nào? | Activity/vật tư hoặc đề nghị mua và WBS |
| Purchase Requisition, PR | Dòng nào được chuyển sang mua? | PR/item, số lượng/giá trị, account assignment |
| Purchase Order, PO | Giá trị đặt mua thực sự là bao nhiêu? | PO/item, lịch sử thay đổi, tham chiếu PR |
| Nhận hàng/nhận dịch vụ | Đã nhận bao nhiêu, đã chấp nhận chưa? | Chứng từ nhận, dòng PO, ngày hạch toán |
| Hóa đơn nhà cung cấp | Phần đã nhận được đối soát thế nào? | Invoice/item, tham chiếu PO/nhận, chênh lệch |
| Chi phí dự án | Giá trị cuối cùng đến đối tượng nào? | Dòng thực tế và chứng từ nguồn/đối ứng |
| Phần chưa thực hiện | Cam kết nào vẫn còn mở? | Báo cáo cam kết và số lượng/giá trị PO còn lại |

Hãy truy **từng dòng**, không chỉ header. Một PO có thể có nhiều WBS nhận chi phí, nhiều đợt nhận và nhiều hóa đơn.

### 4.2. Điểm phát sinh thực tế không cố định cho mọi PO

Tùy account assignment và nhận hàng có giá trị hay không, thực tế có thể ghi ở nhận hàng hoặc nhận hóa đơn. Với nhận có giá trị, hóa đơn về sau chủ yếu đối soát khoản đã nhận và có thể ghi thêm chênh lệch giá. Dịch vụ theo tuyến mô tả trong tài liệu SAP có bước ghi nhận phần thực hiện và bước chấp nhận. [SAP Learning: Performing the Purchasing Process](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-the-purchasing-process).

Ví dụ bút toán nguyên lý cho **mua tiêu dùng trực tiếp, nhận có giá trị, không thuế, không chênh lệch**:

```text
Nhận phần đã thực hiện:
  Nợ chi phí với đối tượng nhận dự án
  Có tài khoản trung gian nhận hàng/nhận hóa đơn (GR/IR)

Nhận hóa đơn nhà cung cấp:
  Nợ GR/IR
  Có phải trả nhà cung cấp

Thanh toán:
  Giảm phải trả nhà cung cấp
  Giảm tiền
```

Đây là mô hình kiểm chứng, không phải hướng dẫn chọn tài khoản cụ thể. Định khoản thực tế còn phụ thuộc định giá, tài khoản, thuế và cấu hình. Không nhập lại toàn bộ giá trị hóa đơn thành một chi phí dự án thứ hai nếu nhận hàng đã ghi chi phí đó.

**Giới hạn quan trọng về vật tư:** không áp mô hình tiêu dùng trực tiếp trên cho mọi hàng nhập kho. Với tồn kho có giá trị, nhận hàng có thể tăng tồn kho; khi xuất dùng mới ghi tiêu hao vào đối tượng nhận. Tồn kho dự án có giá trị và không có giá trị có luồng lượng/giá trị khác nhau. Cần nhận diện loại stock trước khi kết luận thời điểm phát sinh chi phí. [SAP Learning: Processing Material Requirements](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/processing-material-requirements).

### 4.3. Dịch vụ thuê ngoài không phải nghiệm thu của khách hàng

Service Entry Sheet, SES, ghi phần dịch vụ **do nhà cung cấp thực hiện cho doanh nghiệp**. Nghiệm thu của khách hàng trong hợp đồng bán là một bằng chứng khác. Không dùng AC-06 hoặc AC-07 của DV-07 thay cho bằng chứng nhận dịch vụ mua ngoài.

Tùy tuyến được triển khai, cần kiểm tra số lượng dịch vụ, dòng PO, đối tượng nhận và trạng thái chấp nhận. Bảng giờ của người làm thuê ngoài có thể là nguồn cho tuyến nhận dịch vụ; không mặc định mọi giờ trong CATS là giờ nhân viên nội bộ. [SAP Learning: Integrating Service Activities](https://learning.sap.com/courses/project-logistics-control-in-sap-s-4hana/integrating-service-activities).

Để kiểm chứng một phần nghiệm thu:

- So PO ban đầu với phần đã nhận, không so cả PO với một lần nhận.
- Kiểm tra dịch vụ đã được chấp nhận, không chỉ đã nhập vào phiếu.
- Ghi ngày hạch toán riêng với ngày thực hiện.
- Mở lịch sử PO để nhận diện hủy nhận, nhận lại hoặc điều chỉnh.
- Đối chiếu cam kết mở sau sự kiện với nghĩa vụ còn lại thực sự.
- Đóng phần chưa làm chỉ khi có căn cứ nghiệp vụ; không đóng để làm đẹp báo cáo.

## 5. Truy xác nhận hoạt động và chi phí nhân lực

### 5.1. Từ giờ đến chi phí nội bộ

Cần tách ba câu hỏi:

1. Bao nhiêu giờ đã làm?
2. Bao nhiêu giờ đã hoàn tất duyệt và chuyển sang ứng dụng nhận?
3. Bao nhiêu giờ được khách nghiệm thu và được tính phí?

Câu thứ ba không tự quyết định câu thứ nhất. Trong DV-07, giờ bị trả hồ sơ vẫn là giờ đã làm và có chi phí, dù chưa đủ điều kiện tính phí.

Về cơ chế SAP, xác nhận activity có thể sinh phân bổ hoạt động: activity nhận chi phí, cost center của work center được ghi giảm qua phân bổ. CATS lưu giờ rồi chuyển dữ liệu đã release và được duyệt khi quy trình yêu cầu sang ứng dụng nhận. Vì thế **lưu bảng giờ không đồng nghĩa đã có bút toán chi phí**. [SAP Learning: Activity Confirmation and CATS](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/executing-projects-using-activity-confirmation-and-the-cross-application-time-sheet-cats).

Bộ đối chiếu nhân lực nên gồm:

| Lớp dữ liệu | Khóa/cột quan trọng |
|---|---|
| Giờ nguồn | Người làm, ngày làm, dòng bảng giờ, giờ, đơn vị |
| Duyệt | Trạng thái, lý do trả về, dòng gốc khi duyệt bổ sung |
| Đích PS | Network/activity hoặc đối tượng nhận được thiết kế |
| Phân bổ | Chứng từ, cost center gửi, activity type, lượng, giá trị |
| Chốt kỳ | Kỳ phát sinh, kỳ ghi sổ, điều chỉnh đã ghi và lần hoàn nhập |
| Tính phí | WBS, giờ đã nghiệm thu; không lấy tự động từ tổng chi phí |

Một giờ có thể phục vụ nhiều nhu cầu thông tin, nhưng tuyến hạch toán chi phí phải có kiểm soát chống ghi trùng. Không vừa chuyển bảng giờ để tạo xác nhận sinh phân bổ, vừa nhập một phân bổ thủ công cho cùng lượng giờ mà không có căn cứ điều chỉnh.

### 5.2. Kiểm tra giá, không lấy giá bán làm giá nội bộ

Chuỗi cần kiểm tra là: activity → work center → cost center gửi và activity type → đơn vị → giá được áp dụng cho kỳ/chiến lược định giá. Trong lập kế hoạch hoạt động nội bộ, SAP sử dụng các liên kết này cùng lượng công việc; giá có thể được duy trì theo kỳ. Không suy giá thực tế chỉ từ một ô giá kế hoạch mà bỏ qua thiết lập định giá thực tế. [SAP Learning: Performing Cost Planning of Internal Activities](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-cost-planning-of-internal-activities).

Trong bài tập DV-07, đã **quy ước riêng** giá nội bộ là 400.000 đồng/giờ:

```text
Giá trị nhân lực cần phản ánh = giờ thực làm × 400.000
Giá bán dịch vụ             = giờ đủ điều kiện tính phí × 1.000.000
```

Không dùng 1.000.000 làm giá phân bổ nội bộ. Khi hệ thống cho kết quả khác 400.000, giải thích bằng dữ liệu chủ, đơn vị hoặc phương pháp mô phỏng; không sửa lượng giờ để ép giá trị khớp.

### 5.3. Hoạt động đã xác nhận nhưng chưa thấy chi phí

Dùng trình tự chẩn đoán sau:

1. Xác nhận đúng activity và ngày hạch toán chưa?
2. Dòng có lượng công việc hợp lệ và đúng đơn vị không?
3. Work center, cost center gửi và activity type có đúng không?
4. Giá theo thiết kế có tồn tại cho trường hợp này không?
5. Xử lý sau xác nhận/transfer đã hoàn tất hay có lỗi?
6. Báo cáo có chọn đúng kỳ, đối tượng và loại giá trị không?
7. Có dòng đảo hoặc phân bổ lại làm số dư ròng bằng 0 không?

Không chuyển trực tiếp sang “nhập thêm chi phí”. Nếu lỗi nằm ở xử lý nền, nhập tay rồi chạy lại có thể tạo hai lần chi phí.

## 6. Phương pháp truy vết hai chiều

### 6.1. Từ báo cáo xuống nguồn

- Chốt phạm vi: một bản sao, năm/kỳ, tiền tệ và thời điểm lấy dữ liệu.
- Lấy riêng thực tế và cam kết; giữ dấu âm/dương.
- Mở dòng bất thường để xem chứng từ gốc và đối tượng nhận.
- Với mua ngoài, nối về PO/item và lịch sử nhận/hóa đơn.
- Với nhân lực, nối về xác nhận hoặc bảng giờ và chứng từ phân bổ.
- Với điều chỉnh, giữ quan hệ gốc, đảo, thay thế; không xóa dòng âm khỏi đối chiếu.

Ở hệ thống có báo cáo line item tương ứng, SAP hỗ trợ điều hướng về chứng từ gốc và chứng từ kế toán. Báo cáo có thể tổng hợp các trường không nằm trong layout, nên cần hiển thị đủ cột phân biệt trước khi kết luận trùng hoặc thiếu. Sửa sai đối tượng qua reposting có tham chiếu cũng cần được giữ trong chuỗi bằng chứng. [SAP Learning: Performing Internal Activities](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-internal-activities).

### 6.2. Từ nguồn lên báo cáo

Chiều ngược lại phát hiện những nghiệp vụ không xuất hiện trong báo cáo:

- Chọn các dòng nguồn đã đủ điều kiện ghi nhận.
- Tìm dòng đích bằng khóa chứng từ và đối tượng, không chỉ bằng số tiền.
- Đánh dấu rõ: có đủ, chờ xử lý, bị từ chối, sai đối tượng, khác kỳ hoặc đã đảo.
- Tổng hợp chỉ các dòng có quan hệ rõ; giữ danh sách ngoại lệ riêng.
- Đối chiếu lại tổng chi tiết không trùng với tổng báo cáo.

Ví dụ một bảng kiểm:

| Nguồn | Đích dự kiến | Dòng đích | Kỳ đích | Kết luận |
|---|---|---|---|---|
| PO/item và nhận từng phần | WBS/activity theo thiết kế | Chứng từ nhận có giá trị | Theo ngày hạch toán | Thực tế và cam kết giảm tương ứng |
| Bảng giờ đã chuyển | Activity nội bộ | Xác nhận/phân bổ | Theo chứng từ đích | Kiểm đủ lượng và giá trị |
| Giờ tháng 6 đang thiếu thủ tục | WBS phát sinh | Điều chỉnh chốt kỳ được duyệt | Tháng 6 | Theo dõi hoàn nhập/thay thế |
| Dòng ghi nhầm WBS | WBS sai và WBS đúng | Gốc + điều chỉnh | Các kỳ liên quan | Giải thích được chênh từng WBS |

Bảng này là mẫu làm việc, không khẳng định mỗi nguồn luôn chỉ tạo một dòng đích. Phân chia account assignment, dòng đối ứng và điều chỉnh có thể tạo nhiều dòng. Cần kiểm cả tính đầy đủ lẫn tính không trùng.

## 7. Bài thực hành DV-07

### 7.1. Đề A: Chi phí nhân lực qua hai kỳ

Dùng phần gốc của dự án dịch vụ PS-07, đơn vị đồng VND, bỏ qua thuế. Chốt tháng theo giờ Việt Nam. WBS-10 là tư vấn, WBS-20 là triển khai. Chi phí ghi ở tháng phát sinh, không vốn hóa; đây là quy ước bài tập, không phải chính sách bắt buộc cho mọi doanh nghiệp.

| Ngày năm 2026 | Nguồn | Dữ kiện |
|---|---|---|
| 25/06 | TS-10 | WBS-10 làm 12 giờ, tất cả được duyệt |
| 26/06 | TS-20 | WBS-20 làm 8 giờ, 5 giờ được duyệt, 3 giờ trả về vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 là 600.000 được khách duyệt thu lại; chi phí nội bộ WBS-20 là 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20, không có giờ làm hoặc chi phí mới |

Giá nội bộ: 400.000 đồng cho mỗi giờ thực làm. Giá bán: 1.000.000 đồng/giờ, chỉ tính phí khi giờ được duyệt và khách nghiệm thu. Đề nghị thêm 2 giờ chưa được duyệt **không nằm trong bảng giờ**.

Yêu cầu:

1. Lập bảng nối nguồn giờ → WBS/activity → lượng đã chuyển → chi phí.
2. Tính riêng giờ thực làm, giờ được duyệt và giờ khách nghiệm thu tại 30/06.
3. Xác định chi phí nhân lực, chi phí khác và tổng chi phí từng WBS tháng 6.
4. Nếu chỉ 17 giờ được chuyển vào PS/CO trước chốt, nêu cách phản ánh đủ chi phí tháng 6 mà không giả mạo trạng thái duyệt của 3 giờ còn lại.
5. Chứng minh TS-20R không tạo thêm chi phí kinh tế của tháng 7.
6. Ghi rõ dùng tuyến hệ thống nào hoặc mô phỏng bằng sổ đối chiếu nào.

### 7.2. Đề B: Nhận dịch vụ ngoài từng phần

Dùng **bản sao thử riêng** của WBS-20, không đưa giao dịch thử vào kết quả Đề A:

- Ngân sách: 10 triệu.
- Chi phí thực tế ban đầu: 3,6 triệu.
- Cam kết PO còn mở: 4 triệu.
- Nhận và chấp nhận 1,5 triệu dịch vụ thuộc đúng cam kết 4 triệu.
- Chọn mô hình nhận có giá trị, cập nhật thực tế tại bước nhận; không có chênh giá, thuế hoặc tỷ giá.
- Sau đó đóng hợp lệ phần chưa thực hiện còn lại.

Không có sẵn số PR, PO, SES hay chứng từ nhận trong dữ kiện. Nếu có sandbox, dùng số hệ thống sinh và ghi lại; nếu chỉ mô phỏng, ghi rõ số tham chiếu do người học đặt không phải chứng từ SAP đã hạch toán.

Yêu cầu:

1. Tính thực tế và cam kết sau khi nhận 1,5 triệu.
2. Chỉ ra vì sao không được cộng thêm toàn bộ 4 triệu vào chi phí.
3. Tính số cam kết giải phóng và số khả dụng sau khi đóng phần chưa thực hiện.
4. Vẽ chuỗi PO/item → dòng nhận dịch vụ → dòng thực tế → cam kết còn mở.
5. Nêu bằng chứng cần có nếu cam kết không giảm như dự kiến.

## 8. Tự đối chiếu

### 8.1. Đáp án Đề A

Tại 30/06:

- Thực làm: 20 giờ.
- Được duyệt: 17 giờ.
- Khách nghiệm thu: 12 giờ.
- Không cộng 2 giờ đề nghị chưa có trong bảng giờ.

| WBS | Nhân lực | Chi phí khác | Tổng tháng 6 |
|---|---:|---:|---:|
| WBS-10 | 12 × 400.000 = 4.800.000 | Chi hộ 600.000 | 5.400.000 |
| WBS-20 | 8 × 400.000 = 3.200.000 | Tự chịu 400.000 | 3.600.000 |
| PS-07 | 8.000.000 | 1.000.000 | 9.000.000 |

Chi hộ được thu lại vẫn nằm trong chi phí của tình huống. Khả năng thu lại không làm khoản 600.000 biến mất khỏi bảng chi phí.

**Một phương pháp mô phỏng khi tuyến CATS chỉ chuyển 17 giờ đã được duyệt:**

| Khoản đối chiếu | Tháng 6 | Tháng 7 |
|---|---:|---:|
| Phân bổ cho 12 giờ WBS-10 | 4.800.000 | 0 |
| Phân bổ cho 5 giờ WBS-20 đã duyệt | 2.000.000 | 0 |
| Điều chỉnh chốt kỳ cho 3 giờ thực làm WBS-20 | 1.200.000 | Hoàn nhập −1.200.000 |
| Phân bổ khi đúng 3 giờ cũ được duyệt tại TS-20R | 0 | 1.200.000 |
| Chi phí khác theo EX-07 | 1.000.000 | 0 |
| **Chi phí ròng theo kỳ** | **9.000.000** | **0** |

Đây là cầu nối đối chiếu, không khẳng định SAP tự tạo điều chỉnh này. Trong hệ thống thử, thiết kế chốt kỳ phải quy định loại chứng từ, tài khoản/cost element, đối ứng, đối tượng nhận, thẩm quyền duyệt và cơ chế hoàn nhập. Không tự hạch toán vào kỳ đã khóa. Nếu chỉ làm trên bảng tính, đặt nhãn “điều chỉnh mô phỏng”, không gọi đó là bút toán SAP.

Điều chỉnh 1,2 triệu phải tham chiếu TS-20 và đúng 3 giờ đang thiếu thủ tục. Khi TS-20R được xử lý, kiểm tra sự thay thế đã hoàn tất: không còn điều chỉnh treo và cũng không thiếu phân bổ chính thức. Nếu hệ thống đã có cách ghi đủ chi phí 20 giờ tháng 6, không ghi thêm điều chỉnh này.

Tại tháng 7, một dòng phân bổ 1,2 triệu có thể vẫn xuất hiện trong chi tiết kỹ thuật. Phải đọc cùng dòng hoàn nhập −1,2 triệu để giải thích chi phí ròng bằng 0. Không diễn giải TS-20R như 3 giờ làm mới. Việc khách hoãn nghiệm thu WBS-20 không chuyển 3,6 triệu chi phí tháng 6 sang tháng 7 theo quy ước bài.

### 8.2. Đáp án Đề B

Đơn vị: triệu đồng. Mỗi hàng là một trạng thái của **cùng bản sao thử**, không phải các khoản để cộng dồn.

| Trạng thái | Thực tế | Cam kết mở | Thực tế + cam kết | Khả dụng theo mô hình đơn giản |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4,0 | 7,6 | 2,4 |
| Nhận có giá trị 1,5 | 5,1 | 2,5 | 7,6 | 2,4 |
| Đóng phần chưa thực hiện | 5,1 | 0 | 5,1 | 4,9 |

Phép kiểm:

```text
Thực tế sau nhận = 3,6 + 1,5 = 5,1
Cam kết sau nhận = 4,0 − 1,5 = 2,5
Giải phóng khi đóng phần còn lại = 2,5
Khả dụng cuối = 10 − 5,1 − 0 = 4,9
```

Nhận 1,5 triệu chuyển phần nghĩa vụ tương ứng thành thực tế, không làm tổng “thực tế + cam kết” tăng thêm 1,5 triệu trong mô hình này. Đóng 2,5 triệu chưa thực hiện giải phóng cam kết, **không đảo chi phí 1,5 triệu đã nhận**.

Nếu sau nhận vẫn thấy thực tế 5,1 và cam kết 4,0, chưa vội kết luận vượt ngân sách. Trước hết kiểm đúng dòng PO, giá trị đã được chấp nhận, lịch sử đảo nhận, thời điểm cập nhật và phạm vi báo cáo. Nếu hóa đơn cùng giá về sau làm chi phí tăng thêm 1,5 lần nữa, tìm dòng ghi trùng hoặc thiết kế tuyến nhận/hóa đơn trước khi sửa báo cáo.

## 9. Ngoại lệ thường gặp và hướng xử lý

| Dấu hiệu | Khả năng cần kiểm | Hướng xử lý có kiểm soát |
|---|---|---|
| PR và PO cùng bị cộng nguyên giá trị | Báo cáo cộng các trạng thái của cùng nhu cầu | Đối chiếu tham chiếu chuyển đổi và phần còn mở |
| Đã nhận vật tư nhưng chưa có tiêu hao dự án | Hàng đang ở tồn kho có giá trị | Truy chứng từ xuất dùng và loại stock, không tạo chi phí giả |
| SES có số nhưng chưa có thực tế | Phiếu chưa chấp nhận hoặc xử lý đích chưa xong | Kiểm trạng thái và log theo đúng tuyến |
| PO nhận một phần nhưng cam kết còn lớn | Phần chưa nhận vẫn mở, hoặc cập nhật chưa đúng | Đối chiếu lượng/giá trị còn lại; không tự đóng toàn PO |
| Bảng giờ có nhưng chi phí thiếu | Chưa release/approve/transfer hoặc transfer lỗi | Truy từng dòng và kết quả ứng dụng nhận |
| Giờ đúng, tiền sai | Sai đơn vị, giá, activity type hoặc cost center gửi | Đối chiếu dữ liệu chủ và giá thực dùng |
| Tổng dự án đúng, WBS sai | Account assignment hoặc ánh xạ nguồn sai | Sửa theo quy trình có tham chiếu, giữ dấu vết gốc |
| Chi phí cao đúng bằng một lần ghi giờ | Tuyến tự động và thủ công cùng ghi | Khoanh khóa nguồn trùng, đảo/điều chỉnh đúng chứng từ |
| Số dư WBS bằng 0 sau kỳ | Có thể đã quyết toán, không phải mất phát sinh | Xem phát sinh gộp, dòng chuyển và đối tượng nhận |
| Có chênh giữa hai kỳ | Ngày hạch toán khác ngày thực hiện hoặc xử lý chốt kỳ | Lập cầu nối kỳ; phân biệt khác kỳ với dòng thực sự thiếu |

Kết luận điều tra cần nêu **dòng nào, lệch bao nhiêu, vì sao, ở đối tượng/kỳ nào, bằng chứng nào**. “MM và PS chưa đồng bộ” không đủ cụ thể để sửa lỗi.

## 10. Tiêu chí hoàn tất

Một bộ đối chiếu đạt yêu cầu khi:

- Có ánh xạ WBS/network/activity và xác định đối tượng nhận trực tiếp.
- Từng khoản mua ngoài truy được đến đúng dòng PO, lần nhận và trạng thái dịch vụ.
- Thực tế và cam kết mở được tách riêng; phần nhận và phần còn lại không bị tính hai lần.
- Giờ nguồn, giờ chuyển và giá trị chi phí giải thích được; giá nội bộ không bị thay bằng giá bán.
- Mọi khoản chốt kỳ có tham chiếu nguồn và cách hoàn nhập/thay thế.
- Dòng đảo, dòng điều chỉnh và các đối tượng cấp dưới không bị bỏ sót hoặc cộng trùng.
- Đề A cho chi phí tháng 6 là 9 triệu, tháng 7 không tăng chi phí do TS-20R.
- Đề B cho thực tế 5,1 triệu, cam kết 0 và khả dụng 4,9 triệu sau khi đóng phần chưa thực hiện.
- Giao dịch thử của Đề B không được cộng vào dự án gốc của Đề A.
- Phân biệt rõ dữ liệu đã hạch toán trên hệ thống với kết quả mô phỏng.

**Điểm cốt lõi:** truy đến dòng nguồn trước, kiểm đối tượng và kỳ sau, rồi mới kết luận số đúng hay sai. Cam kết nói về phần còn mở; thực tế nói về giá trị đã ghi nhận. Giờ được duyệt, giờ tính phí và chi phí nhân lực có quan hệ nhưng không phải một đại lượng.

