# Chốt giao dịch, freeze dữ liệu chủ và kiểm soát thay đổi nguồn

## 1. Mục tiêu và phạm vi

Cutover là giai đoạn chuyển từ hệ thống nguồn sang ERP đích theo một kế hoạch có mốc thời gian, người chịu trách nhiệm, điều kiện quyết định và bằng chứng kiểm chứng. Trong giai đoạn này, dữ liệu có thể tiếp tục thay đổi trong khi đội dự án đang trích xuất, chuẩn hóa, nạp và đối chiếu. Nếu không kiểm soát được ranh giới thời gian và thay đổi, dữ liệu đích có thể không còn phản ánh cùng một thời điểm với dữ liệu nguồn.

Chốt giao dịch, đóng băng dữ liệu chủ và kiểm soát thay đổi nguồn nhằm bảo đảm:

- Mỗi giao dịch được ghi nhận đúng một lần trên hệ thống được chọn.
- Dữ liệu chủ, khóa định danh và bảng ánh xạ không thay đổi âm thầm sau khi đã được xác nhận.
- Ảnh chốt dữ liệu có thời điểm rõ ràng, có thể truy xuất và đối chiếu.
- Các giao dịch đang xử lý, giao dịch đến muộn và giao dịch ngoại tuyến có nơi tiếp nhận được chỉ định.
- Mọi thay đổi sau khi freeze đều có yêu cầu, người phê duyệt, bằng chứng và cách xử lý trên ERP đích.
- Đội dự án có thể quyết định tiếp tục, hoãn hoặc quay lui dựa trên thời gian còn lại và khả năng phục hồi thực tế.

Đối với dịch vụ ERP_IMPLEMENTATION, đây là hoạt động phối hợp giữa quản trị dự án, chủ sở hữu quy trình, tài chính, kho, đội dữ liệu, đội tích hợp, quản trị hệ thống và vận hành. Freeze không chỉ là thao tác kỹ thuật khóa màn hình. Nó là một thỏa thuận vận hành về thời điểm nào dữ liệu được xem là chốt, ai có quyền thay đổi, thay đổi nào được chấp nhận và cách chứng minh dữ liệu đã được xử lý đúng.

## 2. Phân biệt các loại mốc và trạng thái freeze

Cần định nghĩa riêng từng loại kiểm soát vì chúng tác động đến những đối tượng khác nhau.

| Khái niệm | Đối tượng | Mục đích | Ví dụ kiểm soát |
|---|---|---|---|
| Chốt giao dịch (transaction cut-off) | Đơn hàng, hóa đơn, phiếu kho, thu/chi, bút toán và nghiệp vụ đang phát sinh | Xác định giao dịch nào thuộc số liệu nguồn tại thời điểm chốt | Dừng nhập mới, xác nhận giao dịch đã ghi sổ, xử lý hàng đợi |
| Đóng băng dữ liệu chủ (master data freeze) | Đối tác, vật tư, tài khoản, kho, vị trí, đơn vị tính, tài sản, điều khoản thanh toán và khóa ánh xạ | Ngăn thay đổi định danh hoặc thuộc tính làm sai kết quả di chuyển | Khóa tạo/sửa/xóa, quản lý yêu cầu ngoại lệ |
| Đóng băng cấu hình | Quy tắc hạch toán, luồng phê duyệt, phân quyền, thuế, đơn vị và tham số tích hợp | Giữ môi trường ổn định trong quá trình kiểm thử cuối và chuyển đổi | Chỉ cho phép thay đổi có phê duyệt và có kế hoạch triển khai |
| Dừng giao diện và tác vụ nền | API, EDI, tác vụ đồng bộ, xử lý hàng loạt, lịch chạy | Ngăn dữ liệu mới đi vào nguồn hoặc đích ngoài kiểm soát | Dừng lịch, làm rỗng hàng đợi, ghi nhận lỗi còn tồn |
| Chuyển nguồn sang chỉ đọc | Hệ thống nguồn sau khi chốt | Bảo toàn ảnh chốt và tránh phát sinh giao dịch ngoài kế hoạch | Thu hồi quyền ghi, giữ quyền tra cứu và truy vết |

Một kế hoạch cutover phải nêu rõ thời điểm bắt đầu freeze, thời điểm chốt dữ liệu, thời điểm bắt đầu trích xuất, thời điểm mở giao dịch trên hệ thống được chọn và điều kiện kết thúc chế độ chỉ đọc. Các mốc này có thể khác nhau. Ví dụ, có thể khóa tạo/sửa dữ liệu chủ trước giờ chốt giao dịch để hoàn tất kiểm tra khóa ánh xạ; sau đó mới dừng giao dịch và chụp số dư.

Không dùng từ “đã freeze” nếu mới chỉ gửi thông báo. Cần có bằng chứng rằng quyền ghi đã được kiểm soát, giao diện đã dừng hoặc được giám sát, tác vụ nền đã xử lý xong và chủ sở hữu dữ liệu đã xác nhận trạng thái.

## 3. Thiết lập ranh giới thời gian và nguồn dữ liệu chuẩn

### 3.1. Định nghĩa thời điểm chốt

Một mốc chốt phải có đủ ngày, giờ, múi giờ, hệ thống nguồn, phạm vi nghiệp vụ và quy tắc xử lý giao dịch đang dở. Ví dụ:

- Thời điểm chốt nguồn: 20:00 ngày 30/09/2026.
- Múi giờ: giờ Việt Nam.
- Đơn vị tiền tệ: VND.
- Công ty: CT09.
- Phạm vi: các đối tượng, số dư và khoản mở được phê duyệt trong kế hoạch chuyển đổi.
- Hệ thống đích của diễn tập: môi trường thử có thể đặt lại.

Không ghi chung chung “chốt cuối ngày 30/09”. Một giao dịch phát sinh lúc 19:59, một giao dịch được nhập lúc 20:01 nhưng có ngày chứng từ 30/09, và một giao dịch ngoại tuyến phát sinh sau 20:00 có thể được xử lý khác nhau. Kế hoạch cần quy định dựa trên thời điểm ghi nhận, thời điểm hiệu lực, trạng thái ghi sổ và quy tắc nghiệp vụ nào.

Nên phân biệt tối thiểu:

- **Thời điểm phát sinh:** lúc sự kiện kinh doanh xảy ra.
- **Thời điểm nhập:** lúc người dùng hoặc giao diện gửi dữ liệu.
- **Thời điểm ghi nhận:** lúc hệ thống xác nhận giao dịch hợp lệ.
- **Ngày hiệu lực/ngày nghiệp vụ:** ngày dùng cho báo cáo hoặc hạch toán.

Nếu có chênh lệch giữa các thời điểm, phải xác định quy tắc phân loại trước khi freeze. Không tự thay đổi ngày chứng từ để đưa giao dịch vào ảnh chốt.

### 3.2. Chỉ định một nguồn dữ liệu chuẩn cho từng phạm vi

Với mỗi loại dữ liệu, xác định hệ thống nào là nguồn chuẩn tại thời điểm chốt. Không mặc định tất cả dữ liệu đều nằm trong cùng một ứng dụng: dữ liệu ngân hàng có thể được đối chiếu với sao kê, dữ liệu nhân sự có thể đến từ hệ thống nhân sự, còn số dư kế toán có thể được xác nhận bằng sổ cái.

Bảng phạm vi nên ghi:

| Trường cần xác định | Nội dung |
|---|---|
| Đối tượng | Ví dụ: khách hàng, nhà cung cấp, vật tư, tài sản, khoản phải thu |
| Hệ thống nguồn chuẩn | Ứng dụng hoặc phân hệ được chủ sở hữu dữ liệu xác nhận |
| Chủ sở hữu nghiệp vụ | Người có quyền xác nhận tính đúng của dữ liệu |
| Người trích xuất | Người thực hiện tạo ảnh chốt |
| Thời điểm chốt | Ngày, giờ, múi giờ và quy tắc cut-off |
| Phạm vi dữ liệu | Công ty, chi nhánh, kho, loại chứng từ, trạng thái |
| Hệ thống đích | Môi trường và phương án chuyển đổi được chọn |
| Bằng chứng | Báo cáo, tệp trích xuất, mã lượt chạy, tổng kiểm soát và xác nhận |

Nếu có hai phương án chuyển đổi, mỗi phương án phải có công cụ, cấu hình, mã lượt chạy và nhật ký riêng. Không trộn kết quả của hai phương án thành một lượt chạy hoặc dùng lại công cụ nạp dữ liệu theo cách không được thiết kế cho hệ thống đã chuyển đổi.

## 4. Đóng băng dữ liệu chủ

Dữ liệu chủ tạo nền tảng cho giao dịch. Một thay đổi nhỏ ở mã đối tác, tài khoản đối chiếu, đơn vị tính hoặc vị trí kho có thể làm giao dịch được gán sai dù tổng số lượng và giá trị vẫn cân.

### 4.1. Xác định đối tượng và trường cần freeze

Tùy phạm vi ERP, danh mục cần kiểm soát có thể gồm:

- Khách hàng, nhà cung cấp và đối tác kinh doanh.
- Vật tư, sản phẩm, dịch vụ và đơn vị tính.
- Công ty, chi nhánh, nhà máy, kho, vị trí lưu trữ.
- Tài khoản kế toán, trung tâm chi phí và đối tượng hạch toán.
- Tài sản cố định, nhóm tài sản, nguyên giá và hao mòn.
- Điều khoản thanh toán, phương thức thanh toán, ngân hàng và thông tin thuế.
- Bảng ánh xạ mã nguồn sang mã đích, khóa hợp nhất và quy tắc chuẩn hóa.

Với từng đối tượng, cần chỉ rõ trường nào bị khóa. Ví dụ, đối với đối tác, các trường rủi ro cao gồm mã định danh, tên pháp lý, mã số thuế, tài khoản đối chiếu, điều khoản thanh toán, trạng thái hoạt động và quan hệ công ty. Với vật tư, cần kiểm soát mã, đơn vị tính cơ sở, quy đổi đơn vị, nhóm định giá và trạng thái sử dụng. Với kho, cần kiểm soát cấu trúc kho và vị trí.

Không chỉ khóa thao tác tạo mới. Sửa, gộp, tách, đổi mã, ngừng hiệu lực và thay đổi quan hệ giữa các đối tượng cũng có thể ảnh hưởng đến bảng ánh xạ.

### 4.2. Bảo toàn khóa định danh và bảng ánh xạ

Khóa nguồn phải giữ được khả năng phân biệt từng đối tượng. Không rút gọn khóa theo cách làm mất tính duy nhất. Nếu hai mã khác nhau cùng bị chuẩn hóa thành một giá trị, hệ thống có thể nạp đủ số dòng và vẫn cân tổng nhưng gán sai đối tượng.

Bảng ánh xạ nên có ít nhất:

| Trường | Ý nghĩa |
|---|---|
| Source key | Khóa nguyên gốc của đối tượng |
| Target key | Khóa đích được phê duyệt |
| Object type | Loại đối tượng |
| Company/organizational scope | Phạm vi công ty hoặc đơn vị |
| Mapping rule/version | Phiên bản quy tắc ánh xạ |
| Effective date | Ngày hiệu lực |
| Validation status | Trạng thái kiểm tra |
| Prepared by / reviewed by | Người lập và người kiểm tra |
| Change reference | Mã yêu cầu thay đổi nếu có |

Các kiểm tra tối thiểu trước freeze:

1. Khóa nguồn không rỗng và duy nhất trong phạm vi được quy định.
2. Khóa đích tồn tại, đúng loại đối tượng và đúng đơn vị.
3. Quan hệ một-một, một-nhiều hoặc nhiều-một phải được cho phép rõ ràng; không tự suy diễn.
4. Quy tắc chuẩn hóa không làm hai khóa độc lập trở thành cùng một khóa.
5. Bảng ánh xạ có phiên bản, người kiểm tra và thời điểm phê duyệt.
6. Các thay đổi sau phê duyệt được ghi vào sổ thay đổi, không sửa trực tiếp bản đã ký.

Ví dụ, mã khách hàng A-09 và B-09 phải được giữ riêng. Nếu bỏ tiền tố và chỉ còn 09, hai khách hàng có thể va chạm khóa. Khi đó, việc ghép khoản phải thu vào sai đối tác là rủi ro thực tế, dù tổng số khoản và tổng tiền không thay đổi.

### 4.3. Quy trình freeze dữ liệu chủ

Một quy trình phù hợp gồm:

1. **Lập danh sách:** trích xuất các đối tượng trong phạm vi và xác định chủ sở hữu.
2. **Làm sạch trước freeze:** xử lý mã trùng, thiếu trường, dữ liệu không còn hiệu lực và quan hệ sai.
3. **Chốt phiên bản:** lưu bản dữ liệu chủ, bảng ánh xạ và quy tắc chuẩn hóa đã phê duyệt.
4. **Khóa quyền ghi:** hạn chế tạo, sửa, xóa, gộp và đổi mã trong cửa sổ cutover.
5. **Kiểm soát ngoại lệ:** yêu cầu thay đổi phải có lý do, người phê duyệt và đánh giá tác động đến dữ liệu đã trích xuất.
6. **Ghi nhận delta:** nếu thay đổi được phép sau ảnh chốt, ghi rõ đối tượng, phiên bản trước/sau và cách cập nhật sang đích.
7. **Đối chiếu cuối:** xác nhận không có thay đổi chưa được xử lý trước khi ký.

Freeze dữ liệu chủ không có nghĩa là dữ liệu không bao giờ được sửa. Nó có nghĩa là mọi sửa đổi trong thời gian nhạy cảm đều đi qua một luồng kiểm soát, có thể truy vết và có cách đồng bộ nhất quán.

## 5. Chốt giao dịch và xử lý giao dịch đang dở

### 5.1. Lập danh sách giao dịch theo trạng thái

Trước giờ cut-off, phân loại giao dịch theo trạng thái thay vì chỉ lấy tất cả bản ghi trong ngày.

| Trạng thái | Cách xử lý cần quy định |
|---|---|
| Đã ghi sổ/đã xác nhận | Đưa vào ảnh chốt theo phạm vi và ngày nghiệp vụ |
| Đã tạo nhưng chưa gửi duyệt | Hoàn tất trước cut-off, hủy theo quy trình hoặc chuyển thành ngoại lệ có chủ sở hữu |
| Đang chờ phê duyệt | Xác định có được phép chuyển trạng thái hay phải giữ lại để xử lý sau |
| Đang xử lý tại giao diện/tác vụ nền | Dừng nhận mới, chờ xử lý xong hoặc cách ly có mã giao dịch |
| Giao dịch lỗi/chưa đồng bộ | Đối chiếu trạng thái ở cả hai đầu, tránh gửi lại gây trùng |
| Giao dịch ngoại tuyến/đến muộn | Ghi vào sổ ngoại lệ và chỉ nhập một lần trên hệ thống được chọn |
| Giao dịch đã hủy/đảo | Giữ liên kết giữa chứng từ gốc và chứng từ đảo, không tính như giao dịch còn hiệu lực |

Cần có chủ sở hữu cho từng nhóm. Nếu một giao dịch chưa rõ đã được ghi nhận hay chưa, không gửi lại một cách tùy tiện. Trước hết phải kiểm tra mã giao dịch, nhật ký giao diện và trạng thái ở cả nguồn lẫn đích.

### 5.2. Trình tự dừng giao dịch

Tùy kiến trúc, runbook thường thực hiện theo trình tự:

1. Thông báo thời điểm cut-off và phạm vi bị dừng.
2. Dừng tạo giao dịch mới hoặc chuyển người dùng sang chế độ chỉ đọc.
3. Dừng lịch chạy tác vụ nền và các luồng nhập tự động theo kế hoạch.
4. Dừng hoặc khóa giao diện tích hợp sau khi xác định các bản tin đang xử lý.
5. Chờ hàng đợi được xử lý hết hoặc cách ly bản tin chưa hoàn tất.
6. Ghi nhận số lượng bản tin thành công, thất bại, chờ xử lý và bị từ chối.
7. Xác nhận không còn giao dịch đang ghi dở.
8. Trích xuất số dư, khoản mở và dữ liệu chủ tại thời điểm đã thống nhất.
9. Chụp bản sao lưu/điểm phục hồi và xác nhận khả năng khôi phục.
10. Thu hồi quyền ghi trên hệ thống nguồn theo quyết định cutover.

Thứ tự dừng giao diện và tác vụ phải phù hợp với kiến trúc thực tế. Ví dụ, cần ngừng nguồn phát sinh trước, sau đó xử lý hết hàng đợi, rồi mới dừng đầu nhận. Nếu dừng đầu nhận quá sớm, bản tin có thể bị giữ lại hoặc gửi lại sau đó và tạo giao dịch trùng.

### 5.3. Xử lý đơn ngoại tuyến và giao dịch đến muộn

Mọi giao dịch phát sinh sau thời điểm chốt phải được phân loại riêng. Sổ ngoại lệ nên có:

- Mã giao dịch và loại nghiệp vụ.
- Thời điểm phát sinh, thời điểm nhập và ngày nghiệp vụ.
- Người yêu cầu và đơn vị phát sinh.
- Giá trị, số lượng và chứng từ liên quan.
- Hệ thống được chọn để ghi nhận sau khi mở giao dịch.
- Người xác nhận giao dịch chưa được ghi ở hệ thống còn lại.
- Thời điểm nhập và mã chứng từ đích.

Quy tắc quan trọng là **một giao dịch chỉ được nhập một lần trên hệ thống được chọn**. Nếu dự án quyết định tiếp tục go-live, giao dịch được nhập trên ERP đích sau khi mở. Nếu dự án quay lui, giao dịch được nhập trên hệ thống nguồn sau khi phục hồi và mở lại. Không nhập ở cả hai hệ thống để “cho chắc”.

Không cộng giao dịch phát sinh sau cut-off vào ảnh số dư tại thời điểm cut-off. Nếu cần báo cáo giao dịch sau chốt, trình bày riêng bằng danh sách ngoại lệ hoặc báo cáo phát sinh sau mốc chốt.

## 6. Kiểm soát thay đổi dữ liệu nguồn trong cửa sổ cutover

### 6.1. Những thay đổi phải được kiểm soát

Các thay đổi sau thời điểm phê duyệt dữ liệu nguồn đều cần được xem xét:

- Tạo, sửa, xóa, gộp hoặc ngừng hiệu lực dữ liệu chủ.
- Thay đổi khóa, bảng ánh xạ hoặc quy tắc chuẩn hóa.
- Thay đổi số dư, khoản mở, số lượng tồn hoặc trạng thái chứng từ.
- Thay đổi tài khoản đối chiếu, điều khoản thanh toán, đơn vị tính hoặc cấu trúc kho.
- Thay đổi tham số giao diện, lịch tác vụ và quy tắc chuyển đổi.
- Ghi nhận giao dịch ngoại tuyến hoặc điều chỉnh thủ công sau cut-off.

Thay đổi được thực hiện trước freeze có thể nằm trong ảnh chốt nếu được xác nhận. Thay đổi sau freeze phải được phân loại là ngoại lệ, delta được phê duyệt, hoặc thay đổi không được chấp nhận trong cửa sổ cutover.

### 6.2. Phiếu yêu cầu thay đổi

Mỗi thay đổi nên được ghi nhận bằng một phiếu có các trường:

| Trường | Nội dung cần ghi |
|---|---|
| Change ID | Mã yêu cầu duy nhất |
| Requester / owner | Người yêu cầu và chủ sở hữu nghiệp vụ |
| Source object/key | Đối tượng và khóa nguồn bị ảnh hưởng |
| Before / after | Giá trị trước và sau thay đổi |
| Reason | Lý do nghiệp vụ |
| Time requested / effective | Thời điểm yêu cầu và thời điểm có hiệu lực |
| Impact assessment | Ảnh hưởng đến trích xuất, ánh xạ, số dư, giao diện, kiểm thử và đối chiếu |
| Decision | Chấp thuận, từ chối hoặc hoãn |
| Approver | Người phê duyệt theo thẩm quyền |
| Target handling | Cách cập nhật trên hệ thống đích |
| Evidence | Nhật ký, chứng từ, ảnh chụp hoặc kết quả kiểm thử |
| Reconciliation | Kết quả đối chiếu sau thay đổi |

Phiếu thay đổi phải liên kết với phiên bản dữ liệu và mã lượt chạy liên quan. Nếu thay đổi một khóa đối tác đã được dùng để ánh xạ khoản phải thu, cần xác định tất cả khoản mở bị tác động, không chỉ cập nhật hồ sơ đối tác.

### 6.3. Phân loại và ra quyết định

Có thể chia thay đổi thành ba nhóm:

- **Thay đổi trước freeze:** được đưa vào phiên bản chốt sau khi chủ sở hữu xác nhận và kiểm tra lại.
- **Thay đổi ngoại lệ sau freeze:** chỉ thực hiện khi có phê duyệt, đánh giá tác động, bằng chứng trước/sau và cách cập nhật sang đích. Có thể cần tạo delta hoặc chạy lại kiểm tra liên quan.
- **Thay đổi không được chấp nhận trong cửa sổ cutover:** hoãn đến sau khi hệ thống ổn định hoặc xử lý bằng quyết định quay lui nếu ảnh hưởng làm mất tính đúng đắn của dữ liệu.

Thay đổi khẩn cấp vẫn phải có người phê duyệt và dấu vết. “Khẩn cấp” không phải lý do để sửa trực tiếp tệp nguồn hoặc bảng ánh xạ mà không lưu phiên bản trước. Nếu không thể đánh giá ảnh hưởng trước khi thực hiện, cần giữ thay đổi ở trạng thái chờ và báo cho người có quyền quyết định cutover.

### 6.4. Quản lý delta

Nếu nguồn bắt buộc phải tiếp tục phát sinh thay đổi sau lần trích xuất đầu, phải có chiến lược delta được thiết kế và kiểm thử trước:

1. Ghi lại mốc và mã ảnh chốt ban đầu.
2. Xác định trường thời gian hoặc số phiên bản đáng tin cậy để nhận diện thay đổi sau mốc.
3. Chọn phạm vi đối tượng được phép delta.
4. Kiểm tra khóa định danh và quan hệ phụ thuộc.
5. Đánh dấu từng bản ghi đã được xử lý để tránh nạp lặp.
6. Đối chiếu tổng số dòng, số lượng, giá trị và trạng thái trước/sau delta.
7. Lưu nhật ký, người thực hiện, người kiểm tra và kết quả.

Không tạo delta bằng cách xuất lại toàn bộ dữ liệu rồi nạp chồng lên đích nếu phương án không hỗ trợ thao tác idempotent hoặc không có quy tắc xử lý trùng. Nếu không chứng minh được bản ghi nào đã nạp, phải dừng và đối chiếu trước khi chạy tiếp.

## 7. Chụp ảnh chốt, sao lưu và tổng kiểm soát

### 7.1. Ảnh chốt phải có thể tái lập

Một ảnh chốt dữ liệu cần gắn với:

- Công ty và phạm vi tổ chức.
- Ngày, giờ và múi giờ.
- Hệ thống nguồn và phiên bản trích xuất.
- Bộ lọc trạng thái và loại giao dịch.
- Mã tệp, số dòng, dung lượng hoặc mã kiểm tra toàn vẹn nếu có.
- Tổng số lượng, tổng giá trị và tổng theo từng loại đối tượng.
- Người trích xuất, người kiểm tra và thời điểm xác nhận.
- Mã bản sao lưu/điểm phục hồi liên quan.

Không chỉ lưu một tệp CSV hoặc Excel mà thiếu tham số trích xuất. Khi phải chạy lại, đội dự án cần biết dữ liệu được lấy ở thời điểm nào và bằng điều kiện nào.

### 7.2. Kiểm tra tính nhất quán

Tùy đối tượng, tổng kiểm soát có thể gồm:

- Số lượng đối tác, vật tư, tài sản và khóa ánh xạ.
- Số lượng khoản phải thu, phải trả theo đối tác và chứng từ.
- Tổng giá trị theo tiền tệ và tài khoản.
- Số lượng tồn theo kho, vị trí, vật tư và đơn vị tính.
- Nguyên giá, hao mòn lũy kế và giá trị còn lại của tài sản.
- Số dư ngân hàng đối chiếu với sao kê.
- Tổng Nợ/Có và các tài khoản đối chiếu.
- Số giao dịch ở từng trạng thái: thành công, lỗi, chờ, hủy và đảo.

Cần tránh cộng trùng giữa số dư tổng hợp và khoản mở. Nếu nạp từng khoản phải thu/phải trả tạo số dư ở tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng vào cùng tài khoản. Với tài sản, phân biệt nguyên giá, hao mòn và giá trị còn lại; không ghi trùng giá trị còn lại vào sổ cái khi nguyên giá và hao mòn đã được phản ánh.

### 7.3. Sao lưu và kiểm chứng phục hồi

Sao lưu chỉ có giá trị khi có thể khôi phục. Trước cutover, xác nhận:

- Điểm phục hồi đúng môi trường và đúng thời điểm.
- Phạm vi dữ liệu, cấu hình và nhật ký cần khôi phục.
- Người có quyền thực hiện khôi phục.
- Thời gian khôi phục ước lượng đã được diễn tập.
- Cách xác minh sau khôi phục: đăng nhập, dữ liệu, giao diện, tác vụ và số dư.
- Phương án thông báo và mở lại giao dịch sau quyết định quay lui.

Nếu môi trường thử có thể đặt lại, việc thử reset hoặc đảo phải diễn ra theo thủ tục đã được phê duyệt và có nhật ký. Không nạp chồng cùng khoản mở để sửa một lượt chạy lỗi. Trước lượt chạy tiếp theo, phải đặt lại môi trường hoặc đảo hợp lệ để bảo đảm mỗi khóa nguồn chỉ còn một bản ghi đúng.

## 8. Runbook cutover và các cổng quyết định

Runbook phải chuyển kế hoạch thành các thao tác có thể xác nhận. Mỗi bước cần có thời điểm dự kiến, thời lượng, người thực hiện, người kiểm tra, điều kiện đầu vào, bằng chứng và phương án khi thất bại.

| Cổng | Điều kiện cần xác nhận | Bằng chứng |
|---|---|---|
| Sẵn sàng freeze | Danh sách nguồn, người dùng, giao dịch, dữ liệu chủ và ngoại lệ đã được xác định | Biên bản sẵn sàng, danh sách freeze |
| Freeze được xác nhận | Quyền ghi, giao diện và tác vụ được kiểm soát; giao dịch đang dở được phân loại | Nhật ký dừng, trạng thái hàng đợi, xác nhận chủ sở hữu |
| Snapshot hợp lệ | Dữ liệu được trích xuất tại đúng mốc, sao lưu có thể phục hồi | Mã lượt chạy, tổng kiểm soát, mã bản sao lưu |
| Nạp và kiểm tra | Dữ liệu được nạp theo thứ tự phụ thuộc; lỗi được ghi nhận | Nhật ký nạp, báo cáo từ chối, đối chiếu |
| Go/no-go | Số liệu, quyền, kết nối, phục hồi và nhân sự trực đều đạt điều kiện | Biên bản nghiệp vụ và quyết định ban chỉ đạo |
| Mở giao dịch | Hệ thống được chọn đã sẵn sàng, ngoại lệ có nơi ghi nhận | Xác nhận mở, trạng thái giao diện và tác vụ |
| Theo dõi sau mở | Giao dịch phát sinh, tác vụ nền, giao diện và số dư được giám sát | Nhật ký theo dõi, danh sách sự cố và xác nhận |

### 8.1. Cách quyết định tiếp tục hay quay lui

Quyết định không chỉ dựa trên việc đội kỹ thuật có thể sửa lỗi hay không. Phải tính cả thời gian sửa, chạy lại, kiểm chứng, cửa sổ phục hồi, thời gian dự phòng và khả năng ký xác nhận nghiệp vụ.

Cần trả lời:

- Còn bao nhiêu phút đến hạn phải đưa hệ thống đã xác minh trở lại phục vụ?
- Thời gian cần để sửa, chạy lại và kiểm tra có được ước lượng bằng bằng chứng diễn tập không?
- Nếu tiếp tục, còn đủ thời gian để kiểm tra số dư, phân quyền, kết nối và các giao dịch trọng yếu không?
- Nếu quay lui ngay, thời gian phục hồi và xác minh có nằm trong cửa sổ cho phép không?
- Chủ nghiệp vụ có chấp nhận số liệu và rủi ro còn lại không?
- Ban chỉ đạo có quyết định và người chịu trách nhiệm rõ ràng không?

Nếu ước lượng cho thấy không thể hoàn thành và xác minh trước hạn, phải bắt đầu quay lui theo mốc quyết định đã phê duyệt. Không chờ đến khi hết giờ mới bắt đầu khôi phục.

## 9. Diễn tập CD-09: dữ liệu, mốc chốt và lỗi ánh xạ

Phần này sử dụng dữ kiện của tình huống CT09 để thực hành chốt nguồn, kiểm soát thay đổi và quyết định vận hành. Công ty sử dụng VND; các giá trị dưới đây tính bằng triệu đồng. Múi giờ là giờ Việt Nam. Mốc chốt nguồn là 20:00 ngày 30/09/2026. Môi trường đích là môi trường thử có thể đặt lại.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không dùng Migration Cockpit để nạp lại dữ liệu vào hệ thống vừa chuyển đổi. Mỗi phương án phải được đánh giá và truy vết trong phạm vi công cụ, nhật ký và môi trường của chính phương án đó.

### 9.1. Dữ liệu nguồn tại mốc chốt

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn tại ngày chốt |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử tại nguồn:

- Bên Nợ: phải thu 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40.
- Bên Có: hao mòn lũy kế 30, phải trả 70 và vốn 250.
- Tổng Nợ = 350; tổng Có = 350.

Giá trị còn lại của tài sản là 90, được tính bằng nguyên giá 120 trừ hao mòn lũy kế 30. Dòng tài sản trong bảng nguồn thể hiện giá trị còn lại; không ghi thêm 90 vào sổ cái. Nếu nạp các khoản mở làm phát sinh số dư ở tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

Đây là các tổng kiểm soát để xác nhận ảnh chốt và kết quả nạp. Tổng Nợ/Có cân bằng là điều kiện cần nhưng chưa đủ: phải kiểm tra cả khóa đối tác, chứng từ, hạn thanh toán, tài khoản, số lượng và giá trị.

### 9.2. Lỗi ánh xạ ở lượt R1

Ở lượt R1, quy tắc chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sau đó bị sửa tay nhưng ghép nhầm:

- AR-01 trị giá 80 bị gán sang BP-B thay vì BP-A.
- AR-02 trị giá 50 bị gán sang BP-A thay vì BP-B.

Kết quả vẫn có hai khoản phải thu, tổng giá trị vẫn là 130 và sổ cái vẫn cân. Tuy nhiên, chênh lệch theo quy ước đích trừ nguồn là:

| Đối tác | Giá trị nguồn đúng | Giá trị R1 nhận | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Khoản AR-01 quá hạn thuộc khách A-09 nhưng lại được gán sang BP-B; khoản AR-02 chưa đến hạn thuộc khách B-09 lại được gán sang BP-A. Vì vậy, báo cáo tuổi nợ theo khách hàng bị sai dù tổng công nợ và tổng sổ cái không lệch.

Bài học kiểm soát:

1. Không xem tổng tiền cân là bằng chứng đủ để chấp nhận ánh xạ.
2. Giữ nguyên nhật ký R1 và đánh dấu rõ hai dòng sai.
3. Sửa quy tắc khóa và bảng ánh xạ ở phiên bản mới có người kiểm tra.
4. Đặt lại môi trường hoặc thực hiện thủ tục đảo hợp lệ trước khi chạy R2.
5. Không nạp chồng hai khoản mới lên hai khoản sai.
6. Chạy lại cùng đầu vào R2 và xác nhận chỉ có đúng một dòng cho mỗi khóa nguồn.
7. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Nhánh này phải có dữ liệu, mã lượt chạy và nhật ký riêng; không làm thay đổi kết quả của lượt kiểm chứng chính.

### 9.3. Kiểm tra giao dịch thử sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Kết quả mong đợi:

- Phải thu BP-A còn 60.
- Phải thu BP-B vẫn là 50.
- Tiền gửi tăng từ 40 lên 60.

Giao dịch thử này dùng để kiểm tra hành vi sau khi nạp, không thuộc ảnh số dư chốt lúc 20:00 ngày 30/09/2026. Khi lập biên bản số dư tại thời điểm chốt, phải loại giao dịch thử khỏi phạm vi. Nếu trộn số liệu trước và sau giao dịch thử, tổng kiểm soát sẽ không còn cùng một thời điểm.

### 9.4. Đồng hồ diễn tập và quyết định quay lui

| Giờ | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Thời gian quay lui gồm 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng cộng 75 phút. Vì hạn phải đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10, mốc quyết định cuối để bắt đầu quay lui là 22:45 ngày 30/09.

Tại 22:10, nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10 mới quyết định.

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận. Việc hoàn thành sớm hơn một mốc không tự động thay thế các điều kiện kiểm soát còn lại.

### 9.5. Đơn ngoại tuyến phát sinh sau cut-off

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55, sau thời điểm chốt 20:00. Đơn này không thuộc ảnh chốt nguồn. Ghi nhận OFF-09 vào sổ ngoại lệ, giữ thông tin người phát sinh và thời điểm, sau đó nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch:

- Nếu tiếp tục go-live, nhập trên ERP đích.
- Nếu quay lui, nhập trên hệ thống nguồn sau khi phục hồi và mở lại.

Trước khi nhập, kiểm tra mã đơn và xác nhận chưa có bản ghi ở hệ thống còn lại. Không cộng OFF-09 vào biên bản số dư tại mốc 20:00.

## 10. Bằng chứng bàn giao và trách nhiệm ký xác nhận

Biên bản cutover cần tách ba lớp bằng chứng để tránh nhầm lẫn:

1. **Nhật ký kỹ thuật:** trạng thái tác vụ, giao diện, hàng đợi, mã lượt chạy, tệp trích xuất, lỗi và thao tác khôi phục.
2. **Xác nhận nghiệp vụ:** đối chiếu công nợ, sổ cái, lượng và giá trị tồn kho, tài sản, ngân hàng, khoản mở và trạng thái giao dịch.
3. **Biên bản quyết định dự án:** quyết định tiếp tục, hoãn hoặc quay lui; thời điểm, lý do, người có thẩm quyền và điều kiện còn lại.

Phân công ký xác nhận trong tình huống CD-09:

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký số lượng và giá trị tồn kho.
- Trưởng vận hành xác nhận thời gian, khả năng phục hồi và trạng thái vận hành.
- Ban chỉ đạo ký quyết định cuối cùng.

Hồ sơ cần lưu mã lượt chạy, thời điểm, khóa sai và khóa đúng, báo cáo chênh lệch trước/sau, người thực hiện, người kiểm tra và quyết định. Sau khi mở lại, tiếp tục theo dõi OFF-09, tác vụ nền, giao diện và số dư. Nếu có lỗi phát sinh, liên kết sự cố với mã giao dịch và lượt cutover để truy vết.

## 11. Danh sách kiểm tra trước, trong và sau freeze

### Trước khi freeze

- [ ] Phạm vi công ty, phân hệ, kho, đối tượng và trạng thái giao dịch đã được phê duyệt.
- [ ] Ngày, giờ, múi giờ và quy tắc cut-off đã được công bố.
- [ ] Nguồn dữ liệu chuẩn và chủ sở hữu từng loại dữ liệu đã được chỉ định.
- [ ] Danh sách dữ liệu chủ, khóa nguồn, khóa đích và bảng ánh xạ đã được kiểm tra.
- [ ] Các giao dịch đang dở, giao dịch ngoại tuyến và bản tin chờ đã có cách xử lý.
- [ ] Quyền truy cập, tác vụ nền, giao diện và lịch chạy đã có kế hoạch dừng.
- [ ] Bản sao lưu và phương án phục hồi đã được xác nhận bằng bằng chứng.
- [ ] Phiếu thay đổi và sổ ngoại lệ đã có người tiếp nhận.

### Trong cửa sổ freeze

- [ ] Ghi nhận thời điểm thực tế dừng giao dịch và quyền ghi.
- [ ] Dừng hoặc kiểm soát tác vụ và giao diện theo đúng thứ tự.
- [ ] Kiểm tra hàng đợi, bản tin lỗi và giao dịch đang xử lý.
- [ ] Ghi lại số lượng và tổng giá trị theo từng nhóm dữ liệu.
- [ ] Không sửa trực tiếp bảng ánh xạ hoặc dữ liệu chủ đã ký.
- [ ] Mọi thay đổi ngoại lệ có mã yêu cầu, người phê duyệt và cách xử lý đích.
- [ ] Ảnh chốt, mã lượt chạy và điểm phục hồi được lưu lại.

### Trước khi mở hệ thống được chọn

- [ ] Số lượng, khóa, số dư, số lượng tồn và giá trị đã đối chiếu.
- [ ] Công nợ được đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- [ ] Không có giao dịch bị nạp trùng hoặc bị bỏ sót chưa được giải thích.
- [ ] Phân quyền và luồng phê duyệt đã được kiểm tra.
- [ ] Kết nối, tác vụ nền và giao diện đã sẵn sàng.
- [ ] Khả năng phục hồi và nhân sự trực đã được xác nhận.
- [ ] Các chủ nghiệp vụ đã ký; ban chỉ đạo đã ra quyết định.

### Sau khi mở hệ thống

- [ ] Giao dịch ngoại tuyến/đến muộn được nhập đúng một lần trên hệ thống được chọn.
- [ ] Tác vụ nền và giao diện được theo dõi sau khi khởi động.
- [ ] Số dư và báo cáo trọng yếu được kiểm tra lại.
- [ ] Ngoại lệ còn mở có chủ sở hữu và thời hạn.
- [ ] Quyền ghi trên hệ thống nguồn được xử lý theo quyết định.
- [ ] Nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định được lưu riêng và liên kết với nhau.

## 12. Kết luận

Chốt giao dịch và đóng băng dữ liệu chủ tạo ra ranh giới đáng tin cậy giữa hệ thống nguồn và ERP đích. Để ranh giới này có hiệu lực, tổ chức phải kiểm soát quyền ghi, tác vụ nền, giao diện, hàng đợi, khóa định danh, bảng ánh xạ và các thay đổi ngoại lệ. Mọi giao dịch phát sinh sau cut-off cần được quản lý theo một quy tắc rõ ràng để không bị bỏ sót hoặc ghi nhận hai lần.

Một cutover chỉ nên được phê duyệt khi dữ liệu được đối chiếu ở cấp đối tượng và nghiệp vụ, khả năng phục hồi đã được xác nhận, các điều kiện vận hành đã sẵn sàng và chủ sở hữu có thẩm quyền đã ký. Nếu không còn đủ thời gian để sửa và kiểm chứng trước hạn, quyết định quay lui phải được kích hoạt theo mốc đã tính trước. Nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định là ba phần bằng chứng cần thiết để bảo đảm việc chuyển đổi có thể kiểm tra và giải trình.