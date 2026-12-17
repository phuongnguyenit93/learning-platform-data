# Lập biên bản xác nhận theo đối tượng và bàn giao danh sách ngoại lệ cho nhóm chuyển đổi

## 1. Mục tiêu và phạm vi

Một lượt nạp có thể kết thúc không báo lỗi nhưng vẫn đưa khoản phải thu sang sai khách hàng. Vì vậy, biên bản xác nhận không chỉ ghi “đã nạp thành công”. Biên bản phải trả lời được: đã chuyển những gì, từ ảnh nguồn nào, vào đâu, đối chiếu bằng bằng chứng nào, còn sai gì và ai chịu trách nhiệm xử lý.

Trong phạm vi SAP Functional, người kiểm tra cần nối dữ liệu chủ, chứng từ và số dư giữa các phân hệ. Xác nhận công nợ phải bao gồm đối tác, khoản mở, hạn thanh toán và tài khoản; xác nhận kho phải bao gồm lượng và giá trị; xác nhận tài sản không được chỉ nhìn vào giá trị còn lại. Mục tiêu là đủ căn cứ để người phụ trách nghiệp vụ ký phần mình sở hữu, không phải để làm đẹp tỷ lệ hoàn thành của công cụ.

Sau bài học, người học có thể:

- Lập biên bản theo từng nhóm đối tượng và từng lượt chạy.
- Phân biệt kết quả kỹ thuật với tính đúng đắn nghiệp vụ.
- Chuyển lỗi thành danh sách ngoại lệ có chủ xử lý, hạn xử lý và điều kiện đóng.
- Gắn biên bản đối chiếu vào quyết định tiếp tục, hoãn hoặc khôi phục mà không đánh đồng các loại chữ ký.

Các biểu mẫu dưới đây là **mẫu quản trị của dự án**, không phải biểu mẫu ký duyệt mặc định của SAP. Bài học dùng tình huống CD-09 trên môi trường thử có thể đặt lại; không hướng dẫn thực hiện thay đổi trên hệ thống đang vận hành.

## 2. Ba lớp hồ sơ cần tách riêng

| Lớp hồ sơ | Câu hỏi được trả lời | Nội dung chính | Không được suy ra |
|---|---|---|---|
| Nhật ký kỹ thuật | Công cụ đã làm gì với dữ liệu? | Project, đối tượng, lượt chạy, thời điểm, trạng thái, thông báo, bản ghi bị từ chối, kết quả mô phỏng và nạp | Không chứng minh rằng mọi ánh xạ đúng nghiệp vụ |
| Biên bản xác nhận nghiệp vụ | Dữ liệu đích có đúng ảnh nguồn trong phạm vi đã chốt không? | Khóa, số lượng, số tiền, tài khoản, hạn thanh toán, bằng chứng nguồn–đích, chênh lệch và chữ ký | Không tự cấp quyền mở hệ thống |
| Biên bản quyết định chuyển đổi | Có đủ điều kiện đưa hệ thống trở lại phục vụ không? | Kết quả các biên bản, ngoại lệ còn mở, thời gian, phục hồi, phân quyền, kết nối và nhân sự trực | Không thay thế việc đối chiếu chi tiết từng đối tượng |

Ứng dụng **Migrate Your Data – Migration Cockpit** hỗ trợ chọn đối tượng, xử lý ánh xạ, mô phỏng, nạp và theo dõi trạng thái. Đây là nguồn bằng chứng kỹ thuật, không phải một kết luận thay cho chủ dữ liệu. Xem [SAP Help: Migrate Your Data – Migration Cockpit](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/2f0dbe4111214bcf9b2d57eca26f0525.html).

Ở màn hình đối tượng, tài liệu SAP mô tả lịch sử sự kiện, thông báo, các bản ghi đối tượng và quan hệ trước–sau. Quan hệ phụ thuộc hiển thị chỉ bao gồm các đối tượng đã được thêm vào project; vì thế, người bàn giao vẫn phải rà phạm vi phụ thuộc theo thiết kế đã duyệt. Tên mục và khả năng sử dụng cần đối chiếu đúng phiên bản, phương án di chuyển và đối tượng của dự án. Xem [SAP Help: The Migration Object Screen](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/96a80316c2da4cb49b7903f0fabecd76.html).

**Nguyên tắc:** trạng thái công cụ được chép đúng như quan sát; trạng thái xác nhận của dự án được ghi ở cột riêng. Không đổi một lỗi nghiệp vụ thành “đạt” chỉ vì màn hình không còn thông báo đỏ.

## 3. Chốt phạm vi trước khi so sánh

### 3.1. Thông tin đầu biên bản

Mỗi biên bản cần có tối thiểu:

| Nhóm thông tin | Trường cần ghi |
|---|---|
| Nhận diện | Mã biên bản, tên dự án, công ty, nhóm đối tượng, phiên bản biểu mẫu |
| Đường chuyển dữ liệu | Triển khai mới bằng Migration Cockpit hay đối chiếu trước–sau chuyển đổi hệ thống; công cụ và nhật ký tương ứng |
| Hệ thống | Hệ thống nguồn, hệ thống đích, client/môi trường nếu áp dụng; nêu rõ môi trường thử |
| Mốc dữ liệu | Ngày giờ chốt, múi giờ, kỳ và phạm vi dữ liệu; các giao dịch bị loại trừ |
| Lượt chạy | Mã lượt, project và đối tượng kỹ thuật thực tế; phiên bản đầu vào, quy tắc chuẩn hóa và bảng ánh xạ |
| Cách đo | Báo cáo/trích xuất nguồn và đích, điều kiện lọc, tiền tệ, đơn vị, cách tính chênh lệch |
| Trách nhiệm | Người thực hiện, người kiểm tra, người ký theo nhóm đối tượng |
| Kết luận | Đạt/chưa đạt/chưa đủ bằng chứng; ngoại lệ liên quan và giới hạn của xác nhận |

Hai phương án có công cụ và nhật ký riêng. Với nhánh chuyển đổi hệ thống, dùng hồ sơ đối chiếu trước–sau và nhật ký chuyển đổi tương ứng; **không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi**.

Không dùng một mã “R2” chung cho hai lần diễn tập độc lập. Có thể đặt mã quản trị như **CD09-DT01-R2** và **CD09-DT02-R2**, trong đó DT01/DT02 phân biệt hai lần diễn tập. Đây chỉ là quy ước gợi ý, không phải mã SAP.

Trong CD-09, ảnh chốt là **20:00 ngày 30/09/2026, giờ Việt Nam**, công ty **CT09**, tiền tệ **VND**. Các bảng số tiền trong bài dùng **triệu đồng**. Nếu báo cáo SAP hiển thị đồng, phải ghi bước quy đổi: 80 triệu đồng tương ứng 80.000.000 VND. Không so một cột “80” với một cột “80.000.000” rồi kết luận chênh lệch.

### 3.2. Quy ước so sánh

Dùng thống nhất:

> **Chênh lệch = Giá trị đích − Giá trị nguồn.**

So sánh cùng phạm vi và cùng thời điểm. Với khóa nguồn được đổi sang khóa đích, phải đi qua bảng ánh xạ đã phê duyệt; không ghép chỉ bằng số tiền, tên gần giống hoặc phần đuôi mã.

Một tổng tiền bằng nhau không bù được một khóa sai. Trong CD-09, không chấp nhận lệch **khóa, số lượng hoặc số tiền trên bất kỳ khoản mở nào**. Đây là tiêu chí của bài thử, không phải một ngưỡng sai số chung do SAP quy định.

### 3.3. Sổ kiểm soát bản ghi

Phải phân biệt:

- **Khóa nghiệp vụ nguồn:** ví dụ AR-01.
- **Khóa đích kỳ vọng:** ví dụ BP-A cùng thông tin nhận diện khoản mở tương ứng.
- **Mã chứng từ/bản ghi đích thực tế:** lấy từ bằng chứng đích sau nạp, không tự đặt bằng mã nguồn.
- **Instance của công cụ:** đơn vị xử lý theo thiết kế của migration object.

Một dòng dữ liệu nguồn có thể tạo nhiều dòng chi tiết hoặc nhiều thành phần kỹ thuật. Do đó không bắt số instance kỹ thuật phải bằng số dòng nghiệp vụ nếu chưa kiểm tra cấu trúc đối tượng. Tuy nhiên, từng khóa nguồn trong CD-09 phải truy vết đến **đúng một khoản nghiệp vụ đích tương ứng**, không thiếu và không nhân đôi.

Ở cấp một đối tượng, ghi riêng số khóa dự kiến, số khóa xuất hiện đúng một lần, số bị từ chối, số thiếu, số trùng và số chưa có kết quả. Không cộng các bộ đếm khác cấp như “thông báo lỗi” với “số chứng từ” để tạo tỷ lệ hoàn thành.

## 4. Thiết kế bảng xác nhận theo đối tượng

Không lập một dòng duy nhất “Tài chính: đạt”. Dùng một bảng tổng hợp và các phụ lục chi tiết đủ để kiểm tra lại.

### 4.1. Ma trận kiểm tra

| Nhóm đối tượng | Khóa và thuộc tính phải đối chiếu | Thước đo nghiệp vụ | Bằng chứng cần nối |
|---|---|---|---|
| Đối tác phục vụ công nợ | Mã nguồn, BP đích, vai trò và trường bắt buộc trong phạm vi cấu hình | Không gộp nhầm; đủ dữ liệu chủ cho khoản mở phụ thuộc | Dữ liệu chủ nguồn, bảng ánh xạ, bản ghi BP đích, thông báo từ chối nếu có |
| Phải thu | Khách hàng/BP, khoản mở, hạn thanh toán, tài khoản, tiền tệ | Số khoản; tiền theo khoản và theo BP; tình trạng quá hạn | Danh sách khoản mở nguồn–đích, tham chiếu chứng từ và sổ cái |
| Phải trả | Nhà cung cấp/BP, khoản mở, tài khoản và tình trạng thanh toán | Số khoản và số tiền; không bị coi là đã thanh toán | Danh sách khoản mở nguồn–đích và tài khoản đối chiếu |
| Tồn kho | Đầy đủ khóa tồn kho, đơn vị tính và phạm vi tổ chức | Lượng và giá trị đồng thời | Trích xuất kho nguồn–đích, bảng lượng × đơn giá, đối chiếu tài chính liên quan |
| Tài sản | Mã tài sản đích, nguyên giá, hao mòn lũy kế | Nguyên giá; hao mòn; giá trị còn lại | Chi tiết tài sản nguồn–đích và các số dư sổ cái tương ứng |
| Tiền gửi | Khóa ngân hàng/tài khoản đã ánh xạ | Số dư theo cùng ảnh chốt | Bảng đối chiếu ngân hàng, số dư nguồn–đích và xác nhận sao kê |
| Sổ cái | Công ty, tài khoản, kỳ, phạm vi báo cáo | Nợ/Có và số dư tài khoản | Bảng cân đối thử nguồn–đích; liên kết tới công nợ, kho và tài sản |

Không tự bổ sung một tài khoản, kỳ hạch toán hay ngày đến hạn chưa có trong đề. Trong thực hành hệ thống, các trường đó phải được lấy từ dữ liệu và thiết kế đã duyệt; nếu chưa có bằng chứng thì ghi **chưa đủ bằng chứng**, không ký xác nhận thay.

### 4.2. Cấu trúc một dòng chi tiết

Một dòng đối chiếu khoản mở nên có:

| Trường | Ý nghĩa |
|---|---|
| Khóa nguồn | Nhận diện bất biến của khoản được chuyển |
| BP kỳ vọng / BP thực tế | Phát hiện sai ánh xạ dù tổng tiền không đổi |
| Tham chiếu chứng từ nguồn / chứng từ đích | Cho phép kiểm lại đúng khoản, không chỉ kiểm tổng |
| Hạn thanh toán nguồn / đích | Kiểm đúng thông tin phục vụ thu hoặc trả tiền |
| Tài khoản nguồn / đích kỳ vọng / đích thực tế | Đối chiếu qua ánh xạ tài khoản nếu có |
| Tiền tệ; tiền nguồn; tiền đích; chênh lệch | So cùng đơn vị và theo quy ước đã chốt |
| Số lần xuất hiện ở đích | Phát hiện nạp chồng |
| Kết quả; mã ngoại lệ; tham chiếu bằng chứng | Liên kết kết luận với căn cứ và việc cần làm |

Nếu tài khoản nguồn và đích khác mã theo thiết kế, đó không mặc nhiên là lỗi. Lỗi là mã đích thực tế khác mã đích được duyệt hoặc thiếu căn cứ giải thích. Tương tự, phải dùng thông tin hạn thanh toán thực tế để kiểm tra, không chỉ nhìn tổng công nợ quá hạn.

## 5. Từ phát hiện sai lệch đến danh sách ngoại lệ

### 5.1. Định nghĩa ngoại lệ đủ khả năng bàn giao

Một ngoại lệ phải mô tả được **kỳ vọng, thực tế, tác động và việc cần làm**. “Kiểm tra lại công nợ” là một lời nhắc, chưa phải một ngoại lệ có thể xử lý.

Mẫu danh sách:

| Trường bắt buộc | Cách điền |
|---|---|
| Mã ngoại lệ; lượt phát hiện | Mã duy nhất, liên kết tới mã biên bản và lượt chạy |
| Đối tượng; khóa bị ảnh hưởng | Ghi khóa nguồn, khóa đúng và khóa thực tế sai |
| Loại lỗi | Nguồn, chuẩn hóa, ánh xạ, trường bắt buộc, phụ thuộc, nạp, nghiệp vụ, thiếu bằng chứng |
| Kỳ vọng / thực tế / chênh lệch | Ghi cả số liệu và thuộc tính sai, không chỉ số tiền ròng |
| Mức ảnh hưởng | Có chặn ký hoặc chặn mở hệ thống không; lý do cụ thể |
| Bằng chứng | Báo cáo, dòng chi tiết, thông báo kỹ thuật thực tế, thời điểm |
| Chủ xử lý; người kiểm tra lại | Một đầu mối chịu trách nhiệm và một người xác nhận kết quả |
| Cách xử lý và phụ thuộc | Sửa đầu vào/ánh xạ, đặt lại hoặc đảo hợp lệ, điều kiện tải lại |
| Hạn xử lý; ước lượng | Hạn theo cửa sổ diễn tập và thời gian kiểm chứng lại |
| Trạng thái; điều kiện đóng | Chưa xử lý, đang xử lý, chờ kiểm lại, đã đóng, hoặc tạm hoãn có quyết định |
| Lịch sử | Ai cập nhật, lúc nào, thay đổi gì, bằng chứng trước và sau |

Không tự bịa mã thông báo SAP. Nếu có lỗi kỹ thuật, sao đúng mã và nội dung từ nhật ký của lượt thực tế; nếu lỗi do đối chiếu nghiệp vụ phát hiện thì ghi rõ nguồn phát hiện đó.

### 5.2. Phân loại không có nghĩa là giảm mức nghiêm trọng

- **Lỗi ánh xạ:** có thể nạp thành công nhưng sai đối tác hoặc sai tài khoản. Vẫn chặn ký khi vi phạm tiêu chí.
- **Lỗi dữ liệu bắt buộc:** đối tượng bị từ chối; cần xác định dữ liệu nào chưa vào đích và các đối tượng phụ thuộc nào còn bị chặn.
- **Thiếu bằng chứng:** chưa chứng minh được đúng, dù chưa thấy sai. Không chuyển thành “đạt” bằng suy đoán.
- **Chênh lệch do phạm vi:** báo cáo khác thời điểm, khác bộ lọc hoặc lẫn giao dịch thử. Phải sửa phép so sánh rồi mới kết luận dữ liệu sai hay đúng.
- **Hạng mục không chặn:** chỉ được phân loại như vậy nếu không vi phạm tiêu chí bắt buộc và có người có thẩm quyền chấp nhận rõ tác động.

Trong CD-09, khoản mở sai BP không được chuyển thành ngoại lệ “chấp nhận có điều kiện”. Hai chênh lệch đối ứng nhau vẫn là hai dòng sai, không được triệt tiêu trong hồ sơ.

### 5.3. Vòng đời và điều kiện đóng

1. **Ghi nhận:** khóa sai được đánh dấu, ảnh nguồn và kết quả đích được giữ lại.
2. **Phân công:** nhóm chuyển đổi nhận việc; người xử lý xác nhận hiểu dữ kiện và phụ thuộc.
3. **Sửa có kiểm soát:** tạo phiên bản ánh xạ/đầu vào mới; ghi thủ tục xử lý dữ liệu đã nạp trong môi trường thử.
4. **Chạy lại:** mã lượt mới liên kết với lượt cũ và thay đổi được duyệt.
5. **Kiểm lại độc lập:** xác nhận khóa, khoản, tiền, hạn, tài khoản và không trùng.
6. **Đóng:** người kiểm tra ghi bằng chứng kết quả mới; chủ nghiệp vụ ký lại phạm vi liên quan.

“Sửa xong bảng ánh xạ” chưa phải điều kiện đóng. “Chạy xong R2” cũng chưa đủ. Chỉ đóng khi bằng chứng đích sau sửa đáp ứng tiêu chí.

Không ghi đè R1 bằng R2. Giữ cả kết quả trước và sau, đồng thời đánh dấu rõ biên bản nào đã bị thay thế cho mục đích xác nhận hiện tại. Trạng thái kỹ thuật của một lỗi được giải quyết không xóa lịch sử sự cố.

## 6. Quy trình lập và bàn giao biên bản

### Bước 1 — Khóa bộ bằng chứng

Chốt phiên bản dữ liệu nguồn, bảng ánh xạ và báo cáo đối chiếu. Ghi thời điểm lấy báo cáo đích, bộ lọc và người xuất. Nếu dùng checksum để kiểm soát tệp, lưu giá trị thực tế; không điền một giá trị minh họa như thể đã tính.

Kho bằng chứng cần có quyền truy cập phù hợp cho người kiểm tra. Không bàn giao mật khẩu, thông tin đăng nhập hoặc dữ liệu không liên quan. Ảnh màn hình chỉ hỗ trợ nhận biết trạng thái; bảng chi tiết có khóa và điều kiện lọc mới giúp kiểm tra đầy đủ các khoản.

### Bước 2 — Lập tổng hợp rồi mở tới chi tiết

Tổng hợp theo đối tượng để tìm nơi có vấn đề; kiểm chi tiết để xác định khoản nào sai. Với CD-09, bắt buộc kiểm toàn bộ khoản mở, không dùng chọn mẫu để bỏ qua hai dòng AR.

So sánh công nợ với tài khoản đối chiếu và sổ cái. Nếu các khoản mở đã tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng tương ứng. Tài sản phải đối chiếu riêng nguyên giá và hao mòn, không cộng thêm giá trị còn lại vào sổ cái.

### Bước 3 — Gắn ngoại lệ và kết luận từng phần

Mỗi đối tượng chỉ có kết luận trong phạm vi bằng chứng của mình. Một đối tượng kho đạt không khiến công nợ đạt; sổ cái cân không khiến ánh xạ BP đúng.

Trạng thái quản trị có thể dùng:

- **Đạt:** mọi tiêu chí bắt buộc đã có bằng chứng và không còn lỗi chặn.
- **Chưa đạt:** đã xác định vi phạm tiêu chí.
- **Chưa đủ bằng chứng:** thiếu dữ liệu để kết luận.
- **Không áp dụng:** nằm ngoài phạm vi đã duyệt, kèm lý do.

Đây là trạng thái biên bản của dự án, không phải danh sách trạng thái chuẩn của Migration Cockpit.

### Bước 4 — Bàn giao để bên nhận tiếp tục được ngay

Gói bàn giao gồm: biên bản tổng hợp, phụ lục chi tiết theo đối tượng, danh sách ngoại lệ, đầu vào và ánh xạ theo phiên bản, nhật ký kỹ thuật, kế hoạch xử lý/chạy lại và ma trận người chịu trách nhiệm.

Người nhận phải xác nhận được ba việc: mở được bằng chứng, hiểu ngoại lệ nào chặn bước nào và biết điều kiện nào cho phép chuyển bước. Ghi người nhận và thời điểm nhận; việc đã gửi một đường dẫn không tự chứng minh bàn giao hoàn tất.

### Bước 5 — Chuyển kết quả tới đúng người ký

| Vai trò trong CD-09 | Phần xác nhận |
|---|---|
| Người thực hiện | Đúng bộ đầu vào, phiên bản, thao tác và mã lượt đã ghi |
| Người kiểm tra | Tái kiểm phép so sánh, phát hiện và đóng ngoại lệ bằng bằng chứng |
| Trưởng tài chính | Công nợ và sổ cái, cùng đối chiếu tài chính thuộc phạm vi bàn giao |
| Trưởng kho | Số lượng và giá trị tồn kho |
| Trưởng vận hành | Thời gian còn lại và khả năng phục hồi |
| Ban chỉ đạo | Quyết định cuối về tiếp tục, hoãn và khôi phục |

Biên bản cần ghi họ tên/chức danh thực tế, thời điểm, phạm vi ký và phiên bản được ký. Trong bài thực hành, chỉ ghi vai trò hoặc ô chờ ký, không giả chữ ký hay khẳng định đã có phê duyệt thực tế.

## 7. Bài thực hành CD-09: lập hồ sơ để quyết định được

### 7.1. Đề bài

Công ty CT09 chốt ảnh nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Số tiền dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Nội dung nguồn cần xác nhận |
|---|---|---|
| AR-01 | BP-A | Phải thu 80; khách A-09; hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu 50; khách B-09; hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả 70; chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | 100 chiếc × 600.000 đồng = 60 triệu đồng |
| FA-01 | TS-01 | Nguyên giá 120; hao mòn lũy kế 30; giá trị còn lại 90 |
| BK-01 | NH-01 | Tiền gửi 40; số dư đã đối chiếu sao kê |

Bảng cân đối thử nguồn: bên Nợ gồm phải thu 130, tồn kho 60, nguyên giá 120 và tiền 40; bên Có gồm hao mòn 30, phải trả 70 và vốn 250. Tổng mỗi bên là 350.

Lượt R1 có lỗi chuẩn hóa: hai mã A-09 và B-09 cùng bị rút thành khóa 09. Bảng ánh xạ sửa tay tiếp tục ghép **AR-01 → BP-B**, **AR-02 → BP-A**. Vẫn có hai khoản phải thu, tổng 130 và sổ cái cân.

Các dữ kiện bàn giao thêm:

- Giữ nhật ký R1. Sau khi sửa ánh xạ, phải đặt lại hoặc đảo hợp lệ trong môi trường thử trước R2; không nạp chồng.
- Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho mỗi khóa nguồn.
- Trong một nhánh thử riêng, bỏ một trường bắt buộc của BP-B để kiểm tra từ chối và thứ tự tải lại.
- Trên bản sao sau R2, thử thu 20 cho AR-01. Giao dịch này không thuộc ảnh số dư chốt.
- Lúc 22:10, dự kiến sửa và chạy R2 mất 40 phút, kiểm lại 20 phút. Hạn phục vụ là 00:00 ngày 01/10. Khôi phục cần 45 phút, xác minh 15 phút và dự phòng 15 phút.
- Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35.
- OFF-09 phát sinh ngoại tuyến lúc 21:55; chỉ nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch.

**Yêu cầu nộp:**

1. Một dòng kết luận tổng hợp R1 cho công nợ và hai dòng chi tiết chỉ rõ BP sai.
2. Danh sách ngoại lệ đủ để nhóm chuyển đổi sửa và bàn giao R2.
3. Điều kiện đóng lỗi sau R2 và kết quả kỳ vọng của thử thu tiền.
4. Kết luận hồ sơ quyết định cho lần diễn tập đầu và các điều kiện cần ở lần sau.
5. Cách theo dõi OFF-09 mà không làm thay đổi ảnh chốt.

Chưa có kết quả đích của AP-01, ST-01, FA-01 và BK-01 trong đề. Không được tự ghi các nhóm này “đạt”; hãy nêu số chuẩn nguồn và bằng chứng đích cần bổ sung.

## 8. Phần tự đối chiếu

### 8.1. R1 phải bị từ chối xác nhận công nợ

| Khóa | BP đúng | BP thực tế R1 | Tiền khoản | Sai lệch phải ghi |
|---|---|---|---:|---|
| AR-01 | BP-A | BP-B | 80 | Sai đối tác; khoản quá hạn hạn 25/09 nằm ở sai khách hàng |
| AR-02 | BP-B | BP-A | 50 | Sai đối tác; khoản chưa đến hạn 12/10 nằm ở sai khách hàng |

Đối chiếu tổng theo BP:

| BP | Nguồn | Đích R1 | Đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng phải thu | 130 | 130 | 0 |

Mức -30/+30 là chênh lệch **tổng theo BP**, không phải số tiền bị thay đổi của AR-01 hay AR-02. Hai khoản bị hoán đổi đối tác, không phải khoản 80 bị sửa thành 50 trong chính chứng từ đó.

Dòng tổng hợp đúng:

> R1: chưa đạt xác nhận phải thu. Hai khoản mở có tổng 130 nhưng cả AR-01 và AR-02 sai BP; chênh lệch theo BP-A là -30, BP-B là +30. Sổ cái cân không đủ căn cứ ký. Chuyển hai dòng chi tiết và lỗi chuẩn hóa/ánh xạ tới nhóm chuyển đổi; giữ nguyên bằng chứng R1.

### 8.2. Mẫu danh sách ngoại lệ R1

Các mã dưới đây là mã quản trị minh họa của bài học.

| Mã | Phát hiện và tác động | Chủ xử lý / kiểm lại | Hành động, điều kiện đóng |
|---|---|---|---|
| EX-AR-01 | AR-01 sai BP-B thay vì BP-A; sai chủ khoản quá hạn | Nhóm dữ liệu/ánh xạ; tài chính kiểm lại | Sửa ánh xạ theo khóa nguồn; sau xử lý dữ liệu R1 và chạy R2, AR-01 chỉ xuất hiện một lần ở BP-A, tiền 80, hạn 25/09, tài khoản đúng theo thiết kế |
| EX-AR-02 | AR-02 sai BP-A thay vì BP-B; sai chủ khoản chưa đến hạn | Nhóm dữ liệu/ánh xạ; tài chính kiểm lại | AR-02 chỉ xuất hiện một lần ở BP-B, tiền 50, hạn 12/10, tài khoản đúng theo thiết kế |
| EX-KEY-01 | A-09/B-09 bị gộp thành 09; nguyên nhân chung của hai dòng sai | Nhóm chuẩn hóa; người kiểm tra độc lập | Giữ phân biệt khóa, kiểm ánh xạ một–một trong phạm vi hai mã; lưu phiên bản cũ/mới và liên kết tới hai ngoại lệ AR |

Cả ba ngoại lệ đều phải có tham chiếu bằng chứng, người thực hiện, người kiểm tra, thời điểm và hạn theo cửa sổ đã được duyệt. Không tự đóng EX-KEY-01 chỉ vì nhìn bảng ánh xạ đã hợp lý: phải kiểm kết quả R2.

Với nhánh bỏ trường bắt buộc của BP-B, tạo ngoại lệ kiểm thử riêng. Ghi trường thực tế bị bỏ, thông báo từ chối, trạng thái dữ liệu chủ và khoản phụ thuộc. Bổ sung dữ liệu chủ hợp lệ, xử lý BP-B theo trình tự của đối tượng rồi mới xử lý khoản mở phụ thuộc. Kiểm lại AR-02 và số lần xuất hiện; không giả định rằng một lần chạy lại tự động giải quyết mọi phụ thuộc. Không cộng kết quả nhánh thử lỗi này vào biên bản R2 sạch.

### 8.3. Bằng chứng cần có sau R2

Để đóng lỗi AR, cần đồng thời có:

- Ánh xạ đúng: AR-01 → BP-A, AR-02 → BP-B; hai mã A-09/B-09 không còn bị gộp sai.
- Bằng chứng đặt lại hoặc đảo hợp lệ đã loại ảnh hưởng của lần nạp sai trong môi trường thử.
- AR-01 chỉ một khoản 80 tại BP-A; AR-02 chỉ một khoản 50 tại BP-B; tổng 130.
- Đối chiếu chứng từ, hạn thanh toán và tài khoản theo từng khoản, không chỉ tổng BP.
- Kiểm tra tính lặp lại không tạo thêm khoản cho cùng khóa nguồn; lưu kết quả kiểm tra trùng.
- Chênh lệch theo BP bằng 0; không còn sai khóa, số lượng hay tiền trên khoản mở.
- Người kiểm tra ghi nhận và trưởng tài chính ký đúng phiên bản biên bản.

Với các nhóm khác, bảng chuẩn chờ so sánh gồm: AP 70 chưa thanh toán; tồn kho 100 chiếc và 60; tài sản nguyên giá 120, hao mòn 30, còn lại 90; tiền gửi 40. Chỉ đánh dấu đạt sau khi có báo cáo đích tương ứng.

Kiểm tổng nguồn:

- Nợ: 130 + 60 + 120 + 40 = **350**.
- Có: 30 + 70 + 250 = **350**.
- Tài sản ròng: 120 − 30 = **90**, không ghi thêm 90 vào sổ cái.
- Nếu khoản mở đã tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng 130 hoặc 70 tương ứng.

Thử thu tiền trên **bản sao sau R2** có kỳ vọng: BP-A còn 60, BP-B còn 50, tổng phải thu còn 110 và tiền gửi từ 40 lên 60. Đây là bằng chứng dữ liệu dùng được trong quy trình thu tiền, **không phải** số dư dùng để ký ảnh chốt 20:00. Phải nhận diện và tách giao dịch thử khỏi phụ lục số dư chốt.

### 8.4. Hồ sơ quyết định không chỉ chứa kết quả dữ liệu

Mốc quyết định cuối:

> 00:00 − (45 phút khôi phục + 15 phút xác minh + 15 phút dự phòng) = **22:45 ngày 30/09**.

Tại 22:10, sửa và chạy lại 40 phút cộng kiểm chứng 20 phút dẫn tới xác nhận R2 lúc **23:10**. Mốc này vượt 22:45. Vì chủ nghiệp vụ không ký R1 và vận hành báo không đủ cửa sổ dự phòng, biên bản phải ghi **hoãn và bắt đầu khôi phục trước hoặc tại 22:45**, không chờ 23:10 mới quyết định.

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch xong trước 22:35 là một điều kiện thuận lợi, **chưa tự động là phê duyệt**. Chỉ chuyển đề nghị phê duyệt khi đã xác nhận số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực; ban chỉ đạo ký quyết định cuối. Không lấy kết quả lần diễn tập sau để sửa lịch sử quyết định của lần đầu.

### 8.5. OFF-09 là hạng mục theo dõi sau mở lại

Không cộng OFF-09, phát sinh 21:55, vào ảnh chốt 20:00. Lập mục theo dõi riêng với mã đơn, thời điểm phát sinh, người giữ chứng từ, hệ thống được chọn sau quyết định và trạng thái nhập.

Sau khi hệ thống được chọn mở giao dịch:

1. Kiểm tra OFF-09 đã được ghi nhận hay chưa.
2. Nếu chưa, nhập theo quy trình được phép; nếu đã có, đối chiếu tham chiếu thay vì nhập lại.
3. Ghi chứng từ đích, người nhập, thời điểm và người kiểm tra; xác nhận đúng một lần.
4. Theo dõi tác vụ nền, giao diện và số dư sau mở lại trong hồ sơ vận hành riêng.

Không giả định OFF-09 làm thay đổi phải thu, tồn kho hoặc tiền bao nhiêu vì đề không cung cấp giá trị và nội dung hạch toán của đơn.

## 9. Mẫu kết luận và kiểm tra trước khi ký

### Mẫu kết luận theo đối tượng

> **Biên bản:** [mã] — **Lượt:** [mã đầy đủ]  
> **Đối tượng/phạm vi:** [nhóm, công ty, kỳ, khóa]  
> **Ảnh nguồn:** [thời điểm, múi giờ, phiên bản]  
> **Bằng chứng đích:** [báo cáo, thời điểm, bộ lọc, tham chiếu]  
> **Kết quả kỹ thuật:** [trạng thái quan sát và nhật ký]  
> **Kết quả nghiệp vụ:** [đạt/chưa đạt/chưa đủ bằng chứng; chỉ tiêu và chênh lệch]  
> **Ngoại lệ:** [mã, tác động, chủ xử lý, hạn, điều kiện đóng]  
> **Giới hạn:** [giao dịch thử, nhánh độc lập, nội dung chưa kiểm]  
> **Người thực hiện / kiểm tra / phê duyệt:** [vai trò, tên, thời điểm, phiên bản]  
> **Quan hệ hồ sơ:** [biên bản cũ được thay thế; quyết định liên quan]

Trước khi ký, kiểm tra:

- [ ] Đúng nguồn, đích, lượt, thời điểm, tiền tệ và đơn vị.
- [ ] Khóa nguồn nối được tới đúng đối tượng/chứng từ đích thực tế.
- [ ] Khoản mở được kiểm theo đối tác, chứng từ, hạn và tài khoản.
- [ ] Không dùng tổng tiền bằng nhau để bỏ qua khóa sai, khoản thiếu hoặc trùng.
- [ ] Kho xác nhận cả lượng lẫn giá trị; tài sản tách nguyên giá và hao mòn.
- [ ] Không ghi đôi số dư công nợ hoặc cộng thêm giá trị tài sản ròng.
- [ ] R1, R2 và các nhánh thử có bằng chứng riêng, không ghi đè hoặc cộng dồn.
- [ ] Ngoại lệ có chủ xử lý, thời hạn, phụ thuộc và điều kiện đóng có thể kiểm chứng.
- [ ] Bên nhận mở được hồ sơ và xác nhận đã nhận.
- [ ] Chữ ký nghiệp vụ tách khỏi quyết định của ban chỉ đạo.
- [ ] Cửa sổ khôi phục còn hiệu lực; không trì hoãn quyết định để chờ một lượt chạy.
- [ ] OFF-09 và giao dịch thử không lẫn vào số dư lúc chốt.

**Điểm cốt lõi:** một biên bản tốt cho phép người khác tái kiểm kết luận và tiếp tục xử lý ngoại lệ mà không phải hỏi lại “đã chạy gì, sai ở đâu, ai làm tiếp”. Xác nhận đúng đối tượng, đúng phạm vi và đúng thời điểm quan trọng hơn một tỷ lệ thành công đẹp trên màn hình.

