# Theo dõi đơn hàng, mua hàng và luân chuyển kho đầu tiên

## 1. Mục tiêu của chu kỳ vận hành đầu tiên

Sau khi ERP được mở cho giao dịch thật, tổ chức bước vào chu kỳ vận hành đầu tiên. Đây là lúc người dùng chuyển từ dữ liệu và tình huống đã chuẩn bị trong kiểm thử sang nhu cầu kinh doanh thực tế: nhận đơn bán hàng, xác nhận khả năng đáp ứng, mua hàng, nhận hàng, điều chuyển tồn kho và xử lý các ngoại lệ phát sinh.

Mục tiêu của giai đoạn này là bảo đảm ba luồng nghiệp vụ đầu tiên được xử lý đúng, có thể truy vết và tạo ra số liệu đáng tin cậy:

- **Đơn hàng bán:** yêu cầu của khách hàng được ghi nhận, kiểm tra điều kiện bán, xác nhận tồn khả dụng, giao hàng và cập nhật trạng thái chứng từ liên quan trong phạm vi triển khai.
- **Mua hàng:** nhu cầu mua được phê duyệt, đơn mua được gửi đúng nhà cung cấp, hàng được nhận và ghi nhận vào kho, hóa đơn được đối chiếu theo quy trình.
- **Luân chuyển kho:** yêu cầu điều chuyển được tạo, phê duyệt, xuất khỏi kho nguồn, vận chuyển và nhận tại kho đích; số lượng đang đi đường được theo dõi đến khi hoàn tất.

Ba luồng này có liên hệ chặt chẽ. Đơn bán hàng làm phát sinh nhu cầu xuất kho; thiếu tồn có thể tạo nhu cầu mua hoặc điều chuyển; mua hàng tạo nguồn cung mới; luân chuyển làm thay đổi vị trí tồn mà không nhất thiết làm thay đổi tổng tồn toàn doanh nghiệp. Nếu theo dõi từng chứng từ riêng lẻ mà không nhìn quan hệ giữa chúng, đội vận hành có thể bỏ sót nguyên nhân gốc như dữ liệu tồn sai, kho chưa được gán đúng, đơn mua chưa nhận đủ hoặc giao dịch tích hợp đang chờ.

Chu kỳ đầu vận hành không chỉ là thời gian hỗ trợ người dùng. Đây là giai đoạn kiểm chứng ERP đang phản ánh đúng cách doanh nghiệp thực sự nhận đơn, mua, nhận, lưu kho và giao hàng. Đội dự án cần quan sát giao dịch đầu-cuối, đối chiếu số liệu, phân loại ngoại lệ, phân công người xử lý và xác nhận kết quả với chủ sở hữu quy trình.

## 2. Nguyên tắc theo dõi trong những ngày đầu

### 2.1. Theo dõi giao dịch đầu-cuối

Một giao dịch chỉ được xem là hoàn tất khi đạt trạng thái nghiệp vụ cuối cùng theo quy trình đã phê duyệt. Việc tạo được đơn hàng hoặc phiếu điều chuyển chưa chứng minh luồng đã thành công.

Ví dụ:

- Đơn bán hàng cần được theo dõi từ lúc tiếp nhận đến khi xác nhận, giao hàng và hoàn tất các bước chứng từ liên quan trong phạm vi triển khai.
- Đơn mua hàng cần được theo dõi từ nhu cầu mua đến phê duyệt, gửi nhà cung cấp, nhận hàng và đối chiếu hóa đơn theo thiết kế.
- Điều chuyển kho cần được theo dõi từ kho nguồn đến kho đích, bao gồm cả trạng thái hàng đang vận chuyển và chênh lệch khi nhận.

Nên chọn một số giao dịch đại diện cho từng luồng, quan sát trực tiếp người dùng thực hiện và kiểm tra dấu vết trên ERP. Khi phát hiện lỗi, ghi lại mã chứng từ, người thực hiện, thời điểm, trạng thái, thông báo lỗi và bước gần nhất đã hoàn tất.

### 2.2. Một nguồn dữ liệu vận hành được thống nhất

Trong mỗi quy trình, cần xác định ERP là nơi ghi nhận chính thức của giao dịch nào và hệ thống liên quan nào cung cấp dữ liệu tham chiếu. Không duy trì bảng tính riêng như một sổ giao dịch thứ hai nếu chưa có quy trình đối soát được phê duyệt.

Nếu cần dùng biểu mẫu dự phòng do hệ thống gián đoạn, phải ghi rõ đây là ngoại lệ, chỉ định người giữ sổ, đánh số giao dịch, xác định nơi nhập bù và đối chiếu để bảo đảm giao dịch chỉ được ghi nhận một lần.

### 2.3. Không sửa dữ liệu gốc để làm biến mất lỗi

Khi phát hiện đơn hàng sai, thiếu hàng, sai kho hoặc sai trạng thái, cần xác định nguyên nhân trước khi điều chỉnh. Không xóa chứng từ hoặc sửa ngày, số lượng, đối tác hay kho chỉ để làm báo cáo khớp.

Mọi điều chỉnh cần tuân theo quyền hạn và quy trình của doanh nghiệp, giữ liên kết với chứng từ gốc và có bằng chứng. Với giao dịch đã ghi sổ hoặc đã ảnh hưởng đến tồn kho, cần dùng nghiệp vụ đảo, trả hàng hoặc điều chỉnh được phê duyệt theo thiết kế ERP.

### 2.4. Ưu tiên theo rủi ro và ảnh hưởng

Không phải mọi lỗi đều có mức độ nghiêm trọng như nhau. Ưu tiên xử lý:

1. Sai lệch có thể làm giao hàng sai khách, sai mặt hàng hoặc sai địa điểm.
2. Sai số lượng hoặc giá trị tồn kho, giao dịch trùng và giao dịch bị mất.
3. Đơn mua hoặc đơn bán bị chặn có ảnh hưởng đến cam kết với khách hàng/nhà cung cấp.
4. Quyền truy cập sai hoặc thiếu dấu vết phê duyệt.
5. Lỗi giao diện, báo cáo hoặc trải nghiệm chưa làm gián đoạn nghiệp vụ.

Cần đánh giá cả tác động tài chính, khách hàng, an toàn hàng hóa, tuân thủ và khả năng tiếp tục vận hành.

## 3. Thiết lập bảng theo dõi vận hành

### 3.1. Trường thông tin tối thiểu

Một bảng theo dõi hoặc dashboard vận hành nên cho phép lọc theo ngày, công ty, đơn vị, kho, quy trình và trạng thái. Mỗi giao dịch cần có các trường:

| Trường | Mục đích |
|---|---|
| Mã giao dịch/chứng từ | Định danh duy nhất để truy vết |
| Loại quy trình | Bán hàng, mua hàng, nhập kho, điều chuyển hoặc xuất kho |
| Công ty/đơn vị/kho | Xác định phạm vi nghiệp vụ |
| Người tạo và người xử lý hiện tại | Xác định trách nhiệm |
| Thời điểm tạo và cập nhật gần nhất | Đo thời gian chờ và phát hiện giao dịch đứng |
| Trạng thái ERP | Biết giao dịch đang ở bước nào |
| Số lượng và giá trị | Ước lượng ảnh hưởng |
| Chứng từ liên kết | Theo dõi quan hệ giữa đơn, giao hàng, nhận hàng và hóa đơn |
| Cảnh báo/ngoại lệ | Ghi nhận lỗi, thiếu dữ liệu hoặc phê duyệt chờ |
| Chủ sở hữu và hạn xử lý | Bảo đảm có người nhận việc |
| Kết quả xác minh | Ghi lại cách đóng sự cố |

Trạng thái nên lấy từ dữ liệu giao dịch hoặc nhật ký ERP. Nếu nhóm dự án duy trì một bảng theo dõi bổ sung, bảng đó chỉ là công cụ điều phối và phải liên kết về chứng từ gốc; không trở thành nguồn số liệu thay thế ERP.

### 3.2. Các chỉ số cần xem hằng ngày

| Nhóm | Chỉ số | Cách đọc |
|---|---|---|
| Khối lượng | Số đơn bán, đơn mua, phiếu nhận và điều chuyển mới | So với khối lượng dự kiến và ngày tương đương |
| Tiến độ | Tỷ lệ giao dịch hoàn tất đúng hạn | Phân tích theo quy trình và đơn vị |
| Tồn đọng | Số giao dịch đang chờ, bị treo hoặc quá hạn | Nhóm theo bước và người chịu trách nhiệm |
| Chất lượng | Tỷ lệ giao dịch bị sửa, hủy, nhập lại hoặc đảo | Tìm lỗi dữ liệu và thao tác |
| Đáp ứng khách hàng | Tỷ lệ đơn bán đủ hàng, giao đúng hạn | Kiểm tra nguyên nhân thiếu hàng và chậm giao |
| Mua hàng | Tỷ lệ đơn mua được xác nhận và nhận đúng hạn | Theo dõi nhà cung cấp và mặt hàng |
| Kho | Chênh lệch xuất/nhận, tồn âm, tồn không xác định vị trí | Điều tra theo vật tư, kho và đơn vị tính |
| Tích hợp | Số bản tin chờ, lỗi hoặc gửi lại | Phát hiện giao dịch chưa đồng bộ |
| Hỗ trợ | Số sự cố mới, sự cố lặp lại và thời gian xử lý | Đánh giá năng lực hỗ trợ và nguyên nhân gốc |

Không dùng một ngưỡng duy nhất cho mọi chỉ số. Đơn bán hàng có thể cần theo dõi theo giờ trong ngày cao điểm; đơn mua hàng có chu kỳ phê duyệt và giao hàng dài hơn; điều chuyển kho phụ thuộc khoảng cách, lịch vận chuyển và ca làm việc. Ngưỡng cảnh báo phải dựa trên cam kết dịch vụ, quy trình và đường cơ sở thực tế.

### 3.3. Theo dõi theo nhịp

- **Đầu ca:** xác nhận hệ thống, kết nối, lịch tác vụ, hàng đợi và nhân sự trực; xem giao dịch tồn từ ca trước.
- **Trong ca:** theo dõi giao dịch mới, giao dịch bị chặn, hàng chờ phê duyệt, thiếu hàng và chênh lệch nhận.
- **Cuối ca:** đối chiếu giao dịch đã hoàn tất, giao dịch còn mở, số lượng nhập/xuất/điều chuyển và ngoại lệ cần bàn giao.
- **Họp hằng ngày:** chủ quy trình, kho, mua hàng, bán hàng, IT và đội hỗ trợ thống nhất ưu tiên, chủ sở hữu và hạn xử lý.
- **Cuối tuần đầu:** đánh giá xu hướng, lỗi lặp lại, chất lượng dữ liệu, mức độ sử dụng ERP và các điều chỉnh cần đưa vào kế hoạch ổn định.

Tần suất có thể điều chỉnh theo quy mô và mức độ rủi ro. Những luồng ảnh hưởng trực tiếp đến giao hàng hoặc ghi nhận tài chính cần giám sát sát hơn.

## 4. Theo dõi đơn hàng bán đầu tiên

### 4.1. Luồng nghiệp vụ cần quan sát

Một luồng bán hàng điển hình gồm:

1. Tiếp nhận nhu cầu hoặc đơn đặt hàng của khách.
2. Kiểm tra khách hàng, địa chỉ giao, điều khoản thanh toán và điều kiện bán.
3. Kiểm tra mặt hàng, đơn vị tính, giá và tồn khả dụng.
4. Xác nhận đơn và ngày giao dự kiến.
5. Tạo yêu cầu lấy hàng hoặc lệnh xuất theo thiết kế.
6. Lấy hàng, đóng gói và xác nhận xuất kho.
7. Giao hàng và ghi nhận bằng chứng giao nhận.
8. Phát hành hóa đơn hoặc hoàn tất bước tài chính theo phạm vi triển khai.
9. Theo dõi thanh toán, trả hàng hoặc khiếu nại nếu phát sinh.

Không phải hệ thống nào cũng dùng đúng tên trạng thái hoặc cùng một thứ tự. Hãy dùng luồng và trạng thái đã cấu hình trong ERP của doanh nghiệp. Điểm quan trọng là xác định bước nào đã hoàn tất, bước nào còn chờ và chứng từ nào chứng minh kết quả.

### 4.2. Kiểm tra trước khi xác nhận đơn

Với các đơn đầu tiên, nhân viên bán hàng và người kiểm tra cần rà soát:

- Khách hàng đúng pháp nhân và mã đối tác.
- Địa chỉ giao hàng và địa điểm nhận đúng.
- Mặt hàng, mã hàng, mô tả và đơn vị tính chính xác.
- Số lượng, giá, chiết khấu, thuế và tiền tệ đúng thỏa thuận.
- Điều khoản thanh toán, hạn mức tín dụng và trạng thái khách hàng hợp lệ.
- Kho xuất được chọn đúng với khu vực phục vụ.
- Ngày yêu cầu, ngày xác nhận và ngày giao có tính khả thi.
- Không có đơn trùng do khách gửi lại hoặc giao diện gửi lại bản tin.

Nếu một điều kiện chưa đạt, giữ đơn ở trạng thái chờ xử lý theo quy trình. Không tự đổi khách hàng, giá hoặc kho để vượt qua kiểm soát.

### 4.3. Tồn khả dụng và cam kết giao hàng

Cần phân biệt:

- **Tồn vật lý:** số lượng đang có trong kho.
- **Tồn bị giữ/chặn:** số lượng không được phép dùng cho đơn hàng thông thường.
- **Tồn đã phân bổ:** số lượng đã dành cho đơn hoặc nhu cầu cụ thể.
- **Tồn khả dụng:** số lượng có thể cam kết theo quy tắc của ERP.
- **Nguồn cung dự kiến:** hàng đang mua hoặc đang điều chuyển, chưa chắc đã sẵn sàng giao.

Không hứa ngày giao chỉ dựa trên số tồn vật lý. Cần xem kho, vị trí, trạng thái chất lượng, lô/serial nếu có, số lượng đã phân bổ và thời điểm hàng dự kiến sẵn sàng.

Nếu thiếu hàng, phối hợp với mua hàng hoặc kho để đánh giá mua bổ sung, điều chuyển, giao một phần hoặc đề xuất ngày giao mới. Thay đổi cam kết với khách cần được người có thẩm quyền xác nhận.

### 4.4. Theo dõi đơn ở trạng thái chờ

| Dấu hiệu | Nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| Chờ xác nhận | Thiếu dữ liệu hoặc chưa đủ phê duyệt | Trường bắt buộc, điều khoản và người duyệt |
| Chờ kiểm tra tín dụng | Hạn mức, công nợ hoặc trạng thái khách hàng | Dữ liệu công nợ và quy tắc tín dụng |
| Không đủ hàng | Tồn khả dụng thấp hoặc sai kho | Tồn theo vị trí, phân bổ và lô |
| Chờ lấy hàng | Lệnh kho chưa được xử lý | Nhiệm vụ kho, vị trí và ca làm việc |
| Chờ giao | Thiếu phương tiện, lịch giao hoặc xác nhận xuất | Kế hoạch vận chuyển và chứng từ xuất |
| Chưa hoàn tất tài chính | Thiếu dữ liệu hóa đơn hoặc bước tích hợp | Điều kiện lập hóa đơn, tài khoản và hàng đợi |
| Bị từ chối bởi tích hợp | Dữ liệu không hợp lệ hoặc kết nối lỗi | Mã lỗi, trạng thái hai hệ thống |

Một đơn chờ không tự động là lỗi. Đội vận hành phải xác định thời gian chờ có vượt cam kết hay không và bước tiếp theo thuộc trách nhiệm của ai.

### 4.5. Đối chiếu đơn bán với kho và tài chính

Đối với các đơn đã giao, kiểm tra quan hệ giữa đơn bán, chứng từ lấy hàng/xuất kho, xác nhận giao và hóa đơn hoặc chứng từ tài chính liên quan. Các trường cần đối chiếu gồm mã đơn, mã khách, mặt hàng, số lượng, đơn vị, kho, ngày, giá trị và trạng thái.

Nếu xuất kho đã ghi nhận nhưng đơn vẫn báo chưa giao, có thể thiếu bước xác nhận giao hoặc giao diện chưa đồng bộ. Nếu hóa đơn được lập nhưng không liên kết đúng đơn, cần kiểm tra quy tắc tham chiếu. Không tạo lại chứng từ trước khi xác minh giao dịch hiện tại đã được ghi nhận hay chưa.

## 5. Theo dõi đơn mua hàng đầu tiên

### 5.1. Luồng mua hàng

Một luồng mua hàng điển hình gồm:

1. Phát sinh nhu cầu mua từ kế hoạch, đơn bán, tồn kho tối thiểu hoặc yêu cầu nội bộ.
2. Tạo yêu cầu mua và xác định mặt hàng, số lượng, thời điểm cần.
3. Kiểm tra ngân sách, nhà cung cấp và phê duyệt.
4. Chuyển thành đơn mua hoặc phát hành đơn mua.
5. Gửi đơn cho nhà cung cấp và nhận xác nhận.
6. Theo dõi giao hàng, lịch giao và thay đổi.
7. Nhận hàng, kiểm đếm, kiểm tra chất lượng và ghi nhận nhập kho.
8. Xử lý hàng thiếu, thừa, hư hỏng hoặc giao sai.
9. Nhận hóa đơn và đối chiếu với đơn mua/phiếu nhận theo quy trình.
10. Hoàn tất nghĩa vụ thanh toán theo chính sách.

Phạm vi thực tế có thể không bao gồm toàn bộ các bước, nhưng phải biết rõ điểm bắt đầu và điểm kết thúc của quy trình đang được triển khai.

### 5.2. Kiểm tra trước khi phát hành đơn mua

- Nhà cung cấp đúng mã, pháp nhân và trạng thái được phép giao dịch.
- Địa chỉ giao, điều khoản giao hàng và thông tin liên hệ đúng.
- Vật tư/dịch vụ, mã hàng, mô tả và đơn vị tính chính xác.
- Số lượng, giá, tiền tệ, thuế và điều khoản thanh toán đúng báo giá/thỏa thuận.
- Ngày cần hàng và ngày giao dự kiến khả thi.
- Kho nhận và địa điểm nhận đúng.
- Ngân sách, hạn mức và cấp phê duyệt đã được kiểm tra.
- Không có đơn mua trùng cho cùng nhu cầu do gửi lại hoặc thao tác lặp.

Đơn mua đã phát hành là cam kết với nhà cung cấp. Việc sửa số lượng, giá hoặc ngày giao phải theo quy trình thay đổi và lưu dấu vết.

### 5.3. Theo dõi xác nhận và giao hàng của nhà cung cấp

Theo dõi các mốc:

- Đơn đã được gửi.
- Nhà cung cấp đã nhận và xác nhận.
- Ngày giao dự kiến đã được thống nhất.
- Hàng đã xuất từ nhà cung cấp hoặc đang vận chuyển nếu có thông tin.
- Hàng đã đến khu nhận.
- Hàng đã kiểm đếm và ghi nhận nhập kho.
- Phần còn thiếu hoặc hàng bị từ chối đã có kế hoạch xử lý.

Không coi đơn mua đã hoàn tất chỉ vì nhà cung cấp xác nhận đơn. Phải theo dõi đến khi hàng được nhận và trạng thái chứng từ phản ánh đúng số lượng thực tế.

### 5.4. Nhận hàng và xử lý chênh lệch

Khi nhận hàng, kiểm tra:

- Nhà cung cấp và đơn mua tham chiếu.
- Mã hàng, lô/serial nếu áp dụng.
- Số lượng giao so với số lượng đặt.
- Đơn vị tính và hệ số quy đổi.
- Tình trạng bao bì, chất lượng và chứng từ.
- Kho/vị trí nhận và trạng thái kiểm tra chất lượng.
- Ngày nhận thực tế và người xác nhận.

Nếu hàng giao thiếu, chỉ ghi nhận số lượng thực nhận theo quy trình; phần còn lại giữ mở hoặc xử lý theo chính sách. Nếu hàng thừa, không tự nhập toàn bộ nếu chưa có chấp thuận. Nếu hàng hư hỏng hoặc sai mã, đưa vào trạng thái/khu vực cách ly phù hợp, ghi bằng chứng và yêu cầu quyết định từ chủ sở hữu.

### 5.5. Đối chiếu ba bên

Khi quy trình áp dụng kiểm soát ba bên, so sánh:

1. **Đơn mua:** mặt hàng, số lượng, giá, điều khoản và nhà cung cấp đã được phê duyệt.
2. **Phiếu nhận hàng:** số lượng thực nhận, ngày nhận, chất lượng và kho.
3. **Hóa đơn nhà cung cấp:** mặt hàng, số lượng tính tiền, đơn giá, thuế và tổng tiền.

Chênh lệch vượt dung sai phải được giữ ở trạng thái chờ xử lý theo chính sách. Không sửa phiếu nhận hoặc đơn mua để làm hóa đơn khớp nếu không có chứng từ và phê duyệt. Nếu hàng được giao nhiều đợt, đối chiếu theo số lượng tích lũy và từng lần nhận.

## 6. Theo dõi luân chuyển kho đầu tiên

### 6.1. Luồng điều chuyển

Luân chuyển kho có thể là điều chuyển giữa kho, vị trí, nhà máy hoặc công ty. Tùy cấu hình, quy trình có thể ghi nhận xuất và nhập đồng thời hoặc tách thành hai bước có trạng thái hàng đang vận chuyển.

Luồng điển hình:

1. Xác định nhu cầu và kho nguồn/kho đích.
2. Kiểm tra tồn khả dụng tại kho nguồn.
3. Tạo và phê duyệt yêu cầu điều chuyển.
4. Tạo chứng từ xuất/phiếu giao từ kho nguồn.
5. Lấy hàng, đóng gói và bàn giao vận chuyển.
6. Theo dõi trạng thái hàng đang đi đường.
7. Nhận hàng tại kho đích và kiểm đếm.
8. Ghi nhận nhập kho, chênh lệch hoặc hư hỏng.
9. Đóng chứng từ và đối chiếu tồn hai kho.

Nếu điều chuyển qua công ty hoặc pháp nhân khác, có thể phát sinh thêm chứng từ bán/mua nội bộ, thuế, giá chuyển giao hoặc quy tắc kế toán. Cần dùng đúng quy trình liên công ty đã cấu hình; không coi mọi điều chuyển đều chỉ là dịch chuyển vị trí vật lý.

### 6.2. Kiểm tra trước khi xuất kho nguồn

- Kho nguồn và kho đích đúng.
- Vật tư, lô/serial, đơn vị tính và số lượng chính xác.
- Tồn khả dụng đủ sau khi trừ phân bổ và tồn bị chặn.
- Kho đích có khả năng nhận, vị trí và điều kiện lưu trữ phù hợp.
- Phương thức vận chuyển, người bàn giao và thời gian dự kiến rõ ràng.
- Phê duyệt đúng thẩm quyền.
- Không có yêu cầu điều chuyển trùng hoặc đang mở cho cùng nhu cầu.

### 6.3. Hàng đang vận chuyển

Khi hàng đã xuất kho nguồn nhưng chưa nhận tại kho đích, phải xác định trạng thái và trách nhiệm giữ hàng. Không xem số lượng này là tồn khả dụng tại kho nguồn; cũng không cộng vào tồn sẵn sàng của kho đích nếu ERP đang quản lý như hàng đang đi đường.

Theo dõi mã chứng từ, kho nguồn/đích, đơn vị vận chuyển, số lượng xuất, số kiện, lô/serial, thời điểm bàn giao, người nhận trách nhiệm, thời gian dự kiến đến, trạng thái vận chuyển và số lượng thực nhận.

Nếu ERP dùng trạng thái hàng đang vận chuyển, đối chiếu số lượng trên trạng thái này với chứng từ xuất và nhập. Không tạo phiếu nhập mới để thay thế phiếu đang chờ nếu chưa xác minh trạng thái hiện tại.

### 6.4. Nhận tại kho đích

Kho đích kiểm tra mã điều chuyển, vật tư, lô/serial, số lượng, đơn vị, tình trạng hàng và chứng từ bàn giao. Ghi nhận đúng số lượng thực nhận. Chênh lệch phải được phân loại:

- Thiếu so với chứng từ xuất.
- Thừa so với chứng từ xuất.
- Sai mặt hàng hoặc sai lô/serial.
- Hư hỏng hoặc không đạt chất lượng.
- Sai đơn vị tính hoặc quy đổi.
- Chưa đủ chứng từ để xác nhận.

Hàng sai hoặc hư hỏng cần được cách ly và báo chủ sở hữu. Chỉ đóng điều chuyển khi trạng thái nguồn, trạng thái đang vận chuyển và trạng thái đích đã được giải thích đầy đủ.

### 6.5. Đối chiếu tồn kho hai đầu

Đối với điều chuyển nội bộ không có hao hụt được phê duyệt:

- Kho nguồn giảm đúng số lượng đã xuất.
- Kho đích tăng đúng số lượng đã nhận.
- Số lượng đang vận chuyển bằng phần đã xuất nhưng chưa nhận, theo cách ERP đang quản lý.
- Tổng số lượng toàn phạm vi được bảo toàn, trừ giao dịch hao hụt/điều chỉnh đã được phê duyệt.

Không chỉ so tổng tồn của toàn doanh nghiệp. Một điều chuyển có thể giữ nguyên tổng tồn nhưng ghi nhầm kho, khiến kho nguồn thiếu và kho đích thừa. Cần đối chiếu theo vật tư, lô/serial, đơn vị tính, kho và vị trí.

## 7. Quan hệ giữa ba luồng và cách điều phối

### 7.1. Thiếu hàng cho đơn bán

Khi đơn bán không đủ tồn, đội bán hàng không nên tự tạo giao dịch mua hoặc điều chuyển ngoài quy trình. Cần phối hợp:

1. Xác nhận số lượng thiếu và ngày khách cần.
2. Kiểm tra tồn ở các kho khác và hàng đang điều chuyển.
3. Kiểm tra đơn mua đã mở và ngày giao nhà cung cấp xác nhận.
4. Đánh giá điều chuyển, mua bổ sung, giao một phần hoặc thay đổi ngày giao.
5. Chủ sở hữu bán hàng xác nhận cam kết mới với khách.
6. Theo dõi đến khi hàng khả dụng và đơn bán tiếp tục được xử lý.

Không tính hàng đang mua hoặc hàng đang đi đường là hàng sẵn sàng giao nếu chưa đáp ứng điều kiện nhận và kiểm tra.

### 7.2. Mua hàng để đáp ứng nhu cầu

Nhu cầu mua có thể đến từ kế hoạch tồn kho, đơn bán, mức tồn tối thiểu hoặc nhu cầu sản xuất. Cần có liên kết giữa nhu cầu, yêu cầu mua và đơn mua để biết vì sao mua, số lượng nào cần cho đơn nào và khi nào hàng về.

Tránh tạo nhiều yêu cầu mua trùng từ các bộ phận khác nhau cho cùng một nhu cầu. Trước khi phát hành đơn mua, kiểm tra đơn mua đang mở, tồn ở các kho và nguồn cung đã được xác nhận.

### 7.3. Điều chuyển thay vì mua mới

Điều chuyển có thể giải quyết thiếu hàng tại một kho khi kho khác có tồn khả dụng. Tuy nhiên, cần xét chi phí vận chuyển, thời gian, điều kiện bảo quản, lô/serial, quyền sở hữu và ảnh hưởng tới nhu cầu của kho nguồn.

Không điều chuyển hết tồn của kho nguồn nếu kho đó đang có đơn bán hoặc nhu cầu đã phân bổ. Phải kiểm tra tổng nhu cầu và tồn khả dụng ở cả hai đầu.

### 7.4. Bản đồ luồng liên kết

~~~text
Đơn bán hàng
    |
    v
Kiểm tra tồn khả dụng -----> Đủ hàng -----> Lấy hàng / Xuất kho -----> Giao khách
    |
    +---- Thiếu hàng
             |
             +---- Kiểm tra kho khác -----> Điều chuyển -----> Nhận tại kho đích
             |
             +---- Kiểm tra nguồn cung ----> Đơn mua ----------> Nhận hàng
                                                                  |
                                                                  v
                                                           Tồn khả dụng
~~~

Sơ đồ chỉ mô tả quan hệ điều phối ở mức khái quát. Luồng chứng từ, phê duyệt và hạch toán cụ thể phải theo cấu hình ERP của doanh nghiệp.

## 8. Quản lý ngoại lệ và sự cố trong chu kỳ đầu

### 8.1. Phân loại ngoại lệ

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Dữ liệu chủ | Sai mã khách, nhà cung cấp, vật tư, kho hoặc đơn vị tính | Xác minh chủ dữ liệu, sửa theo quy trình quản trị dữ liệu |
| Quyền/phê duyệt | Không thấy tác vụ, không thể duyệt, vượt hạn mức | Kiểm tra vai trò, phạm vi và luồng phê duyệt |
| Tồn kho | Tồn âm, không đủ hàng, sai vị trí hoặc lô | Đối chiếu giao dịch kho và kiểm kê có kiểm soát |
| Quy trình | Giao dịch đứng ở trạng thái chờ, thiếu bước hoặc sai điều kiện | Xác định bước chặn và chủ sở hữu |
| Tích hợp | Bản tin lỗi, gửi trùng, trạng thái hai hệ thống khác nhau | Kiểm tra mã giao dịch và nhật ký hai đầu |
| Vận hành | Thiếu nhân sự, thiết bị, máy in, kết nối tại kho | Kích hoạt phương án hỗ trợ và dự phòng |
| Đào tạo | Người dùng không biết thao tác hoặc xử lý ngoại lệ | Hướng dẫn theo vai trò và tình huống thực tế |

### 8.2. Mẫu ghi nhận sự cố

Mỗi sự cố cần ghi mã sự cố và thời điểm phát hiện; mã giao dịch/chứng từ; quy trình, đơn vị, kho và vai trò bị ảnh hưởng; biểu hiện và thông báo lỗi; bước gần nhất đã hoàn tất; ảnh hưởng đến khách hàng, hàng hóa, tài chính hoặc tiến độ; số lượng và giá trị bị ảnh hưởng nếu xác định được; mức độ ưu tiên; người xử lý, người phối hợp và hạn phản hồi; hành động tạm thời đã được phê duyệt; nguyên nhân gốc và bằng chứng kiểm tra sau sửa.

Không đưa mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào phiếu sự cố. Chỉ đính kèm thông tin theo quyền truy cập và chính sách bảo mật.

### 8.3. Quy trình xử lý

1. **Tiếp nhận:** xác nhận người báo, giao dịch và phạm vi ảnh hưởng.
2. **Phân loại:** xác định mức độ khẩn cấp và nhóm nguyên nhân.
3. **Bảo toàn bằng chứng:** giữ mã chứng từ, nhật ký và trạng thái trước khi sửa.
4. **Khoanh vùng:** xác định giao dịch nào bị ảnh hưởng và có giao dịch tương tự hay không.
5. **Giao xử lý:** chỉ định một chủ sở hữu chịu trách nhiệm điều phối.
6. **Khắc phục:** thực hiện theo quyền và quy trình được phê duyệt.
7. **Kiểm chứng:** chạy lại hoặc kiểm tra giao dịch, đối chiếu số liệu và trạng thái.
8. **Đóng sự cố:** chủ nghiệp vụ xác nhận kết quả; cập nhật hướng dẫn nếu cần.

Nếu lỗi ảnh hưởng nhiều giao dịch, phải đánh giá phạm vi toàn bộ thay vì chỉ sửa chứng từ đầu tiên được báo. Nếu chưa biết giao dịch đã được ghi nhận hay chưa, không gửi lại ngay vì có thể tạo trùng.

### 8.4. Mức độ ưu tiên

Có thể dùng bốn mức để điều phối:

- **P1 – Nghiêm trọng:** quy trình trọng yếu dừng diện rộng, rủi ro tài chính/an toàn/tuân thủ cao hoặc dữ liệu có thể sai trên diện rộng. Báo ngay đầu mối vận hành và ban chỉ đạo theo quy trình.
- **P2 – Cao:** một quy trình hoặc đơn vị bị ảnh hưởng đáng kể, có nguy cơ trễ cam kết hoặc tồn kho sai. Giao chủ sở hữu và thời hạn phản hồi ngắn.
- **P3 – Trung bình:** lỗi giới hạn ở một số giao dịch, có cách xử lý tạm được phê duyệt.
- **P4 – Thấp:** câu hỏi sử dụng, yêu cầu cải thiện hoặc lỗi hiển thị chưa ảnh hưởng nghiệp vụ.

Thời gian phản hồi cụ thể cần theo SLA nội bộ và lịch trực. Không tự đặt cam kết thời gian mới nếu tổ chức chưa phê duyệt.

## 9. Đối chiếu cuối ngày và bàn giao ca

### 9.1. Đơn bán hàng

Cuối ngày, tổng hợp đơn mới, đơn đã xác nhận, đơn đã giao và đơn còn mở; đơn bị chặn do tín dụng, thiếu hàng, thiếu phê duyệt hoặc lỗi dữ liệu; số lượng đã xuất so với số lượng giao được xác nhận; đơn giao một phần; chứng từ tài chính liên quan; đơn hủy, trả hàng và điều chỉnh có liên kết chứng từ gốc.

### 9.2. Mua hàng

Tổng hợp yêu cầu mua mới và đang chờ phê duyệt; đơn mua đã phát hành và nhà cung cấp đã xác nhận; đơn mua đến hạn nhưng chưa giao; số lượng đặt, nhận và còn mở; hàng bị từ chối/cách ly; hóa đơn chưa đối chiếu và chênh lệch ba bên; đơn mua bị sửa/hủy và lý do.

### 9.3. Luân chuyển kho

Tổng hợp yêu cầu điều chuyển mới và được phê duyệt; số lượng đã xuất khỏi kho nguồn; số lượng đang vận chuyển; số lượng đã nhận tại kho đích; điều chuyển nhận thiếu, thừa, sai lô hoặc hư hỏng; giao dịch đang mở và thời gian đã chờ; chênh lệch tồn theo kho/vị trí cần điều tra.

### 9.4. Biên bản bàn giao ca

| Nội dung | Thông tin cần ghi |
|---|---|
| Thời gian và ca | Ngày, giờ bắt đầu/kết thúc |
| Trạng thái hệ thống | Ứng dụng, giao diện, tác vụ và hàng đợi |
| Giao dịch trọng yếu | Mã đơn/chứng từ và trạng thái hiện tại |
| Ngoại lệ mở | Mã sự cố, mức độ, ảnh hưởng |
| Hành động đã làm | Bằng chứng và kết quả |
| Việc tiếp theo | Người nhận, hạn và bước cần thực hiện |
| Quyết định cần xin | Người có thẩm quyền và thời điểm cần phản hồi |

Không bàn giao bằng câu “đang xử lý” mà không có mã giao dịch, người nhận và bước tiếp theo.

## 10. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong chu kỳ đầu |
|---|---|
| Nhân viên bán hàng | Nhập đơn chính xác, theo dõi xác nhận và phản hồi khách |
| Chủ sở hữu bán hàng | Xử lý ngoại lệ giá, tín dụng, cam kết giao và đơn trọng yếu |
| Nhân viên mua hàng | Theo dõi yêu cầu, đơn mua, xác nhận nhà cung cấp và lịch giao |
| Chủ sở hữu mua hàng | Phê duyệt, xử lý nhà cung cấp và chênh lệch thương mại |
| Nhân viên kho nguồn | Lấy hàng, xác nhận xuất và bàn giao điều chuyển |
| Nhân viên kho đích | Nhận, kiểm đếm, xác nhận nhập và ghi nhận chênh lệch |
| Quản lý kho | Đối chiếu tồn, phân công ca và xử lý ngoại lệ kho |
| Tài chính/kế toán | Kiểm tra chứng từ, hóa đơn, tài khoản và đối chiếu theo phạm vi |
| Đội ERP/IT | Theo dõi hệ thống, quyền, giao diện, tác vụ và lỗi kỹ thuật |
| Help desk/hỗ trợ | Tiếp nhận, phân loại, chuyển cấp và theo dõi sự cố |
| Quản lý vận hành/dự án | Điều phối ưu tiên, tháo gỡ liên phòng ban và báo cáo trạng thái |

Mỗi ngoại lệ cần một chủ sở hữu chịu trách nhiệm đến khi đóng. Có thể có nhiều nhóm phối hợp nhưng không nên để trách nhiệm chung chung khiến không ai theo dõi đến cùng.

## 11. Lộ trình theo dõi chu kỳ đầu

| Giai đoạn | Trọng tâm | Kết quả cần đạt |
|---|---|---|
| Ngày mở đầu | Xác nhận đăng nhập, quyền, kết nối, dữ liệu chủ và giao dịch đại diện | Các luồng có thể bắt đầu và lỗi chặn được nhận diện |
| Ngày 1–2 | Theo sát đơn bán, đơn mua và điều chuyển đầu tiên | Giao dịch đầu-cuối có bằng chứng và chủ sở hữu |
| Ngày 3–5 | Mở rộng khối lượng, xử lý lỗi lặp và đối chiếu cuối ngày | Tồn đọng giảm, sai lệch được phân loại |
| Tuần 2 | Theo dõi chu kỳ nhận hàng, giao hàng và hóa đơn | Các giao dịch có thời gian chờ và trạng thái rõ |
| Tuần 3–4 | Đánh giá xu hướng, chất lượng dữ liệu và mức tự chủ người dùng | Kế hoạch hỗ trợ được chuyển dần sang vận hành thường xuyên |

Lịch này là khung tham khảo. Chu kỳ mua hàng hoặc giao hàng có thể kéo dài hơn một tuần; không kết luận quy trình thất bại chỉ vì chưa đến ngày giao theo thỏa thuận. Cần đánh giá dựa trên mốc cam kết và trạng thái thực tế.

### 11.1. Điều kiện chuyển khỏi hỗ trợ tăng cường

Có thể xem xét chuyển sang vận hành thường xuyên khi:

- Các giao dịch trọng yếu đã hoàn tất đầu-cuối qua những chu kỳ phù hợp.
- Không còn lỗi nghiêm trọng chưa có phương án kiểm soát.
- Giao dịch tồn đọng có chủ sở hữu và hạn xử lý.
- Đối chiếu tồn kho, đơn hàng và chứng từ liên quan đạt tiêu chí đã thống nhất.
- Người dùng chủ chốt có thể thực hiện nghiệp vụ và xử lý ngoại lệ phổ biến.
- Help desk và đội vận hành tiếp nhận được hướng dẫn, quyền và hồ sơ.
- Báo cáo, dashboard và lịch họp vận hành được bàn giao.
- Các vấn đề còn lại có kế hoạch cải thiện được chủ sở hữu phê duyệt.

Việc chuyển giao cần có biên bản, danh sách vấn đề mở, mức độ ưu tiên, người nhận và thời hạn.

## 12. Ví dụ minh họa về điều phối ba luồng

Ví dụ giả định: một đơn bán yêu cầu 100 chiếc tại kho K1. ERP cho thấy kho K1 có 60 chiếc khả dụng; kho K2 có 50 chiếc khả dụng. Một đơn mua bổ sung 40 chiếc đã được nhà cung cấp xác nhận giao sau hai ngày.

Đội vận hành không nên coi 40 chiếc đang mua là hàng sẵn sàng giao. Chủ sở hữu bán hàng và kho có thể đánh giá điều chuyển 40 chiếc từ K2 sang K1, nhưng phải kiểm tra K2 có nhu cầu đã phân bổ hay không và thời gian vận chuyển có đáp ứng cam kết khách hàng không.

Nếu điều chuyển được phê duyệt:

- Kho K2 xuất 40 chiếc và ghi nhận trạng thái hàng đang vận chuyển theo cấu hình.
- Kho K1 chưa cộng 40 chiếc vào tồn khả dụng cho đến khi nhận và xác nhận.
- Khi K1 nhận đủ 40 chiếc, tồn khả dụng của K1 có thể tăng từ 60 lên 100, tùy các phân bổ khác.
- Đơn bán tiếp tục qua bước lấy hàng và giao theo quy trình.
- Đơn mua 40 chiếc vẫn được theo dõi riêng; khi nhà cung cấp giao, tổ chức nhận tại kho được chỉ định và cập nhật tồn theo chứng từ mua.

Ví dụ cho thấy cùng một mặt hàng có thể xuất hiện trong đơn bán, điều chuyển và đơn mua. Phải liên kết nhu cầu và chứng từ, đồng thời tránh cộng trùng hàng đang đi đường hoặc hàng đang mua vào tồn khả dụng. Số liệu thực tế phải lấy từ trạng thái ERP và được đối chiếu theo từng kho.

## 13. Danh sách kiểm tra thực hiện

### Đầu ca

- [ ] Đăng nhập và quyền của người trực hoạt động đúng.
- [ ] Kết nối, giao diện và tác vụ nền ở trạng thái dự kiến.
- [ ] Hàng đợi và giao dịch tồn từ ca trước đã được xem xét.
- [ ] Danh sách đơn bán, đơn mua và điều chuyển đến hạn đã có chủ sở hữu.
- [ ] Kho, thiết bị và nhân sự nhận/giao hàng sẵn sàng.

### Khi xử lý đơn bán

- [ ] Khách hàng, địa chỉ, mặt hàng, đơn vị, giá và điều khoản đúng.
- [ ] Tồn khả dụng được kiểm tra theo kho, vị trí, phân bổ và trạng thái.
- [ ] Ngày giao được xác nhận với năng lực đáp ứng.
- [ ] Chứng từ lấy hàng, xuất kho và giao hàng liên kết đúng.
- [ ] Đơn chờ hoặc thiếu hàng có người xử lý và thời hạn.

### Khi xử lý mua hàng

- [ ] Nhà cung cấp, mặt hàng, giá, số lượng, thuế và điều khoản đúng.
- [ ] Yêu cầu mua và đơn mua có phê duyệt phù hợp.
- [ ] Nhà cung cấp xác nhận đơn và ngày giao.
- [ ] Phiếu nhận phản ánh số lượng thực nhận và chất lượng.
- [ ] Chênh lệch được cách ly/ghi nhận và xử lý theo quy trình.
- [ ] Hóa đơn được đối chiếu theo quy tắc áp dụng.

### Khi luân chuyển kho

- [ ] Kho nguồn, kho đích, vật tư, lô/serial và số lượng đúng.
- [ ] Tồn khả dụng ở kho nguồn đủ.
- [ ] Điều chuyển được phê duyệt và có người bàn giao.
- [ ] Hàng đang vận chuyển được theo dõi.
- [ ] Kho đích ghi nhận số lượng thực nhận.
- [ ] Chênh lệch có bằng chứng và chủ sở hữu.
- [ ] Tồn hai đầu và hàng đang đi đường được đối chiếu.

### Cuối ca/cuối ngày

- [ ] Giao dịch hoàn tất và giao dịch còn mở được tổng hợp.
- [ ] Tồn kho và các giao dịch nhập/xuất/điều chuyển được đối chiếu.
- [ ] Đơn bán giao thiếu, đơn mua nhận thiếu và điều chuyển đang đi đường được liệt kê.
- [ ] Lỗi tích hợp và bản tin chờ có chủ xử lý.
- [ ] Sự cố được ghi mã, mức độ, ảnh hưởng và hạn.
- [ ] Ca sau nhận bàn giao rõ ràng.

## 14. Kết luận

Chu kỳ vận hành đầu tiên là phép kiểm chứng thực tế cho việc ERP đã được tiếp nhận trong hoạt động hằng ngày. Theo dõi cần đi từ từng chứng từ đến toàn bộ luồng bán hàng, mua hàng và luân chuyển kho; nhìn rõ trạng thái, thời gian chờ, trách nhiệm, dữ liệu liên kết và kết quả cuối.

Đơn bán phải gắn với tồn khả dụng và giao hàng; đơn mua phải theo dõi từ nhu cầu đến nhận hàng và đối chiếu; điều chuyển phải theo dõi cả kho nguồn, hàng đang đi đường và kho đích. Khi có ngoại lệ, cần giữ bằng chứng, xác định phạm vi, giao một chủ sở hữu và kiểm tra lại sau khắc phục. Việc bàn giao ca và đối chiếu cuối ngày giúp các giao dịch không bị bỏ quên giữa các nhóm.

Khi các luồng đầu tiên được xử lý ổn định, dữ liệu tồn và trạng thái chứng từ đáng tin cậy, người dùng có thể tự thực hiện công việc và đội vận hành tiếp nhận đầy đủ hồ sơ, tổ chức có cơ sở để giảm hỗ trợ tăng cường và chuyển sang nhịp vận hành thường xuyên.