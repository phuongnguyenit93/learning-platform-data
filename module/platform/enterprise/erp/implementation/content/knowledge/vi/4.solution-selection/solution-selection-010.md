# Đối chiếu báo giá theo cùng số người dùng, giao dịch, môi trường và chi phí rời hệ thống

## 1. Mục tiêu và vai trò trong lựa chọn giải pháp ERP

Trong quá trình **ERP_IMPLEMENTATION**, doanh nghiệp phải lựa chọn giải pháp có thể triển khai, tích hợp với hệ thống liên quan, kiểm soát dữ liệu và phân quyền, kiểm thử liên phòng ban, chuyển đổi an toàn và tiếp tục vận hành sau go-live. Giá chào của các nhà cung cấp là một đầu vào quan trọng, nhưng **hai báo giá chỉ so sánh được khi cùng đáp ứng một kịch bản nghiệp vụ, cùng mức sử dụng và cùng thời hạn phân tích**.

Ví dụ, gói A ghi “150 người dùng, bao gồm môi trường kiểm thử”, còn gói B ghi “100 người dùng, 60 người dùng đồng thời”. A có thể tính tài khoản được đặt tên (*named user*), B tính số phiên truy cập đồng thời (*concurrent user*); “môi trường kiểm thử” có thể chỉ là một sandbox dùng chung hoặc một môi trường UAT độc lập. Nếu chỉ xếp hai số tiền cạnh nhau, nhóm mua sắm có thể chọn nhầm phương án tưởng rẻ nhưng phải mua thêm quyền, dung lượng, môi trường và dịch vụ sau ký hợp đồng.

Sau bài học, người học có thể:

- Xây dựng **bộ giả định chuẩn để yêu cầu báo giá (pricing baseline)** gồm loại người dùng, số giao dịch, tải cao điểm, môi trường, phạm vi triển khai và mức hỗ trợ.
- Chuẩn hóa các mô hình tính phí khác nhau để so sánh có căn cứ, phân biệt giá niêm yết, giá chào ban đầu, chi phí bổ sung bắt buộc và tổng chi phí sở hữu (*total cost of ownership – TCO*).
- Tách rõ **chi phí rời hệ thống hiện tại** trong quá trình chuyển đổi và **chi phí thoát khỏi giải pháp ERP được chọn** trong tương lai, tránh phụ thuộc nhà cung cấp khó kiểm soát.
- Lập bảng đối chiếu, làm rõ chỗ chưa được báo giá, đánh giá rủi ro vượt mức sử dụng và chuyển kết quả vào quyết định mua sắm, hợp đồng, kế hoạch triển khai và nghiệm thu.

Trọng tâm của bài thuộc chương **Lựa chọn giải pháp**: thiết lập cách đối chiếu công bằng trước khi chốt nhà cung cấp. Đánh giá chi phí phải đi cùng kiểm tra đáp ứng nghiệp vụ, tích hợp, phân quyền, kiểm soát và khả năng hỗ trợ thực tế; phương án không đáp ứng điều kiện bắt buộc không trở nên phù hợp chỉ vì rẻ.

## 2. Vì sao “giá ERP” có thể khác nhau dù phục vụ cùng một doanh nghiệp?

Mỗi nhà cung cấp có thể chia gói và ghi đơn vị tính khác nhau:

| Thành phần | Cách chào giá thường gặp | Sai lệch dễ xảy ra khi so sánh |
|---|---|---|
| Quyền sử dụng | Theo người dùng được đặt tên, người dùng đồng thời, vai trò, phân hệ, doanh nghiệp hoặc gói tối thiểu. | Một gói tính 150 tài khoản; gói khác chỉ tính 100 quyền truy cập nghiệp vụ nhưng không bao gồm 50 tài khoản phê duyệt/xem. |
| Giao dịch và API | Theo đơn hàng, hóa đơn, dòng chứng từ, lượt gọi API, sự kiện, dung lượng xử lý hoặc bậc sử dụng. | Bên A đếm một đơn hàng; bên B tính từng dòng đơn và thêm lượt tích hợp. |
| Môi trường | Bao gồm production, tính riêng UAT, staging, development, đào tạo, dự phòng khôi phục thảm họa. | “Một môi trường test miễn phí” không có nghĩa là đủ môi trường kiểm thử và đào tạo cần chạy song song. |
| Hạ tầng và dữ liệu | Phí lưu trữ, sao lưu, phục hồi, mạng, quan sát vận hành, lưu lượng truyền, lưu trữ lịch sử. | Gói rẻ thiếu sao lưu, thời gian phục hồi hoặc dung lượng tăng theo năm. |
| Dịch vụ dự án | Cấu hình, tích hợp, di chuyển dữ liệu, UAT, quản lý dự án, đào tạo, hỗ trợ cutover. | Một báo giá chỉ có triển khai cơ bản; báo giá kia đã có diễn tập chuyển đổi và kiểm thử đầu cuối. |
| Hỗ trợ và duy trì | Theo giờ phục vụ, mức nghiêm trọng, phạm vi bảo hành, SLA, các đợt cập nhật. | Gói cơ bản chỉ hỗ trợ giờ hành chính trong khi doanh nghiệp vận hành nhiều ca. |
| Rời hệ thống | Phí trích xuất dữ liệu, chuyển đổi, vận hành song song, kết thúc hợp đồng, lưu trữ và xóa dữ liệu. | Nhà cung cấp báo chi phí sử dụng nhưng chưa nêu chi phí lấy dữ liệu ra khi chấm dứt. |

Phép so sánh đúng là **giá để doanh nghiệp nhận được cùng một kết quả và mức phục vụ**, với mọi loại trừ được nêu rõ. Không được tự coi mục “đã bao gồm” là tương đương nếu mô tả chức năng, ngưỡng hoặc SLA chưa rõ.

## 3. Thiết kế bộ giả định chuẩn trước khi nhận báo giá

Nhóm dự án, các chủ quy trình, kiến trúc sư giải pháp, an toàn thông tin, tài chính và mua sắm nên thống nhất một bộ tham chiếu, áp dụng cho tất cả nhà cung cấp. Bản tham chiếu phải có mã phiên bản, ngày ban hành, chủ sở hữu và nguyên tắc thay đổi.

### 3.1. Ví dụ bộ giả định chuẩn

Giả sử một doanh nghiệp phân phối triển khai ERP cho **tài chính, mua hàng, bán hàng và kho** tại hai pháp nhân, ba kho và hai ca vận hành. Các số liệu sau **chỉ để minh họa phương pháp**, không phải yêu cầu chuẩn hay giá thị trường.

| Nhóm tham số | Giả định thống nhất để hỏi giá | Điểm phải xác nhận với nhà cung cấp |
|---|---|---|
| Người dùng | 100 người thực hiện giao dịch, 20 người chủ yếu phê duyệt, 30 người chỉ xem; **150 người khác nhau**; đỉnh có thể 60 phiên đồng thời. | Quy tắc đếm người, loại vai trò, tài khoản tích hợp, tài khoản quản trị, quyền dùng nhiều phân hệ. |
| Giao dịch nghiệp vụ | 12.000 đơn bán/tháng; 38.000 dòng đơn bán/tháng; 18.000 chứng từ kế toán/tháng. | Đơn vị bị tính phí là header, line, lần gửi, chứng từ đã ghi sổ hay dung lượng xử lý? |
| Tích hợp | 1,2 triệu lượt gọi API/năm; kết nối CRM, website, dịch vụ hóa đơn và một hệ thống vận hành khác. | Lượt thành công/thất bại/gửi lại có bị tính phí? Giới hạn phút/giờ, khả năng tăng tải? |
| Tải cao điểm | Khả năng phục vụ lưu lượng đỉnh bằng hai lần tải trung bình trong những khoảng đã thống nhất. | Hiệu năng và khả năng tăng tải là cam kết đo được hay chỉ mô tả tiếp thị? |
| Môi trường | 1 production, 1 UAT, 1 môi trường đào tạo; có sao lưu và năng lực khôi phục thảm họa phù hợp yêu cầu. | Các môi trường có độc lập, đủ tài nguyên, tồn tại đồng thời và được cập nhật hay không? |
| Lưu trữ và phục hồi | Dung lượng sử dụng dự toán 2 TB ở thời điểm tham chiếu; chính sách lưu giữ, RPO và RTO phải xác nhận trong thiết kế. | Phí tăng dung lượng, số bản sao, vị trí lưu trữ, phạm vi sao lưu/khôi phục. |
| Dịch vụ triển khai | Fit–gap, cấu hình, 8 giao diện tích hợp, 6 đối tượng dữ liệu chuyển đổi, 2 lần diễn tập chuyển đổi, UAT liên phòng ban và hỗ trợ go-live theo phạm vi duyệt. | Số lần sửa, khối lượng ngoại lệ, tỷ lệ ngày công và điều kiện phát sinh phí. |
| Hỗ trợ | Kênh hỗ trợ theo mức ưu tiên, phạm vi giờ phục vụ và xử lý lỗi tích hợp được thống nhất. | Bảo hành, hỗ trợ ứng dụng, hosting, nền tảng tích hợp, ca ngoài giờ tách thế nào? |
| Thời gian so sánh | Ba năm sử dụng kể từ go-live; giá giả định không đổi để dễ đối chiếu. | Gia hạn, trượt giá, tỷ giá, tăng người dùng và tăng giao dịch phải phân tích thêm. |

Không phải mọi chỉ tiêu đều quy ra một con số duy nhất. Ví dụ số giao dịch/tháng cần có cả **đỉnh theo giờ và chu kỳ mùa vụ**; số người dùng cần phân theo **vai trò được cấp quyền**; dung lượng cần có **dự báo tăng trưởng**. Bản tham chiếu phải ghi rõ cách tính để nhà cung cấp nào cũng hiểu giống nhau.

### 3.2. Kênh gửi câu hỏi làm rõ

Gửi cùng một tệp giả định và cùng bộ câu hỏi cho tất cả bên tham gia đánh giá. Yêu cầu phản hồi bằng ba trạng thái:

- **Đã bao gồm:** nêu điều khoản/hạng mục cụ thể trong báo giá hoặc phụ lục.
- **Chưa bao gồm, có thể cung cấp:** nêu đơn giá, khối lượng, điều kiện kích hoạt và thời gian giao dịch vụ.
- **Không đáp ứng hoặc chưa xác minh:** mô tả chênh lệch, ràng buộc, bằng chứng cần kiểm tra và tác động tới triển khai.

Những câu trả lời “có thể hỗ trợ”, “dự kiến đủ” hoặc “tùy nhu cầu” chưa phải cam kết ngân sách. Trong bảng so sánh, phải đánh dấu **chưa chốt giá/chưa chốt phạm vi**, ghi người phụ trách và hạn làm rõ. Không tự gán chi phí bằng 0 cho hạng mục không xuất hiện trong báo giá.

## 4. Chuẩn hóa số người dùng và quyền sử dụng

### 4.1. Phân biệt các chỉ số dễ bị nhầm

- **Named user:** quyền gắn với người hoặc tài khoản định danh; cần biết điều kiện thu hồi, chuyển giao và tạm ngưng tài khoản.
- **Concurrent user:** số phiên/người truy cập đồng thời theo cách nhà cung cấp đo; 150 người được đào tạo không có nghĩa chỉ cần 60 quyền ở mọi tình huống.
- **Vai trò chức năng:** người tạo giao dịch, duyệt, báo cáo, tra cứu hoặc quản trị có thể có đơn giá/giới hạn khác nhau; cần xác minh nhóm quyền nào cho phép phê duyệt hay ghi sổ.
- **Tài khoản kỹ thuật và tích hợp:** robot, dịch vụ API, tài khoản chạy job hoặc tài khoản quản trị có thể thuộc loại license riêng.
- **Tài khoản bên ngoài:** nhà cung cấp, khách hàng hoặc đối tác dùng cổng thông tin có thể được đếm theo tenant, giao dịch hoặc người dùng.

Đơn vị tính là quy tắc **theo hợp đồng của từng sản phẩm**, nên không có phép biến đổi mặc định “một concurrent user bằng N named users”. Muốn quy đổi phải có dữ liệu tải sử dụng, mô hình phân quyền, thử nghiệm tải và xác nhận bằng văn bản từ nhà cung cấp.

### 4.2. Ma trận quyền phục vụ báo giá

| Nhóm | Số người riêng biệt | Công việc và quyền tối thiểu | Yêu cầu đối với báo giá |
|---|---:|---|---|
| Nhân viên nghiệp vụ | 100 | Tạo/sửa/ghi nhận chứng từ phù hợp vai trò. | Chỉ rõ module, quyền tạo giao dịch, quyền xem báo cáo liên quan. |
| Người phê duyệt | 20 | Xem hồ sơ, phê duyệt/từ chối, truy vết quyết định. | Chỉ rõ loại license phê duyệt và quyền đăng nhập qua web/mobile nếu cần. |
| Người xem | 30 | Tra cứu dashboard và báo cáo, không ghi sửa giao dịch. | Chỉ rõ có quyền đọc dữ liệu chi tiết, tải báo cáo và các giới hạn. |
| Quản trị/tích hợp | Tính bổ sung theo nhu cầu đã duyệt | Quản lý quyền, giám sát job, ứng dụng gọi API. | Nêu từng tài khoản có thu phí không và giới hạn cụ thể. |

Trong ví dụ, **150 là số người riêng biệt**, không phải tổng số vai trò nếu một người có nhiều vai trò. Nếu trưởng phòng vừa phê duyệt vừa xem báo cáo, chỉ đếm là một người trong tổng, rồi áp dụng chính sách license theo quyền cao nhất hoặc quy tắc khác được nhà cung cấp xác nhận. Không tự mua hai license cho cùng một người khi chưa cần.

### 4.3. Kiểm tra năng lực giờ cao điểm và tăng trưởng

Với mô hình tính theo phiên đồng thời, cần khảo sát đỉnh khi cuối kỳ kế toán, kiểm kê, xuất hàng đầu ca hoặc mở bán; đo cả số phiên, số tác vụ và thời gian phản hồi. Với mô hình named user, cần kiểm tra tác động của việc tăng chi nhánh và luân chuyển nhân sự. Trong cả hai trường hợp, hỏi rõ:

1. Ngưỡng nào làm phát sinh khoản mua thêm hoặc chuyển bậc gói?
2. Có mua bổ sung giữa kỳ được không; giá tính theo tháng, năm hay tính đủ kỳ?
3. Có giới hạn số đơn vị pháp nhân, kho, ngôn ngữ, vai trò phê duyệt hoặc đơn vị quản lý không?
4. Quyền có thay đổi khi nâng phiên bản hoặc chuyển sang gói khác không?
5. Tài khoản bị khóa, nghỉ việc, dịch vụ kết nối và môi trường không sản xuất được tính như thế nào?

Khi chưa xác minh được hai đề xuất cấp **quyền chức năng tương đương**, đừng xem chúng là cùng một đơn vị giá.

## 5. Chuẩn hóa khối lượng giao dịch, tích hợp và hiệu năng

### 5.1. Chốt định nghĩa giao dịch

“12.000 đơn hàng/tháng” có thể tương đương 12.000 giao dịch tính phí ở sản phẩm này nhưng thành **38.000 dòng đơn** hoặc nhiều sự kiện ở sản phẩm khác. Việc một đơn bị sửa, hủy, đồng bộ lại, chia lô giao hay phát hành nhiều hóa đơn có thể phát sinh đối tượng hoặc sự kiện tính phí riêng.

Trong bảng chuẩn cần quy định:

| Đối tượng đo | Định nghĩa cần khóa | Thử nghiệm hoặc bằng chứng |
|---|---|---|
| Đơn/chứng từ | Tính khi tạo, xác nhận, ghi sổ hay chỉ khi kết thúc? | Đối chiếu đơn bán, phiếu xuất, hóa đơn và chứng từ điều chỉnh. |
| Dòng giao dịch | Mỗi SKU/dòng kế toán hoặc mỗi dòng phát sinh trạng thái? | Tạo đơn nhiều dòng, sửa/hủy và kiểm tra chỉ số tính phí. |
| Lượt gọi API | Có tính thất bại, retry, polling, batch, webhook và API của môi trường UAT? | Xem chính sách đếm và thống kê từ ví dụ tích hợp. |
| Lưu lượng theo thời gian | Giới hạn mỗi giây/phút/giờ, hàng đợi, tải đỉnh và tốc độ xử lý. | Thử nghiệm tải theo kịch bản thực tế trước khi cam kết. |
| Lưu trữ | Tổng dữ liệu ứng dụng, tài liệu đính kèm, backup, nhật ký và vùng dữ liệu tạm. | Xem báo giá đơn giá vượt ngưỡng và thời gian giữ. |

Mỗi nhà cung cấp cần trả lời **số lượng đã bao gồm, cách tính vượt gói, đơn giá theo bậc, cơ chế giới hạn và cách báo động gần ngưỡng**. Đặc biệt, giới hạn cứng có thể chặn giao dịch ở thời điểm cao điểm; phí vượt gói có thể tạo biến động ngân sách. Hai rủi ro này cần đánh giá riêng.

### 5.2. Mô hình tính phí sử dụng

Với một đơn vị đo đã thống nhất, có thể dự toán theo kỳ:

```text
Sử dụng dự báo trong kỳ = sử dụng cơ sở × hệ số tăng trưởng × hệ số mùa vụ (nếu phù hợp)

Phí vượt gói = max(0, sử dụng được tính phí − ngưỡng bao gồm)
             × đơn giá vượt gói

Tổng phí sử dụng = phí gói cơ sở + phí vượt gói + phụ phí bậc/ngữ cảnh khác (nếu có)
```

Đây là công thức minh họa cho **giá tuyến tính trên phần vượt ngưỡng**. Nếu nhà cung cấp dùng bậc lũy tiến, mua block, phí tối thiểu hoặc tăng toàn bộ gói khi vượt mốc, phải dùng đúng biểu giá và ghi cách làm tròn, kỳ thanh toán.

Ví dụ: một gói bao gồm 1.000.000 lượt API/năm; doanh nghiệp dự kiến dùng 1.200.000 lượt và phí vượt là 0,0002 triệu VND/lượt (tương đương 200 VND/lượt). Phí vượt dự kiến là `(1.200.000 − 1.000.000) × 0,0002 = 40 triệu VND/năm`. Cần xác minh lượt retry từ lỗi tích hợp có được tính phí không; nếu bị tính, mô hình vận hành và dự báo phải bao gồm kịch bản gửi lại.

### 5.3. Thiết kế kịch bản tăng trưởng

Thay vì chỉ so sánh một ảnh chụp hiện tại, nên chuẩn hóa ba kịch bản:

- **Cơ sở:** khối lượng đã xác nhận từ nghiệp vụ, các đơn vị và tích hợp nằm trong phạm vi go-live.
- **Cao điểm:** thời kỳ khóa sổ, mùa bán hàng, kiểm kê hoặc ngày cao điểm với tải/độ trễ mục tiêu.
- **Tăng trưởng:** thêm người dùng, kho, pháp nhân, kênh bán hoặc tăng chứng từ trong các năm sau.

Nếu muốn phản ánh tăng trưởng 20% mỗi năm, số lượng năm thứ ba phải tính từ cùng gốc: `năm 3 = năm 1 × 1,2²`, không cộng 20% một lần rồi sử dụng mức đó cho mọi năm. Kịch bản tăng trưởng phải được áp dụng giống nhau cho các giải pháp.

## 6. Chuẩn hóa môi trường, hạ tầng và phạm vi vận hành

Một môi trường ERP chỉ hữu ích nếu đủ **mục đích, thời lượng, tài nguyên, quyền truy cập và dữ liệu kiểm thử**. Trong triển khai ERP, môi trường UAT để kiểm thử liên phòng ban và đối soát dữ liệu cần ổn định; môi trường đào tạo có thể cần chạy song song; môi trường production phải có cơ chế sao lưu, giám sát và khôi phục phù hợp.

| Môi trường hoặc dịch vụ | Cần ghi trong bộ giả định | Ví dụ điều kiện bắt buộc xác nhận |
|---|---|---|
| Production | Số tenant/instance, số pháp nhân, kho, quy mô dữ liệu, công suất và vị trí lưu trữ. | Tính sẵn sàng, giới hạn tải, phiên bản, phạm vi quản trị và trách nhiệm vận hành. |
| UAT | Có thể đồng thời thực hành kiểm thử liên phòng ban, diễn tập dữ liệu và duyệt nghiệp vụ. | Độc lập production, có dữ liệu mô phỏng đủ kịch bản, không bị tự xóa giữa UAT. |
| Đào tạo | Số lớp/đợt, số người đăng nhập, dữ liệu mô phỏng và khả năng làm mới. | Không làm hỏng kịch bản UAT và không dùng dữ liệu nhạy cảm thực tế thiếu kiểm soát. |
| Development/integration | Cấu hình, tích hợp, kiểm tra thay đổi trước khi chuyển lên UAT. | Có API, công cụ triển khai, đường kết nối và cơ chế phiên bản tương ứng. |
| Sao lưu/khôi phục thảm họa | RPO, RTO, mức sao lưu, vùng lưu, thời gian giữ và cách thử khôi phục. | Nhà cung cấp phân biệt backup với khả năng phục hồi toàn bộ hệ thống; thử khôi phục có bằng chứng. |
| Giám sát và bảo mật | Nhật ký, giám sát job, cảnh báo tích hợp, SSO/MFA, quyền tối thiểu, kiểm toán. | Chi phí tính thêm theo số bản ghi, dung lượng log, dịch vụ hoặc môi trường. |

**RPO** (*recovery point objective*) là mức mất dữ liệu tối đa chấp nhận khi khôi phục; **RTO** (*recovery time objective*) là mục tiêu thời gian phục hồi dịch vụ. Đừng đồng nhất “có sao lưu hằng ngày” với “khôi phục được trong hai giờ”; yêu cầu mức RPO/RTO phải được cơ quan quản trị rủi ro và chủ quy trình xác nhận theo tác động nghiệp vụ.

Kiểm tra thêm phí phát sinh khi duy trì UAT trong thời gian chuyển đổi dài hơn, phục hồi dữ liệu từ bản sao, mở rộng dung lượng, tải dữ liệu ra, cung cấp kết nối mạng riêng, kiểm thử hiệu năng hoặc sao chép dữ liệu production sang môi trường khác. Nếu môi trường được cấp miễn phí có thời hạn, phải đưa chi phí sau ngày hết ưu đãi vào năm tương ứng.

## 7. Xác định đầy đủ chi phí rời hệ thống

Cụm từ **“chi phí rời hệ thống”** có hai ý nghĩa khác nhau trong quyết định ERP. Cần ghi chúng thành **hai dòng độc lập** và kiểm tra để không tính trùng.

### 7.1. Rời hệ thống hiện tại để chuyển sang ERP mới

Đây là chi phí phát sinh trong kế hoạch triển khai và chuyển đổi (*cutover*), gồm:

1. **Trích xuất, làm sạch và chuyển dữ liệu:** công lấy dữ liệu từ phần mềm cũ, ánh xạ mã, chất lượng dữ liệu, công cụ chuyển và diễn tập.
2. **Đối soát:** kiểm tra số dư, công nợ, tồn kho, dữ liệu chủ và giao dịch mở; người ký xác nhận kết quả.
3. **Vận hành song song có kiểm soát:** phí duy trì phần mềm cũ, kết nối tạm, nhân sự theo dõi và cơ chế không hạch toán trùng trong giai đoạn chuyển tiếp.
4. **Chứng từ/lịch sử:** lưu trữ chỉ đọc, công cụ tra cứu, truy vết, phân quyền, thời hạn lưu theo chính sách và yêu cầu áp dụng.
5. **Ngừng hệ thống cũ:** chấm dứt giấy phép, dừng giao diện và tài khoản kỹ thuật, xác minh dữ liệu đã lưu, thu hồi quyền và xử lý điều khoản hợp đồng.

Một phần việc có thể đã nằm trong gói “di chuyển dữ liệu” của nhà tư vấn, nhưng không có nghĩa mọi dữ liệu và trách nhiệm của doanh nghiệp đều đã bao gồm. Ví dụ, tư vấn có thể nhập danh mục và số dư đã được làm sạch; doanh nghiệp vẫn phải chịu công kiểm kê, xác nhận công nợ và xử lý sai lệch. Cần chỉ rõ khối lượng đã chào và đơn vị chịu chi phí còn lại.

### 7.2. Có thể rời giải pháp ERP đã chọn trong tương lai hay không?

Để đánh giá nguy cơ phụ thuộc nhà cung cấp (*vendor lock-in*), doanh nghiệp cần biết khi hợp đồng hết hạn, tăng giá không chấp nhận được hoặc phải thay giải pháp khác, mình có thể lấy dữ liệu, chứng từ và cấu hình ra bằng cách nào.

| Nhóm chi phí / điều kiện | Câu hỏi bắt buộc trong RFP và hợp đồng |
|---|---|
| Quyền sở hữu và truy cập dữ liệu | Doanh nghiệp có quyền lấy toàn bộ dữ liệu thuộc phạm vi của mình khi chấm dứt? Trong bao lâu và ai hỗ trợ? |
| Định dạng và khả năng tái sử dụng | Dữ liệu xuất ra là CSV, JSON, API, bản sao được mô tả hay định dạng sở hữu độc quyền? Có tài liệu lược đồ, khóa, lịch sử trạng thái không? |
| Phạm vi trích xuất | Bao gồm dữ liệu chủ, giao dịch, chứng từ đính kèm, lịch sử phê duyệt, nhật ký cần giữ, cấu hình và ánh xạ tích hợp nào? |
| Phí và tốc độ xuất | Đơn giá theo GB, theo yêu cầu, theo giờ chuyên gia, thời gian cấp dữ liệu, giới hạn tốc độ API, phí mạng ra ngoài? |
| Chuyển giao sang hệ thống mới | Có hỗ trợ giải thích cấu trúc, đối soát, thử nghiệm trích xuất và cùng vận hành trong khoảng chuyển giao? |
| Chấm dứt và gia hạn | Có thời hạn báo trước, phí hủy trước hạn, phí duy trì tra cứu, thời gian gia hạn ngắn và khả năng giữ hệ thống chỉ đọc? |
| Bảo mật và kết thúc | Quy trình xác nhận giao dữ liệu, thu hồi tài khoản, thời điểm xóa dữ liệu, chứng nhận xóa theo thỏa thuận và ngoại lệ lưu giữ bắt buộc? |

Một **điều khoản thoát khỏi hệ thống** (*exit clause*) nên xác định cơ chế bàn giao dữ liệu và hỗ trợ chuyển đổi có thể đo được, bao gồm quyền kiểm tra một lần xuất thử. Trường hợp nhà cung cấp từ chối báo phí hoặc chỉ nói “sẽ hỗ trợ”, chi phí này phải là **rủi ro chưa định giá**, không phải 0 đồng.

Không tự định giá toàn bộ một dự án thay ERP trong tương lai nếu chưa có phạm vi cụ thể. Có thể so sánh **một kịch bản rời hệ thống chuẩn**: xuất dữ liệu tới ngày chấm dứt, giữ quyền đọc trong một khoảng định trước, hỗ trợ chuyển giao được mô tả, kiểm tra đối soát và xóa dữ liệu sau thời hạn được thống nhất. Các khoản bắt buộc tính theo hợp đồng và khoản ước lượng nội bộ phải tách riêng.

## 8. Từ báo giá thô đến bảng đối chiếu chuẩn hóa

### 8.1. Phân biệt bốn mức giá

1. **Giá chào ban đầu:** tổng trên trang đầu báo giá, gắn với giả định của từng nhà cung cấp.
2. **Giá đã chuẩn hóa:** cộng các hạng mục thiếu để cùng đáp ứng bộ giả định chuẩn về quyền, giao dịch, môi trường, triển khai, SLA và hỗ trợ.
3. **TCO theo kỳ:** tổng đầu tư ban đầu và các phí duy trì theo từng năm trong chân trời phân tích đã thống nhất, với giả định thời điểm, tỷ giá, thuế và tăng trưởng ghi rõ.
4. **Kịch bản rời hệ thống:** chi phí và điều kiện khi kết thúc hoặc chuyển giải pháp; báo riêng, hoặc cộng vào TCO khi giả định thực sự có sự kiện rời ở cuối kỳ phân tích.

Đừng lấy phí một lần của bên A cộng với phí một năm của bên B. Đừng đối chiếu phí có VAT của bên A với phí trước VAT bên B. Cũng không nên lấy giá trọn gói có bảo trì của một bên so với giá chưa có bảo trì bên kia.

### 8.2. Cách lập bảng phân biệt phạm vi đã bao gồm và chi phí bổ sung

Một mẫu bảng đối chiếu nên có các cột sau:

| Cột | Ý nghĩa |
|---|---|
| Requirement ID / Baseline version | Mã nhu cầu và phiên bản bộ giả định dùng cho tất cả nhà cung cấp. |
| Quy mô chuẩn / thời gian | Ví dụ 100 giao dịch viên + 20 phê duyệt + 30 chỉ xem; 1,2 triệu API/năm; 3 năm. |
| Phạm vi A / phạm vi B | Mô tả định lượng nhà cung cấp thực sự giao, trích dẫn dòng báo giá/phụ lục. |
| A đã bao gồm? / B đã bao gồm? | Có, một phần, chưa, hoặc chờ làm rõ; không đánh dấu “có” nếu không đủ điều kiện. |
| Chi phí bổ sung A / B | Cách tính phần thiếu để đạt cùng baseline; ghi năm/kỳ áp dụng. |
| Nguồn báo giá / bằng chứng | Mã đề xuất, phiên bản, ngày, email làm rõ có xác nhận và điều khoản liên quan. |
| Chủ xác nhận / rủi ro còn mở | Ai xác minh nghiệp vụ, kỹ thuật, tài chính, pháp lý và khi nào phải chốt? |

Mọi khoản chênh lệch cần gắn **loại dòng**: `one-time`, `annual recurring`, `usage-based`, `conditional`, `exit`. Cột “chưa định giá” phải được giữ riêng cho rủi ro tài chính còn mở. **Không dùng số 0 để che một hạng mục bắt buộc chưa có đơn giá.**

## 9. Ví dụ đối chiếu hai báo giá ERP

Giả sử hai nhà cung cấp A và B đều chứng minh được rằng giải pháp đáp ứng nghiệp vụ tài chính, bán hàng, mua hàng, kho; có thể thực hiện tám kết nối, sáu đối tượng dữ liệu chuyển đổi, hai lần diễn tập và các kiểm thử liên phòng ban theo cùng kịch bản. Hai bên đã làm rõ cách cấp quyền cho **150 người theo ma trận vai trò** tại mục 4. Đơn vị tiền trong các bảng là **triệu VND, trước thuế**; mọi con số là **giả định học tập** và không phản ánh giá hoặc cam kết của sản phẩm thực tế.

### 9.1. Giá chào ban đầu và phần thiếu của B

| Khoản mục | A đã chào cho baseline | B chào ban đầu | B cần bổ sung để đạt baseline |
|---|---:|---:|---:|
| Khởi tạo và triển khai (một lần) | 420 | 340 | 0 |
| License đủ 150 người/vai trò (mỗi năm) | 250 | 260 | 0 |
| Production và DR tương đương (mỗi năm) | 70 | 55, chỉ production | 25/năm cho DR |
| UAT và môi trường đào tạo (mỗi năm) | 50 | 20, chỉ UAT giới hạn | 25/năm cho môi trường đào tạo và năng lực bổ sung |
| Sản lượng giao dịch/API cùng baseline (mỗi năm) | 40 | 35, dưới ngưỡng yêu cầu | 45/năm để đạt sản lượng chuẩn |
| Mức hỗ trợ đã thống nhất (mỗi năm) | 45 | 35, giờ/phạm vi hạn chế | 15/năm nâng lên mức yêu cầu |

Điều kiện kiểm tra: toàn bộ phần bổ sung của B được nhà cung cấp **giả định đã báo giá và xác nhận bằng văn bản** trong tình huống này. Nếu một dòng chỉ là ước lượng nội bộ, phải đánh dấu chưa được cam kết; không được trình tổng chuẩn hóa như giá hợp đồng chắc chắn. Các hạng mục triển khai đã giả định cùng phạm vi; trong thực tế phải kiểm tra cả số lần diễn tập, công di chuyển dữ liệu, giờ đào tạo, sửa tích hợp và hỗ trợ go-live.

### 9.2. Tính tổng chuẩn hóa theo ba năm

Đặt giả định đơn giản: go-live là đầu năm sử dụng thứ nhất; phí triển khai chi một lần, toàn bộ phí duy trì trả cho ba năm, không tăng giá, không chiết khấu dòng tiền và chưa tính tăng trưởng. Quyết định so sánh sau có thể được cập nhật khi có dữ liệu khác.

| Khoản mục | Giải pháp A | Giải pháp B sau chuẩn hóa |
|---|---:|---:|
| Chi phí triển khai một lần | 420 | 340 |
| License/năm | 250 | 260 |
| Production + DR/năm | 70 | 80 (= 55 + 25) |
| UAT + đào tạo/năm | 50 | 45 (= 20 + 25) |
| Sản lượng giao dịch/API/năm | 40 | 80 (= 35 + 45) |
| Hỗ trợ/năm | 45 | 50 (= 35 + 15) |
| **Tổng duy trì một năm** | **455** | **515** |
| Tổng duy trì ba năm | 1.365 | 1.545 |
| **TCO sử dụng ba năm, chưa có sự kiện rời ERP** | **1.785** | **1.885** |

Kiểm tra phép tính:

```text
TCO_A(3 năm) = 420 + 3 × (250 + 70 + 50 + 40 + 45)
             = 420 + 3 × 455 = 1.785 triệu VND

TCO_B(3 năm) = 340 + 3 × (260 + 80 + 45 + 80 + 50)
             = 340 + 3 × 515 = 1.885 triệu VND

Chênh lệch B − A = 1.885 − 1.785 = 100 triệu VND
```

Nếu chỉ xem **giá chào ban đầu** của B theo phạm vi thiếu, số ghi trên báo giá là `340 + 3 × (260 + 55 + 20 + 35 + 35) = 1.555 triệu VND`. Khi bổ sung DR, đào tạo, sản lượng và hỗ trợ, B tăng thêm `3 × (25 + 25 + 45 + 15) = 330 triệu VND`, thành **1.885 triệu VND**. B có phí khởi tạo thấp hơn A **80 triệu VND**, nhưng sau chuẩn hóa lại có TCO ba năm **cao hơn A 100 triệu VND**.

### 9.3. Thêm kịch bản chi phí rời giải pháp

Giả sử trong kịch bản thoát khỏi ERP ở cuối năm thứ ba, chi phí đã ước lượng và xác minh phạm vi gồm trích xuất dữ liệu, hỗ trợ chuyển giao, đối soát, thời hạn duy trì chỉ đọc và kết thúc hợp đồng là **70 triệu VND với A** và **120 triệu VND với B**. Đây là giả định so sánh, chưa phải dự báo doanh nghiệp chắc chắn thay ERP sau ba năm.

| Kịch bản | A | B |
|---|---:|---:|
| TCO sử dụng ba năm, không rời hệ thống | 1.785 | 1.885 |
| Chi phí rời ERP cuối năm thứ ba, nếu xảy ra | 70 | 120 |
| **Tổng trong kịch bản có rời cuối năm thứ ba** | **1.855** | **2.005** |

Chênh lệch trong **kịch bản có rời** là `2.005 − 1.855 = 150 triệu VND`. Nếu dự án dự kiến tiếp tục sử dụng ERP sau năm ba, **không được tự động ghi chi phí rời vào kế hoạch dòng tiền ba năm**. Có thể trình kịch bản rời bên cạnh TCO sử dụng và phân tích mức độ phụ thuộc nhà cung cấp. Nếu tính giá trị hiện tại ròng, phải thống nhất suất chiết khấu và lịch trả tiền theo từng năm, áp dụng giống nhau cho hai bên.

### 9.4. Đánh giá bổ sung ngoài giá

Sau chuẩn hóa vẫn cần xác minh A và B đạt các điều kiện chức năng/kỹ thuật tối thiểu. Có thể dùng ma trận đánh giá chung với các tiêu chí có bằng chứng: fit–gap, kiến trúc tích hợp, mô hình phân quyền và phân nhiệm, truy vết kiểm soát, khả năng di chuyển/đối soát, đáp ứng tải đỉnh, SLA, kế hoạch chuyển đổi và năng lực nhà cung cấp. Chi phí thấp hơn chỉ tạo lợi thế khi phương án vượt qua các điều kiện bắt buộc.

Đồng thời cần tính **chi phí rời hệ thống cũ** trong kế hoạch dự án: phí xuất dữ liệu, vận hành song song, lưu chứng từ và ngừng phần mềm kế toán hoặc WMS cũ. Nếu các khoản đó giống nhau giữa A và B, có thể trình như chi phí chung nhưng vẫn phải đưa vào tổng ngân sách dự án; nếu khác nhau vì cơ chế chuyển dữ liệu, phải phân bổ cho đúng từng phương án.

## 10. Độ nhạy của kết quả: tránh quyết định dựa trên một con số cố định

Khi chọn ERP nhiều năm, các biến ảnh hưởng lớn thường là tăng quyền truy cập, số chứng từ/API, số môi trường đồng thời, thời gian triển khai và thời hạn hỗ trợ. Có thể tạo bảng độ nhạy:

| Kịch bản | Dữ liệu phải thay đổi ở cả hai bên | Tác động cần quan sát |
|---|---|---|
| Tăng người dùng 20% năm thứ hai | Tăng từng loại vai trò, kiểm tra bậc license và phí cấp thêm trong kỳ. | Giải pháp có ngưỡng nhảy gói có thể tăng mạnh hơn giá mỗi tài khoản. |
| API tăng từ 1,2 lên 1,8 triệu lượt/năm | Dùng đúng chính sách tính lượt, retry, phí vượt gói/giới hạn hệ thống. | Chi phí sử dụng biến động và nguy cơ bị throttling ở cao điểm. |
| Chạy UAT và đào tạo thêm ba tháng | Kiểm tra giá môi trường theo tháng, tối thiểu chu kỳ thanh toán và lưu dữ liệu. | Phí môi trường/test và chuyên gia có thể tăng dù ngày go-live chưa thay đổi. |
| Hỗ trợ ngoài giờ trong kỳ khóa sổ | Thêm ca trực, giờ phản hồi và trách nhiệm hệ thống tích hợp. | Chi phí SLA và phí trực nhà cung cấp bổ sung. |
| Kết thúc hợp đồng sớm | Điều khoản báo trước, thanh toán kỳ còn lại, quyền xuất dữ liệu và phí lưu chỉ đọc. | Tăng rủi ro rời hệ thống hoặc khiến kế hoạch chuyển đổi khó khả thi. |

Không tự cộng tất cả kịch bản độc lập thành một dự báo duy nhất. Nếu mô phỏng kịch bản tổng hợp, ghi rõ các điều kiện cùng xảy ra. Mỗi thay đổi trong giả định phải được áp dụng **cho cả A và B**; không được tăng tải ở một bên nhưng giữ tải ban đầu ở bên kia.

## 11. Từ bảng đối chiếu sang lựa chọn giải pháp và hợp đồng

### 11.1. Trình tự thực hiện đề xuất

1. **Xác nhận phạm vi nghiệp vụ:** sơ đồ quy trình, fit–gap trọng yếu, phân hệ, pháp nhân, kho, người dùng, tích hợp và thời hạn triển khai.
2. **Lập baseline phiên bản 1.0:** ma trận người dùng/vai trò, khối lượng giao dịch và API, đỉnh tải, môi trường, hỗ trợ, dữ liệu và trường hợp rời hệ thống.
3. **Yêu cầu báo giá cùng cấu trúc:** chi phí một lần, định kỳ, theo mức sử dụng, chi phí phụ thuộc điều kiện và chi phí chấm dứt; cùng loại thuế/tiền tệ và mốc thời gian.
4. **Đối chiếu từng dòng:** hạng mục có/không, khác biệt số lượng, giới hạn, phạm vi nghiệm thu; gửi câu hỏi làm rõ cho từng nhà cung cấp theo cách nhất quán.
5. **Chuẩn hóa và kiểm tra phép tính:** tính mức thiếu, phí vượt gói, phí hàng năm và TCO; tách riêng các dòng chưa xác nhận đơn giá.
6. **Kiểm tra điều kiện bắt buộc:** nghiệp vụ, phân quyền, bảo mật, dữ liệu, tích hợp, hiệu năng, thử nghiệm và hỗ trợ; lập danh sách rủi ro và phương án xử lý.
7. **Phân tích nhạy và rời hệ thống:** ít nhất một kịch bản tăng sử dụng, trì hoãn triển khai và thoát hợp đồng.
8. **Phê duyệt và đưa vào hợp đồng:** danh mục quyền, mức sử dụng, số môi trường, SLA, trách nhiệm di chuyển/đối soát và nghĩa vụ hỗ trợ khi rời hệ thống; thiết lập mốc nghiệm thu và thanh toán.

Nhà tài trợ và ban chỉ đạo phê duyệt lựa chọn theo thẩm quyền. Chủ quy trình ký xác nhận phạm vi chức năng; kiến trúc sư và CNTT xác nhận môi trường, hiệu năng, dữ liệu, phân quyền và tích hợp; tài chính kiểm tra TCO và ngân sách; mua sắm/pháp chế kiểm tra hợp đồng, giá gia hạn và điều khoản rời hệ thống. Mọi lựa chọn đều cần lưu phiên bản báo giá và văn bản làm rõ làm **dấu vết quyết định**.

### 11.2. Các điều khoản nên chuyển nguyên vào phụ lục hợp đồng

| Chủ đề | Nội dung cần ghi thành cam kết đo được |
|---|---|
| Người dùng | Số lượng và nhóm quyền theo vai trò, quy tắc đếm, phí thêm người, điều kiện chuyển/thu hồi license. |
| Giao dịch và API | Ngưỡng bao gồm theo kỳ, đơn vị đếm, cách tính gửi lại, giới hạn tải, biểu phí vượt ngưỡng và cảnh báo. |
| Môi trường | Số instance, mục đích, dung lượng, thời hạn đồng thời, quyền làm mới dữ liệu, chính sách sao lưu/khôi phục. |
| Dịch vụ triển khai | Phạm vi fit–gap, tích hợp, đối tượng dữ liệu, số lần diễn tập, hỗ trợ UAT và cutover, tiêu chí nghiệm thu. |
| Hỗ trợ | Giờ phục vụ, mức ưu tiên, thời gian phản hồi/khôi phục, chuyển cấp, trách nhiệm với lỗi liên hệ thống và thời hạn hypercare. |
| Điều chỉnh giá | Bậc giá, điều kiện tăng giá, giới hạn tăng khi gia hạn, thời hạn cố định và tỷ giá nếu hợp đồng ngoại tệ. |
| Rời hệ thống | Quyền xuất dữ liệu, định dạng và thời hạn, giá hỗ trợ chuyển giao, quyền đọc sau kết thúc, xóa dữ liệu, phí chấm dứt. |
| Phí phát sinh | Quy trình đề nghị và phê duyệt thay đổi, đơn giá ngày công, ngưỡng cần chấp thuận, giới hạn chi không được tự động vượt. |

Với dự án chuyển đổi hệ thống, kết quả thương thảo phải gắn **mốc nghiệm thu nghiệp vụ**: không chỉ bàn giao phần mềm mà phải chạy được kiểm thử đầu cuối, đối soát dữ liệu, xác nhận quyền theo vai trò, diễn tập khôi phục theo mức đã cam kết và bàn giao hỗ trợ vận hành. Điều khoản trả phí nên phản ánh đầu ra, bằng chứng chấp nhận và trách nhiệm sửa sai.

## 12. Những lỗi đối chiếu báo giá cần tránh

| Lỗi thường gặp | Hậu quả | Cách xử lý |
|---|---|---|
| So sánh giá “mỗi người dùng” mà không kiểm tra loại quyền. | Người phê duyệt hoặc người xem không dùng được chức năng cần thiết; phải mua thêm license. | Lập ma trận vai trò và yêu cầu xác nhận quyền sử dụng trên từng dòng báo giá. |
| Dùng số đơn hàng để thay cho số dòng hoặc lượt API. | Vượt bậc tính phí hoặc giới hạn tốc độ ngay khi go-live. | Quy định đối tượng đo, kịch bản retry và đỉnh tải. |
| Chỉ chào production. | Không có môi trường ổn định cho UAT, đào tạo hoặc diễn tập di chuyển dữ liệu. | Chốt danh mục môi trường tồn tại đồng thời và phí theo kỳ. |
| Xem mục chưa báo giá là miễn phí. | TCO thiếu khoản bắt buộc, thương thảo bị động sau khi chọn bên cung cấp. | Đánh dấu “chưa chốt”, lấy báo giá bổ sung hoặc đưa ra rủi ro cần xử lý trước phê duyệt. |
| Quên chi phí rời phần mềm cũ. | Thiếu kinh phí trích xuất, lưu lịch sử, vận hành song song và dừng hệ thống. | Lập kế hoạch cutover và lưu trữ có chi phí, chủ trách nhiệm, mốc hoàn thành. |
| Bỏ qua quyền xuất dữ liệu khỏi ERP mới. | Phụ thuộc nhà cung cấp và không đo được chi phí rời khi hết hợp đồng. | Yêu cầu phụ lục exit, định dạng xuất, phí và kiểm tra xuất thử. |
| So giá ba năm nhưng không thống nhất ngày bắt đầu/kết thúc phí. | Tính trùng phí năm đầu, bỏ sót thời gian triển khai hoặc bỏ phí gia hạn. | Lập lịch năm 0/năm 1–3, gắn mốc thanh toán và nguyên tắc ghi nhận. |
| Chọn phương án TCO thấp nhưng không kiểm tra năng lực bắt buộc. | Hệ thống không đáp ứng quy trình kho, kiểm soát kế toán hoặc bảo mật. | Áp cổng điều kiện bắt buộc trước khi so điểm và tổng giá. |

## 13. Bài tập áp dụng

Một doanh nghiệp đã ban hành bộ giả định chuẩn về người dùng, giao dịch, production, DR, UAT, đào tạo và hỗ trợ. Hai nhà cung cấp C và D đều đáp ứng được nghiệp vụ, kiến trúc tích hợp và kế hoạch chuyển đổi khi tính đủ các hạng mục. Mọi số dưới đây là **triệu VND trước thuế**, giá một lần hoặc theo năm, giả định cố định trong **ba năm sử dụng**; chưa có tăng trưởng hoặc chiết khấu.

**Báo giá C:** triển khai 300 (một lần); mỗi năm license 240, production + DR 65, UAT + đào tạo 30, giao dịch/API 45, hỗ trợ 40. Nếu rời ERP ở cuối năm ba theo kịch bản chuẩn, chi phí rời giả định là 95.

**Báo giá D ban đầu:** triển khai 270; mỗi năm license 230, production chưa gồm DR 40, chưa có môi trường UAT + đào tạo 0, giao dịch/API dưới ngưỡng 20, hỗ trợ cơ bản 20. Báo giá bổ sung để đạt baseline là DR 25/năm, UAT + đào tạo 35/năm, sản lượng giao dịch/API 40/năm và nâng cấp hỗ trợ 30/năm. Chi phí rời ERP giả định ở cuối năm ba là 150.

Hãy tính và giải thích:

1. Tổng phí duy trì một năm sau chuẩn hóa của C và D.
2. TCO ba năm **không giả định rời ERP**, chênh lệch giữa hai phương án.
3. Tổng chi phí trong **kịch bản rời ERP cuối năm ba**, chênh lệch giữa hai phương án.
4. Nếu một hạng mục của D mới “dự kiến có thể cung cấp” nhưng chưa báo giá, bảng so sánh cần ghi tình trạng gì trước khi trình phê duyệt?
5. Nêu ba điều khoản cần xác nhận với nhà cung cấp để tránh chênh lệch sau khi ký hợp đồng.

### Đáp án để tự đối chiếu

| Chỉ tiêu | C | D |
|---|---:|---:|
| Duy trì một năm | 240 + 65 + 30 + 45 + 40 = **420** | 230 + (40 + 25) + (0 + 35) + (20 + 40) + (20 + 30) = **440** |
| TCO ba năm, không rời | 300 + 3 × 420 = **1.560** | 270 + 3 × 440 = **1.590** |
| Chi phí rời giả định | **95** | **150** |
| Tổng nếu rời cuối năm ba | 1.560 + 95 = **1.655** | 1.590 + 150 = **1.740** |

Sau chuẩn hóa, D có TCO sử dụng ba năm **cao hơn 30 triệu VND**; trong kịch bản rời ở cuối năm ba, D **cao hơn 85 triệu VND**. D có giá triển khai ban đầu thấp hơn nhưng không đồng nghĩa có chi phí vòng đời thấp hơn. Nếu hạng mục bổ sung chưa có báo giá được xác nhận, phải ghi “chưa định giá/chờ làm rõ”, chỉ trình con số là ước tính có điều kiện và xin làm rõ trước khi chốt hợp đồng. Ba điều khoản tiêu biểu: **quy tắc license và tăng người dùng; định nghĩa giao dịch/API và phí vượt mức; phạm vi môi trường, sao lưu/khôi phục, SLA và điều kiện xuất dữ liệu khi kết thúc**.

## 14. Checklist bàn giao kết quả so sánh báo giá

- [ ] Bộ giả định chuẩn có phiên bản, ngày chốt, người sở hữu và được áp dụng giống nhau cho tất cả nhà cung cấp chưa?
- [ ] Đã đếm đúng người **duy nhất** theo vai trò, quyền dùng nhiều phân hệ, tài khoản kỹ thuật và mức đồng thời cao điểm chưa?
- [ ] Đã định nghĩa đơn vị giao dịch, lượt API, giới hạn tốc độ, tải mùa vụ, tăng trưởng và biểu phí vượt ngưỡng chưa?
- [ ] Đã quy định đủ production, UAT, đào tạo, DR/backup, lưu trữ, quyền truy cập và thời gian duy trì môi trường chưa?
- [ ] Đã kiểm tra cùng phạm vi fit–gap, tích hợp, di chuyển/đối soát dữ liệu, UAT, đào tạo, cutover và hỗ trợ sau go-live chưa?
- [ ] Đã tính riêng chi phí rời **hệ thống cũ** và kịch bản rời **ERP mới**; làm rõ quyền xuất và phí kết thúc hợp đồng chưa?
- [ ] Bảng đối chiếu có nguồn báo giá, tình trạng bao gồm, phần bổ sung, dòng chưa định giá, giả định thuế/tiền tệ và kỳ chi chưa?
- [ ] Phép tính TCO theo kỳ, kịch bản tăng trưởng và kịch bản rời hệ thống đã được tài chính kiểm tra chưa?
- [ ] Các điều kiện bắt buộc về nghiệp vụ, phân quyền, tích hợp, dữ liệu, hiệu năng và hỗ trợ đã có bằng chứng xác minh chưa?
- [ ] Người có thẩm quyền đã ký nhận lựa chọn và các giả định, giới hạn, mức giá, SLA, nghiệm thu cùng nghĩa vụ rời hệ thống đã được chuyển vào hợp đồng chưa?

**Đầu ra cần đạt:** một bảng đối chiếu có thể truy vết từ bộ giả định chuẩn đến từng dòng báo giá, chỉ rõ phần đã gồm, phần bắt buộc bổ sung, TCO theo kỳ, kịch bản rời hệ thống và mọi rủi ro chưa định giá. Khi so sánh được **cùng quyền sử dụng, cùng sản lượng, cùng môi trường, cùng phạm vi triển khai và cùng điều kiện kết thúc**, doanh nghiệp mới có cơ sở kinh tế đáng tin cậy để lựa chọn giải pháp ERP và thương thảo hợp đồng.
