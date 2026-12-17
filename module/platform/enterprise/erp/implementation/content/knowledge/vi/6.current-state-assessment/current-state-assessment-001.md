# Thu thập quy trình, biểu mẫu, chính sách và báo cáo đang dùng

## 1. Mục tiêu khảo sát hiện trạng trong triển khai ERP

**Khảo sát hiện trạng (current-state assessment)** là quá trình xác định doanh nghiệp đang thực sự vận hành như thế nào: công việc bắt đầu từ đâu, ai làm, dựa vào quy định nào, nhập hoặc xuất dữ liệu gì, sử dụng biểu mẫu nào và dựa trên báo cáo nào để quản lý. Điểm xuất phát có thể là tài liệu đã ban hành, nhưng kết luận phải được xác minh bằng phỏng vấn, quan sát và chứng từ/giao dịch đại diện.

Bài học thuộc chương **Khảo sát hiện trạng** của dịch vụ **ERP_IMPLEMENTATION**. Phạm vi dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành, cùng việc tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khảo sát đầy đủ các quy trình, biểu mẫu, chính sách và báo cáo hiện hành tạo căn cứ cho thiết kế quy trình đích, phân tích fit–gap, kiểm soát quyền, lập kế hoạch chuyển đổi dữ liệu và xây dựng kịch bản kiểm thử ERP.

Sau bài học, người học có thể:

- Xây dựng kế hoạch và danh mục tài liệu khảo sát theo phòng ban, luồng nghiệp vụ và đơn vị vận hành.
- Thu thập, lập bản đồ **as-is** và kiểm chứng các quy trình thực tế, kể cả ngoại lệ, thao tác thủ công và công việc ngoài hệ thống.
- Lập danh mục biểu mẫu, chứng từ, chính sách và báo cáo với nguồn, phiên bản, người sở hữu, dữ liệu và kiểm soát liên quan.
- Phân biệt nội dung **đã được ban hành**, **đang được áp dụng**, **không còn hiệu lực** và **chưa được xác minh**.
- Đóng gói kết quả khảo sát thành bộ hồ sơ có thể truy vết để bước thiết kế/fit–gap sử dụng.

**Nguyên tắc trọng tâm:** không suy diễn "quy trình trên giấy" là "quy trình đang thực hiện". Khảo sát phải ghi nhận cả cách làm được phê duyệt lẫn cách làm thực tế, cùng lý do chênh lệch và mức độ rủi ro. Mục tiêu của giai đoạn này là hiểu rõ hiện trạng; quyết định thay đổi thuộc các bước thiết kế và phê duyệt sau đó.

## 2. Phạm vi khảo sát: bốn lớp tài liệu gắn với vận hành

| Lớp | Cần thu thập những gì? | Câu hỏi kiểm chứng |
|---|---|---|
| **Quy trình** | Lưu đồ, thủ tục tác nghiệp (SOP), hướng dẫn công việc, danh sách bước, vai trò và phê duyệt | Ai khởi tạo? Điều kiện chuyển bước? Xử lý ngoại lệ? Công việc nào thực hiện ngoài hệ thống? |
| **Biểu mẫu/chứng từ** | Đề nghị, đơn hàng, phiếu nhập/xuất, hóa đơn, biên bản, file Excel, email mẫu và tệp nhập dữ liệu | Ai lập, ai ký, dữ liệu đến từ đâu, định dạng nào, lưu ở đâu, có bản điện tử tương đương không? |
| **Chính sách/quy định** | Quy chế mua sắm, hạn mức phê duyệt, hạch toán, định giá, kiểm soát nội bộ, phân quyền, bảo mật, lưu trữ | Văn bản nào có hiệu lực? Đối tượng áp dụng? Người ban hành? Có trường hợp ngoại lệ/miễn trừ không? |
| **Báo cáo** | Báo cáo tài chính, quản trị, vận hành, đối soát và KPI; dashboard, bản xuất dữ liệu, file tổng hợp thủ công | Định nghĩa chỉ số và nguồn số liệu là gì? Được lập khi nào, bởi ai, phục vụ quyết định nào? |

Ngoài bốn lớp chính, người khảo sát cần ghi lại **hệ thống, dữ liệu, vai trò, điểm kiểm soát và điểm tích hợp** xuất hiện trong từng quy trình. Chẳng hạn quy trình nhập kho không chỉ gồm thao tác nhận hàng: nó liên quan mã hàng, lô, đơn vị tính, phiếu nhập, quyền phê duyệt, thiết bị quét mã, hệ thống kho và báo cáo tồn.

### 2.1. Các luồng nghiệp vụ thường được khảo sát

| Luồng đầu-cuối | Phòng ban tham gia | Tài liệu điển hình |
|---|---|---|
| Procure-to-pay (P2P: mua đến thanh toán) | Yêu cầu mua, mua hàng, kho, tài chính | Phiếu đề nghị mua, quy chế duyệt, đơn mua, phiếu nhận, hóa đơn, báo cáo công nợ. |
| Order-to-cash (O2C: bán đến thu tiền) | Kinh doanh, kho, giao nhận, kế toán | Báo giá, đơn bán, hạn mức tín dụng, phiếu xuất, chứng từ giao hàng, báo cáo doanh thu/công nợ. |
| Record-to-report (R2R: ghi nhận đến báo cáo) | Kế toán, kiểm soát, tài chính | Sơ đồ tài khoản, bút toán, quy trình khóa sổ, biên bản đối soát, báo cáo tài chính. |
| Inventory-to-fulfillment | Kho, mua hàng, bán hàng, logistics | Phiếu chuyển kho, kiểm kê, xử lý chênh lệch, tồn khả dụng, theo dõi lô/serial. |
| Hire-to-retire (nếu nằm trong phạm vi) | Nhân sự, tiền lương, tài chính, IT | Hồ sơ nhân viên, quy định nghỉ phép, bảng lương, cấp/thu hồi quyền. |
| Sản xuất/dự án/dịch vụ (nếu áp dụng) | Kế hoạch, sản xuất, chất lượng, tài chính | Định mức, lệnh, chấm công, nghiệm thu, phân bổ chi phí, báo cáo tiến độ. |

Danh mục phải được **thu hẹp theo phạm vi ERP đã phê duyệt**, quy mô công ty, pháp nhân, chi nhánh và giai đoạn triển khai. Không được mặc định mọi doanh nghiệp đều có đủ các luồng trên.

## 3. Lập kế hoạch khảo sát và xác định người cung cấp thông tin

### 3.1. Cấu trúc workplan tối thiểu

Trước khi yêu cầu các phòng ban gửi hồ sơ, PM/BA (business analyst) và các chủ quy trình cần thống nhất:

1. **Phạm vi:** pháp nhân, địa điểm, quy trình và kỳ dữ liệu; nêu rõ nội dung chưa thuộc giai đoạn hiện tại.
2. **Đầu mối chịu trách nhiệm:** một process owner chịu trách nhiệm xác nhận từng luồng, bên cạnh người thực thi, IT và đầu mối kiểm soát.
3. **Danh mục bằng chứng cần nhận:** quy trình, biểu mẫu, chính sách, báo cáo, tài liệu hệ thống, mẫu dữ liệu đã được ẩn danh, ngoại lệ và giao dịch minh họa.
4. **Phương pháp:** desk review → phỏng vấn → workshop liên phòng ban → quan sát giao dịch → xác minh và ký xác nhận.
5. **Lịch và thời hạn:** ưu tiên quy trình trên đường găng, hoạt động có ảnh hưởng đến dữ liệu tài chính và các tích hợp quan trọng.
6. **Quy tắc lưu trữ:** kho tài liệu có kiểm soát truy cập, cấu trúc mã, phiên bản, ngày thu thập, nguồn và cách xử lý thông tin nhạy cảm.
7. **Tiêu chí hoàn thành:** các tài liệu trọng yếu có owner, tình trạng hiệu lực, dấu vết xác minh; những điểm chưa rõ được ghi trong open-item log.

### 3.2. Ma trận đối tượng tham gia

| Vai trò | Đóng góp trong khảo sát |
|---|---|
| Chủ quy trình (process owner) | Xác nhận phạm vi, quy tắc nghiệp vụ, ngoại lệ và các tài liệu được dùng để ra quyết định. |
| Nhân sự thực hiện trực tiếp | Mô tả các bước thao tác thực tế, điểm nhập lại dữ liệu, workaround, hồ sơ và tác vụ phát sinh. |
| Kế toán/kiểm soát nội bộ | Xác thực chính sách hạch toán, duyệt, phân tách nhiệm vụ (SoD), đối soát, chứng từ và yêu cầu lưu trữ. |
| IT/kiến trúc/tích hợp | Xác nhận hệ thống, dữ liệu, phân quyền, job, interface, giới hạn kỹ thuật và cơ chế xuất/nhập. |
| Quản trị báo cáo/BI | Cung cấp công thức chỉ số, nguồn số, lịch chạy, bước xử lý thủ công và vấn đề chất lượng dữ liệu. |
| BA/đội ERP | Ghi nhận bằng chứng trung lập, chuẩn hóa thành bản đồ as-is và truy vết đến fit–gap. |
| PM/PMO | Theo dõi tiến độ nhận hồ sơ, thiếu hụt, xung đột thông tin và phê duyệt kết quả khảo sát. |

Khi nhiều chi nhánh áp dụng khác nhau, không chỉ phỏng vấn trụ sở: chọn mẫu chi nhánh theo quy mô, loại vận hành và mức độ khác biệt. Bản khảo sát cần ghi rõ nơi nào đã quan sát trực tiếp và nơi nào chỉ nghe mô tả.

### 3.3. Danh mục yêu cầu thu thập (request register)

Mỗi tài liệu được yêu cầu nên có một mã, tránh việc gửi email rời rạc khó kiểm soát.

| Mã | Luồng | Tài liệu/bằng chứng cần nhận | Nguồn/owner | Hạn | Trạng thái |
|---|---|---|---|---|---|
| REQ-P2P-01 | Mua hàng | SOP duyệt đề nghị mua và các mức hạn mức đang áp dụng | Trưởng mua hàng | Ngày D+3 | Đang chờ |
| REQ-P2P-02 | Mua hàng | Ba bộ chứng từ mẫu: thông thường, mua gấp, trả hàng | Mua hàng + kế toán | D+5 | Đã nhận 2/3 |
| REQ-INV-01 | Kho | Quy trình kiểm kê và xử lý chênh lệch ở các loại kho | Chủ kho | D+4 | Cần xác minh |
| REQ-RPT-01 | Tài chính | Báo cáo công nợ, mô tả chỉ số và bảng đối soát | Kế toán trưởng | D+5 | Đã nhận |

**Trạng thái "đã nhận" chỉ chứng minh tồn tại tệp**, chưa chứng minh tệp còn hiệu lực hoặc phản ánh thực tế. Nên dùng trạng thái bổ sung: chưa nhận, đã nhận/chưa rà soát, cần làm rõ, đã xác minh, không áp dụng; giữ ngày cập nhật và người xác nhận.

## 4. Thu thập và dựng quy trình thực tế (as-is)

### 4.1. Phỏng vấn theo giao dịch, không chỉ theo mô tả chung

Một phiên khảo sát hiệu quả nên đi theo **một giao dịch thật đã được che thông tin nhạy cảm**: từ sự kiện khởi phát đến khi hoàn tất ghi nhận và báo cáo. Với mua hàng, hỏi:

- Ai phát sinh nhu cầu? Có phân biệt mua theo kế hoạch, mua ngoài kế hoạch và mua khẩn cấp không?
- Bước nào bắt buộc phê duyệt, theo chức danh/hạn mức nào? Có ủy quyền và kiểm soát người tự duyệt không?
- Dữ liệu nào người dùng nhập tay? Có lấy lại dữ liệu từ Excel/email hay hệ thống khác không?
- Khi nhận thiếu hàng, sai giá, sai thuế hoặc hóa đơn đến trước hàng thì ai xử lý và chứng từ liên quan thế nào?
- Sau khi hoàn tất, báo cáo và đối soát có cập nhật tự động không, hay còn bước tổng hợp thủ công?
- Có trường hợp nào quy trình thực tế đi đường khác tài liệu ban hành? Lý do, tần suất và người đồng ý là ai?

Phỏng vấn nên hỏi **“Lần gần nhất xảy ra trường hợp này thì đã làm gì?”** và xem bằng chứng phù hợp. Cách này giảm sai lệch do chỉ nhớ quy trình lý tưởng.

### 4.2. Mẫu ghi chép cho từng bước quy trình

| Trường | Nội dung cần ghi |
|---|---|
| Process ID / Step ID | Định danh duy nhất, ví dụ ASIS-P2P-06. |
| Điều kiện bắt đầu | Sự kiện hoặc chứng từ kích hoạt, dữ liệu đầu vào. |
| Vai trò thực hiện và vai trò duyệt | Chức danh, bộ phận, trường hợp phân công/ủy quyền. |
| Hoạt động và quy tắc | Công việc thực hiện, điều kiện rẽ nhánh, ngưỡng quyết định. |
| Ứng dụng / công cụ | Tên hệ thống, màn hình, tệp Excel, email, biểu mẫu giấy. |
| Dữ liệu và chứng từ | Dữ liệu được tạo, chỉnh sửa, đối chiếu và lưu trữ. |
| Kiểm soát | Tách nhiệm vụ, phê duyệt, kiểm tra trùng, đối chiếu, audit log. |
| Đầu ra và bước tiếp theo | Trạng thái, người nhận, sự kiện bàn giao. |
| Ngoại lệ và workaround | Thiếu dữ liệu, từ chối, hủy, hoàn, sửa và xử lý thủ công. |
| Bằng chứng và trạng thái xác minh | ID tài liệu/giao dịch, ngày phỏng vấn, người xác nhận. |

### 4.3. Ví dụ sơ đồ các bước mua hàng hiện tại

Một quy trình minh họa (không đại diện mặc định cho mọi doanh nghiệp):

| Bước | Bộ phận | Công việc as-is | Công cụ/chứng từ | Điểm cần ghi nhận |
|---:|---|---|---|---|
| 1 | Bộ phận đề nghị | Lập đề nghị mua | File Excel BM-PR-01 | Mã hàng và dự toán nhập thủ công. |
| 2 | Trưởng bộ phận | Duyệt nhu cầu | Email | Có bằng chứng duyệt nhưng khó đối chiếu lịch sử. |
| 3 | Mua hàng | So giá, chọn nhà cung cấp, lập đơn mua | Excel + ứng dụng mua hàng cũ | Trùng dữ liệu giữa hai nơi. |
| 4 | Kho | Nhận hàng, xác nhận số lượng/chất lượng | Phiếu giấy BM-GR-02 | Nhận thiếu hoặc hàng lỗi tạo luồng ngoại lệ. |
| 5 | Kế toán | Đối chiếu đơn mua–nhận hàng–hóa đơn | Excel + phần mềm kế toán | Có ngoại lệ hóa đơn sai giá/chênh lệch thuế. |
| 6 | Người được phân quyền | Phê duyệt thanh toán | Hệ thống ngân hàng và biểu mẫu | Cần xác minh hạn mức, quyền và hồ sơ ủy nhiệm. |
| 7 | Kế toán | Ghi sổ, đối chiếu công nợ | Phần mềm kế toán + báo cáo | Báo cáo công nợ nhận dữ liệu từ nhiều nguồn. |

Chỉ nên mô hình hóa thành bản đồ as-is chính thức sau khi các bên xác minh. Luồng được mô tả ở đây có thể không phản ánh chính sách bắt buộc của một doanh nghiệp cụ thể.

### 4.4. Ngoại lệ thường bị bỏ quên

Dùng *exception register* để không mất những nhánh ít xảy ra nhưng nhiều rủi ro:

| Tình huống | Câu hỏi cần xác minh |
|---|---|
| Mua khẩn cấp | Ai được phép bỏ qua bước nào, có phê duyệt bổ sung sau đó không, có vi phạm giới hạn hay không? |
| Giao một phần | Đơn mua còn mở thế nào, tồn kho và công nợ hạch toán ra sao? |
| Hoàn/trả hàng | Phê duyệt trả, chứng từ giảm công nợ, điều chỉnh tồn và giá vốn? |
| Đóng/mở kỳ | Ai có quyền sửa giao dịch đã chốt, vết kiểm toán ở đâu? |
| Mất kết nối | Đơn hàng/lệnh chuyển kho bị lưu tại đâu, ai đối soát khi đồng bộ lại? |
| Nhân sự nghỉ hoặc đổi vai trò | Quyền phê duyệt được thu hồi, thay thế hoặc ủy nhiệm thế nào? |

Ngoại lệ cần có tần suất ước tính theo kỳ, hậu quả, tài liệu tham chiếu và người xác nhận; nếu không đo được, ghi **chưa có số liệu** thay vì phỏng đoán.

## 5. Kiểm kê biểu mẫu, chứng từ và tệp làm việc

Biểu mẫu có thể là giấy, Word, Excel, PDF, màn hình nhập liệu hoặc dữ liệu điện tử trao đổi giữa hai hệ thống. Không nên chỉ thu thập mẫu “đẹp” rồi bỏ qua phiên bản người dùng thực tế đang sử dụng.

### 5.1. Danh mục biểu mẫu chuẩn

| Thuộc tính | Ý nghĩa |
|---|---|
| Form ID và tên | Mã riêng, không dựa duy nhất vào tên file người dùng đặt. |
| Luồng, bước phát sinh | Nơi biểu mẫu được tạo, sửa, duyệt, đối chiếu và lưu. |
| Phiên bản/hiệu lực | Ngày ban hành, ngày áp dụng, đơn vị ban hành, tình trạng hết hiệu lực. |
| Người lập/kiểm tra/duyệt | Vai trò và điều kiện phân quyền. |
| Trường dữ liệu | Mã hàng, mã đối tác, đơn vị tính, số lượng, giá, thuế, tiền tệ, kỳ kế toán... |
| Quy tắc dữ liệu | Trường bắt buộc, định dạng, kiểm tra hợp lệ, số chứng từ, giá trị mặc định. |
| Nguồn và đích dữ liệu | Nhập tay, lấy từ hệ thống, tệp tổng hợp, gửi tới đâu và lưu ở đâu. |
| Số lượng/tần suất | Phát sinh theo ngày/tháng, cao điểm, số lượng dòng và chứng từ. |
| Chứng cứ mẫu | Tệp đã ẩn danh, ảnh chụp có kiểm soát, link tới hồ sơ. |
| Vấn đề và trường hợp đặc biệt | Trường tùy ý, trùng mẫu, thiếu chữ ký, nhập lại nhiều lần. |

### 5.2. Lấy mẫu đủ đại diện

Đối với mỗi biểu mẫu quan trọng, cố gắng lấy một **mẫu đã điền đầy đủ** và một số **mẫu ngoại lệ** trong phạm vi được phép, chẳng hạn đơn hàng có chiết khấu, phiếu nhập hàng nhận thiếu, hóa đơn điều chỉnh hoặc chứng từ bị từ chối. Nếu có nhiều chi nhánh, kiểm tra biến thể mẫu và quy định địa phương được áp dụng; không gộp các biến thể mà chưa hỏi chủ sở hữu.

Phải phân biệt rõ:

- **Biểu mẫu chính thức:** được chủ sở hữu xác nhận đang có hiệu lực.
- **Biểu mẫu vận hành thực tế:** tệp/màn hình nhân viên đang sử dụng, có thể là bản cũ hoặc bản sửa tay.
- **Biểu mẫu tham chiếu/không còn hiệu lực:** lưu để hiểu lịch sử nhưng không mặc định chuyển sang ERP.
- **Biểu mẫu chưa xác minh:** chỉ có người gửi hoặc đường dẫn, chưa có xác nhận hiệu lực.

Không cần tải cả kho chứng từ sản xuất về máy cá nhân. Có thể dùng bộ dữ liệu thử hoặc bản ẩn danh, lập chỉ mục chứng cứ và kiểm tra tại chỗ trên hệ thống có phân quyền.

### 5.3. Từ biểu mẫu đến thiết kế dữ liệu ERP

Bảng hiện trạng cần làm rõ các trường như *mã khách hàng, mã hàng, chi nhánh, thuế suất, số chứng từ, số tiền, đơn vị tính, ngày hạch toán*. Ví dụ hai biểu mẫu dùng cùng tên “Ngày” nhưng một bên là ngày tạo chứng từ, bên kia là ngày hạch toán; nếu ghi nhận chung sẽ gây sai logic báo cáo và chuyển đổi dữ liệu. Chỉ nêu **giả thuyết mapping** ở bước khảo sát; quy tắc ánh xạ và thay đổi dữ liệu đích sẽ được xác nhận trong thiết kế/chuyển đổi dữ liệu.

## 6. Thu thập chính sách, quy chế và điểm kiểm soát

Chính sách trả lời câu hỏi **điều gì được phép hoặc bắt buộc**, trong khi quy trình nói **công việc đang diễn ra theo trình tự nào**. Hai lớp này thường mâu thuẫn khi vận hành thực tế chưa cập nhật theo văn bản mới.

### 6.1. Nhóm chính sách cần cân nhắc

| Nhóm | Nội dung nên khảo sát |
|---|---|
| Mua sắm và chi tiêu | Hạn mức phê duyệt, phân cấp ngân sách, yêu cầu báo giá, mua khẩn, xung đột lợi ích. |
| Bán hàng và tín dụng | Giá, chiết khấu, hoàn tiền, hạn mức nợ, quy tắc chặn giao hàng. |
| Kế toán và thuế | Chính sách ghi nhận, tài khoản, kỳ kế toán, đánh giá chênh lệch, đối soát và phê duyệt bút toán. |
| Kho và tài sản | Kiểm kê, xử lý mất mát, định giá, quản lý lô/serial, khấu hao và thanh lý. |
| Nhân sự và quyền | Tạo/thu hồi tài khoản, phê duyệt theo vai trò, ủy quyền, phân tách nhiệm vụ (SoD). |
| Dữ liệu và bảo mật | Phân loại dữ liệu, lưu trữ, chia sẻ, sao lưu, nhật ký, thời hạn lưu/huỷ, quyền truy cập của đối tác. |
| Vận hành và xử lý sự cố | Quy trình đóng kỳ, thay đổi hệ thống, khôi phục, phê duyệt ngoại lệ, truy vết xử lý. |

Không diễn giải một luật, chuẩn mực hoặc điều khoản hợp đồng khi chưa có tài liệu chính xác và người chuyên môn xác nhận. Khi chính sách liên quan yêu cầu pháp lý, ghi **phạm vi áp dụng, văn bản/phiên bản, cơ quan/chủ thể phụ trách và ngày hiệu lực** theo nguồn doanh nghiệp cung cấp.

### 6.2. Mẫu policy register

| Trường | Ví dụ khảo sát |
|---|---|
| Policy ID | POL-P2P-04 |
| Tên và phạm vi | Quy chế hạn mức duyệt đơn mua, áp dụng tại các đơn vị được liệt kê |
| Ban hành và hiệu lực | Số quyết định, ngày hiệu lực, phiên bản |
| Chủ chính sách | Mua hàng phối hợp tài chính/kiểm soát nội bộ |
| Quy tắc chính | Ngưỡng hạn mức, vai trò duyệt, trường hợp ủy quyền |
| Kiểm soát | Người tạo không tự phê duyệt khi quy định yêu cầu tách nhiệm vụ |
| Bằng chứng áp dụng | Tài liệu chính thức và giao dịch mẫu hợp lệ/ngoại lệ |
| Chênh lệch hiện trạng | Thực tế duyệt bằng email, một số giao dịch thiếu dấu vết |
| Kết luận khảo sát | Đã xác minh / còn tranh chấp / thiếu căn cứ |
| Liên kết | Process ID, Form ID, Rule ID, Issue ID |

**Không tự động đề xuất bỏ một bước phê duyệt chỉ vì bước đó tốn thời gian.** Trước tiên xác minh liệu nó bảo vệ nghĩa vụ pháp lý, kiểm soát tài chính hay quyền hạn nào. Nếu tài liệu chính sách và thao tác thực tế khác nhau, ghi cả hai, mở mục cần làm rõ và để chủ chính sách quyết định thông tin chuẩn.

### 6.3. Kiểm tra phân quyền thực tế

Ghi ai có quyền **tạo – sửa – duyệt – hủy – ghi sổ – xem – xuất – cấu hình** cho từng nhóm chứng từ và dữ liệu. Cần đối chiếu ba tầng: ma trận quyền được ban hành, phân quyền cấu hình trong hệ thống hiện hữu, và giao dịch được quan sát. Đặc biệt kiểm tra quyền đặc biệt, tài khoản dùng chung, ủy quyền tạm thời và quá trình thu hồi quyền. Không suy luận cấu hình quyền chỉ từ tên chức danh.

## 7. Thu thập báo cáo, dashboard và định nghĩa số liệu

Báo cáo là **đầu ra kiểm chứng** của quy trình và dữ liệu, đồng thời cho biết doanh nghiệp dùng kết quả nào để quản lý. Một tập báo cáo đầy đủ cần gồm báo cáo chính thức, báo cáo quản trị theo nhu cầu, bảng điều khiển, bảng Excel được gửi định kỳ và các phép đối soát.

### 7.1. Report inventory

| Trường | Ý nghĩa |
|---|---|
| Report ID, tên và chủ sở hữu | Người phụ trách nội dung và có quyền xác nhận đúng sai số liệu. |
| Đối tượng sử dụng và quyết định | Ai xem, để quyết định hoặc kiểm soát điều gì? |
| Tần suất, kỳ và thời điểm chốt | Theo ngày/tuần/tháng; ngày nào được tính vào kỳ, có chốt lại không? |
| Định nghĩa KPI/ô số | Công thức, đơn vị, điều kiện lọc, nhóm, quy đổi tiền tệ, dữ liệu loại trừ. |
| Nguồn dữ liệu | Hệ thống, bảng/tệp, phiên bản dữ liệu, bước kết hợp thủ công. |
| Quy tắc biến đổi | Tính toán, phân bổ, điều chỉnh, chuẩn hóa mã, xử lý trùng và ngoại lệ. |
| Quyền xem/xuất | Ai được xem theo phòng ban, chi nhánh, pháp nhân và dữ liệu nhạy cảm? |
| Đối soát | Báo cáo gốc hoặc sổ kiểm chứng, cách phát hiện chênh lệch, trách nhiệm phê duyệt. |
| Định dạng và phân phối | Excel, PDF, dashboard, email, API; thời hạn và cách lưu phiên bản. |
| Khó khăn / nhu cầu chưa giải quyết | Chậm, sai khác số, phụ thuộc nhân sự, trùng báo cáo. |

### 7.2. Phân biệt nhãn giống nhau nhưng cách tính khác nhau

Một ví dụ dễ gây sai là **“Doanh thu tháng”**:

- Báo cáo A ghi nhận theo **ngày hóa đơn**, trước khi trừ một số khoản giảm giá.
- Báo cáo B tính theo **ngày giao hàng**, loại những đơn trả trong tháng.
- Báo cáo C lấy số ghi sổ sau điều chỉnh, chỉ tính các đơn vị thuộc phạm vi hợp nhất.

Cả ba có thể cùng tên “Doanh thu tháng” nhưng **không được mặc nhiên đối chiếu bằng nhau**. Người khảo sát phải lập *data/report dictionary* với ngày sự kiện, nguồn, filter, kỳ, điều chỉnh, định dạng tiền và người duyệt. Chênh lệch chỉ là vấn đề chất lượng dữ liệu sau khi chuẩn hóa định nghĩa.

### 7.3. Quan sát cách lập báo cáo

Yêu cầu người lập báo cáo mô tả hoặc minh họa quá trình từ truy vấn nguồn đến bản cuối:

1. Truy xuất các file/bảng từ hệ thống nào, lúc nào?
2. Có copy/paste, VLOOKUP, macro, pivot, email xác nhận hay sửa tay không?
3. Có tổng hợp số liệu ở nhiều chi nhánh, nhiều đơn vị tiền hoặc nhiều pháp nhân không?
4. Cách xử lý sai mã hàng/khách, dữ liệu đến muộn, giao dịch bị huỷ và các khoản điều chỉnh?
5. Ai duyệt bản cuối, bản đã duyệt lưu ở đâu và có thể tái tạo không?
6. Có thể tái hiện số liệu của tháng trước từ cùng đầu vào và quy tắc không?

Bảng Excel “bóng” hoặc xử lý cuối kỳ ngoài ERP có thể là kiểm soát cần thiết, workaround hoặc nguồn rủi ro; cần ghi rõ vai trò thực tế trước khi đánh giá.

## 8. Phương pháp thu thập bằng chứng và kiểm tra độ tin cậy

### 8.1. Kết hợp nhiều phương pháp

| Phương pháp | Phù hợp để xác minh | Giới hạn |
|---|---|---|
| **Desk review** | Văn bản chính sách, biểu mẫu, sơ đồ, báo cáo và phiên bản | Có thể đã lỗi thời hoặc không phản ánh vận hành. |
| **Phỏng vấn** | Quy tắc ngầm, điểm nghẽn, trách nhiệm, ngoại lệ | Có thể dựa vào trí nhớ hoặc mô tả quy trình mong muốn. |
| **Workshop liên phòng ban** | Điểm bàn giao và sự khác biệt quan điểm | Người ít lên tiếng có thể bị bỏ sót; cần đối chiếu giao dịch. |
| **Quan sát/đi theo giao dịch (walkthrough)** | Bước thao tác, quyền, biểu mẫu và thời gian thực tế | Có thể chỉ thấy một trường hợp thông thường. |
| **Lấy mẫu chứng từ/giao dịch** | Tần suất ngoại lệ, sự tuân thủ và kết quả đối soát | Phải ghi phạm vi, phương pháp chọn mẫu và giới hạn suy rộng. |
| **Truy xuất cấu hình/log có kiểm soát** | Phê duyệt, quyền, luồng tích hợp, lịch job, bản ghi dữ liệu | Cần quyền hợp lệ và chuyên gia giải thích log/cấu hình. |

**Tam giác chứng cứ (triangulation):** kết luận quan trọng nên có ít nhất hai nguồn độc lập hoặc một nguồn sơ cấp có thể kiểm chứng. Ví dụ “đơn mua vượt hạn mức luôn được duyệt hai cấp” cần đối chiếu chính sách, cấu hình workflow và mẫu giao dịch có hạn mức phù hợp; không chỉ nghe một người kể.

### 8.2. Thang mức tin cậy của phát hiện

| Mức | Diễn giải |
|---|---|
| Đã xác minh | Có nguồn đã xác định, bằng chứng phù hợp phạm vi, người có thẩm quyền xác nhận. |
| Tạm xác minh | Có chứng cứ nhưng thiếu mẫu ngoại lệ, chưa bao phủ đơn vị hoặc chưa ký xác nhận. |
| Mâu thuẫn | Các nguồn không thống nhất, chưa kết luận nguồn có hiệu lực hoặc cách thực hiện đúng. |
| Chưa xác minh | Chỉ có lời kể, file không rõ phiên bản hoặc chưa có quyền xem bằng chứng. |

Đánh dấu trạng thái theo **từng phát hiện**, không chỉ theo toàn bộ sơ đồ. Khi có mâu thuẫn, mở open item với owner, bằng chứng cần bổ sung, thời hạn và tác động đến tiến độ khảo sát.

### 8.3. Bảo vệ thông tin trong quá trình khảo sát

Thông tin có thể nhạy cảm gồm lương, tài khoản ngân hàng, giá và chiết khấu theo khách hàng, dữ liệu cá nhân, thông tin hợp đồng, mã truy cập, bản đồ hệ thống và chi tiết lỗ hổng bảo mật. Nhóm dự án cần:

- Chỉ truy cập qua tài khoản được cấp quyền và đúng mục đích; ưu tiên mẫu ẩn danh hoặc dữ liệu tổng hợp.
- Giữ kho tài liệu có phân quyền theo vai trò, lịch sử truy cập/sửa và thời hạn lưu được phê duyệt.
- Không gửi dữ liệu giao dịch sản xuất, mật khẩu, token hoặc khóa bí mật vào email/chat/kho tài liệu không được phép.
- Ghi đường dẫn hoặc mã tham chiếu đến chứng cứ được kiểm soát, thay vì sao chép dữ liệu nhạy cảm vào mọi biên bản.
- Với nguồn không thể truy cập vì hạn chế bảo mật, ghi rõ giới hạn khảo sát và yêu cầu người có thẩm quyền xác nhận hoặc cung cấp bằng chứng thay thế.

Không cần thực hiện thay đổi hệ thống hoặc trích xuất dữ liệu hàng loạt chỉ để chứng minh một bước quy trình. Nếu phải chạy truy vấn, xuất dữ liệu hay quan sát môi trường sản xuất, cần tuân thủ quy trình cấp quyền và kiểm soát thay đổi/sự cố liên quan.

## 9. Liên kết bốn loại tài liệu với dữ liệu, hệ thống và kiểm soát

Khảo sát hiện trạng có thể chỉ dùng tài liệu nhưng ERP cần biết **đầu vào và đầu ra thực tế** để thiết kế tích hợp, phân quyền, chuyển đổi và kiểm thử. Vì vậy, mỗi bước quy trình nên nối tới:

- **Process ID:** luồng, bước, vai trò và điều kiện.
- **Form/Document ID:** chứng từ hoặc biểu mẫu được tạo, đọc hay duyệt.
- **Policy/Rule ID:** chính sách, ngưỡng kiểm soát và tình huống ngoại lệ.
- **Report/KPI ID:** thông tin được tổng hợp và quyết định dựa trên số liệu.
- **Data Object ID:** khách hàng, hàng hóa, nhà cung cấp, đơn mua, bút toán, tồn kho...
- **System/Interface ID:** hệ thống gốc, ứng dụng phụ, tệp trao đổi, điểm API và chu kỳ đồng bộ.
- **Evidence/Issue ID:** bằng chứng xác minh, xung đột, thao tác thủ công hoặc thiếu sót.

Ví dụ đường truy vết:

| Bước thực tế | Biểu mẫu | Chính sách | Dữ liệu/hệ thống | Báo cáo và kiểm soát |
|---|---|---|---|---|
| ASIS-P2P-01: tạo nhu cầu mua | FORM-PR-01 | POL-P2P-01: lập yêu cầu mua | Mã vật tư, bộ phận, hạn mức ngân sách; Excel | RPT-BUD-02: sử dụng ngân sách |
| ASIS-P2P-03: duyệt đơn mua | FORM-PO-01 | POL-AUTH-02: phân cấp phê duyệt | Đơn mua, người duyệt; ứng dụng mua hàng cũ | Audit phê duyệt; ngoại lệ quá hạn |
| ASIS-P2P-05: nhận hàng | FORM-GR-02 | POL-INV-03: kiểm tra nhập | Số lượng, mã kho, lô; WMS/tệp CSV | RPT-INV-04: nhận hàng và tồn |
| ASIS-P2P-07: đối soát hóa đơn | FORM-AP-03 | POL-FIN-06: đối chiếu chứng từ | Đơn mua, phiếu nhận, hóa đơn; phần mềm kế toán | RPT-AP-01: công nợ, báo cáo chênh lệch |

Từ bảng này, nhóm thiết kế ERP sẽ có đầu vào kiểm tra *fit–gap* và các tiêu chí SIT/UAT sau này. **Chưa cần quyết định API hoặc mô hình dữ liệu đích** khi bằng chứng hiện trạng còn thiếu.

## 10. Xử lý trường hợp không thống nhất giữa tài liệu và thực tế

Một lỗi khảo sát phổ biến là “làm sạch” sơ đồ bằng cách xóa bỏ các đường đi bất thường, khiến mô hình trở nên đẹp nhưng không trung thực. Hãy dùng **discrepancy/observation log**.

| ID | Nguồn A | Nguồn B | Tác động | Người xử lý |
|---|---|---|---|---|
| OBS-011 | Quy chế yêu cầu trưởng bộ phận duyệt đề nghị mua trên hệ thống | Thực tế một nhóm gửi email rồi nhập số chứng từ sau | Thiếu dấu vết phê duyệt tập trung; chưa chắc đã không tuân thủ | Chủ mua hàng + kiểm soát nội bộ |
| OBS-012 | Danh mục biểu mẫu ghi v3 đang hiệu lực | Chi nhánh vẫn dùng v2 có trường mã kho khác | Rủi ro mapping dữ liệu và lỗi báo cáo tồn | Chủ kho |
| OBS-013 | Báo cáo công nợ ghi nguồn ERP kế toán | Người lập còn ghép thêm file Excel thu hồi nợ thủ công | Báo cáo khó tái tạo, cần kiểm tra nguồn điều chỉnh | Tài chính + BI |

Mỗi quan sát nên ghi sự thật, đường dẫn chứng cứ, phạm vi và tần suất, **không quy trách nhiệm cá nhân bằng phỏng đoán**. Nếu phát hiện sai lệch có nguy cơ tổn thất hoặc vi phạm kiểm soát, thông báo qua kênh quản trị thích hợp ngay theo mức độ, song song với tiếp tục ghi hồ sơ khảo sát. Kết luận về thiết kế to-be và cách khắc phục phải được phê duyệt ở bước phù hợp.

### 10.1. Dùng câu hỏi để phân loại bất đồng

1. Có đúng cùng kỳ, cùng pháp nhân, cùng trường hợp nghiệp vụ không?
2. Một nguồn có phải phiên bản cũ hoặc bản nháp chưa hiệu lực không?
3. Hai bên dùng thuật ngữ giống nhau nhưng định nghĩa khác nhau không?
4. Có ngoại lệ được phê duyệt nhưng tài liệu SOP chưa cập nhật không?
5. Có sự khác biệt theo chi nhánh, loại giao dịch, ngưỡng hoặc hệ thống không?
6. Có thể xác nhận bằng một giao dịch mới và một giao dịch lịch sử đã ẩn danh không?

Đôi khi kết luận đúng là **“chưa xác định quy tắc chuẩn”**. Ghi trạng thái đó minh bạch giúp tránh cấu hình ERP theo một giả định sai.

## 11. Đóng gói bộ hồ sơ hiện trạng và tiêu chí nghiệm thu khảo sát

### 11.1. Các deliverable đầu ra

| Sản phẩm | Nội dung tối thiểu | Người kiểm tra/xác nhận |
|---|---|---|
| Danh mục quy trình as-is | ID, phạm vi, luồng, điểm bàn giao, các nhánh ngoại lệ, owner, trạng thái | Chủ quy trình và các phòng ban liên quan |
| Lưu đồ/quy trình chi tiết | Bước, vai trò, hệ thống, chứng từ, dữ liệu và điểm kiểm soát | Nhân sự trực tiếp vận hành + chủ quy trình |
| Form inventory | Mã, phiên bản, chức năng, trường dữ liệu, tần suất, nguồn/đích và tình trạng | Chủ chứng từ/biểu mẫu |
| Policy & control register | Văn bản hiệu lực, quy tắc, quyền, ngoại lệ, phê duyệt và liên kết bước | Chủ chính sách, kiểm soát hoặc chuyên gia phù hợp |
| Report & KPI catalog | Công thức, kỳ chốt, nguồn, biến đổi, đối soát, người dùng và quyền | Chủ báo cáo/BI/tài chính |
| System/data/interface inventory | Hệ thống đang dùng, điểm bàn giao dữ liệu, chủ dữ liệu, lưu lượng và phụ thuộc | IT và chủ dữ liệu |
| Observation/open-item log | Mâu thuẫn, thiếu bằng chứng, vấn đề vận hành, owner và hạn xử lý | PM/BA cùng người phụ trách |
| Tập bằng chứng chỉ mục | Link có phân quyền, ngày thu thập, phiên bản, người cung cấp, phạm vi mẫu | PMO/BA và owner |

Không sao chép mọi file thô vào một phụ lục khổng lồ không có chỉ mục. Một bộ hồ sơ tốt cho phép người thiết kế tìm từ **quy trình → chứng từ → quy tắc → báo cáo → bằng chứng** và quay lại chủ sở hữu khi cần làm rõ.

### 11.2. Tiêu chí chấp nhận

Bộ hồ sơ khảo sát có thể trình xác nhận khi:

- Mỗi luồng thuộc phạm vi có process owner, điểm bắt đầu/kết thúc, bước bàn giao, ứng dụng và trường hợp ngoại lệ chính.
- Các chính sách/quy định quyết định kiểm soát nghiệp vụ đã được xác nhận hiệu lực hoặc được đánh dấu chưa xác minh kèm owner/hạn.
- Biểu mẫu và báo cáo trọng yếu có danh mục, mẫu/định nghĩa, nguồn dữ liệu và người chịu trách nhiệm.
- Phân quyền, điểm kiểm soát và các bước nhập lại dữ liệu đã được ghi nhận trong phạm vi khảo sát.
- Mọi phát hiện mâu thuẫn có ID và bằng chứng, được đóng hoặc chuyển sang open item có người xử lý; không âm thầm xóa.
- Người có thẩm quyền ký xác nhận **đúng phạm vi đã khảo sát**, những giới hạn mẫu hoặc đơn vị chưa khảo sát được nêu minh bạch.

Ký xác nhận as-is nghĩa là **mô tả hiện trạng đã được kiểm chứng trong phạm vi nêu ra**. Nó không có nghĩa mọi cách làm hiện tại đều tốt, mọi bước đều tuân thủ hoặc các yêu cầu ERP đã được chấp nhận.

### 11.3. Đánh giá chất lượng hồ sơ bằng chỉ số

Có thể dùng các tỷ lệ để theo dõi tiến độ khảo sát:

- **Độ phủ quy trình:** số quy trình thuộc phạm vi có bản mô tả được chủ quy trình xác nhận / tổng số quy trình thuộc phạm vi.
- **Độ phủ tài liệu bắt buộc:** số tài liệu trọng yếu có nguồn và trạng thái hiệu lực rõ / số tài liệu trọng yếu dự kiến thu.
- **Độ phủ báo cáo:** số báo cáo trọng yếu có định nghĩa chỉ số và nguồn / tổng số báo cáo trọng yếu trong phạm vi.
- **Số open item quá hạn:** vấn đề chưa xác minh vượt thời hạn / tổng open item đến hạn.
- **Độ truy vết:** số bước trọng yếu có liên kết biểu mẫu/chính sách/báo cáo/bằng chứng phù hợp / tổng bước trọng yếu đã xác định.

Phải nêu cách chọn mẫu và mẫu số, tránh coi các tỷ lệ này là thước đo “ERP đã sẵn sàng go-live”.

## 12. Tình huống minh họa: chuẩn bị khảo sát luồng mua hàng

**Giả định học tập:** một doanh nghiệp có trụ sở và hai kho. Nhóm triển khai nhận được ba nguồn từ phòng mua hàng và kế toán:

1. SOP-07 ban hành năm trước quy định đơn mua trên 100 triệu đồng phải được hai cấp duyệt.
2. File Excel BM-PO-v2 tại một kho ghi tên người duyệt nhưng không có thời gian duyệt; mẫu BM-PO-v3 của trụ sở có thêm trường ngày và giờ.
3. Báo cáo “Đơn mua đang mở” được gửi mỗi thứ Hai từ một file tổng hợp. Kế toán nói có lúc số lượng đơn không khớp phần mềm cũ do đơn hủy hoặc nhận hàng từng phần.

Nhóm lấy mẫu **30 đơn mua** trong kỳ đang khảo sát; có **6 đơn trên 100 triệu đồng**. Trong 6 đơn đó, 4 bộ chứng từ có đủ hai dấu vết duyệt, 2 bộ chỉ thể hiện một dấu vết. Chưa kết luận hai đơn còn lại có được phê duyệt hợp lệ trên kênh khác hay không.

### 12.1. Cách ghi nhận đúng

| Hạng mục | Ghi nhận và hành động |
|---|---|
| SOP-07 | Gắn ID POL-AUTH-07, yêu cầu chủ chính sách xác nhận phiên bản, ngày hiệu lực và phạm vi hai kho. |
| BM-PO-v2/v3 | Gắn hai phiên bản cùng họ biểu mẫu, phân biệt nơi đang sử dụng, trường dữ liệu, quyền tạo/sửa và lưu trữ. |
| Hai đơn thiếu một dấu vết | Mở OBS-021, ghi 2/6 mẫu trong nhóm >100 triệu thiếu bằng chứng duyệt hai cấp **trên hồ sơ đã thu**. Yêu cầu đối chiếu email/log hoặc ủy quyền hợp lệ, chưa tự kết luận vi phạm. |
| Báo cáo đơn mua mở | Gắn RPT-P2P-03, tìm công thức “đơn đang mở”, thời điểm chốt và cách xử lý nhận hàng từng phần, hủy, sửa, trả. |
| Open item | Chỉ định chủ mua hàng giải thích luồng duyệt, IT truy xuất log hợp lệ, kế toán/BI kiểm tra nguồn và điều chỉnh báo cáo. |
| Bằng chứng | Lưu mã mẫu giao dịch đã ẩn danh, nguồn phiên bản, thời gian khảo sát và người xác nhận. |

**Lưu ý về phép suy luận:** từ 2 bộ hồ sơ thiếu dấu vết trong 6 giao dịch giá trị lớn, chỉ có thể nói **33,3% số hồ sơ giá trị lớn trong mẫu đang thiếu một dấu vết trên hồ sơ thu được**. Không suy ra 33,3% toàn bộ đơn mua vi phạm chính sách hoặc kết luận việc duyệt thực tế không diễn ra; mẫu nhỏ và có thể thiếu chứng cứ ngoài file.

### 12.2. Bàn giao cho bước fit–gap mà không thiết kế thay

Kết quả khảo sát cung cấp dữ kiện để nhóm giải pháp đánh giá:
- Có quy định duyệt hai cấp tại ngưỡng xác định nhưng cần xác thực cách áp dụng theo đơn vị và luồng ngoại lệ.
- Hai biến thể biểu mẫu có trường dữ liệu khác nhau, ảnh hưởng mapping, báo cáo và chuyển đổi dữ liệu.
- Báo cáo “đơn mua đang mở” có định nghĩa và nguồn chưa thống nhất; cần làm rõ trạng thái nhận một phần/hủy.
- Có khả năng phát sinh yêu cầu workflow, audit trail và logic báo cáo trong ERP mới, nhưng **chưa chốt cấu hình** trước khi người có thẩm quyền giải quyết open item.

## 13. Bài tập thực hành và đáp án tự đối chiếu

**Đề bài:** đội khảo sát ERP đang làm việc với kho và tài chính. Họ nhận được:

- Quy trình kiểm kê ghi mọi chênh lệch trên 20 triệu đồng phải do trưởng tài chính duyệt trước khi điều chỉnh.
- Biểu mẫu điều chỉnh tồn kho tại chi nhánh A có trường số lượng, đơn giá và lý do; chi nhánh B còn có trường mã lô và người kiểm tra.
- Hai báo cáo cùng tên “Tồn kho cuối tháng”; bản kho dựa trên ngày nhập–xuất vật lý, bản tài chính dựa trên ngày hạch toán. Chúng thường có số khác nhau vào ngày cuối kỳ.
- Nhóm vận hành nói một số điều chỉnh nhỏ được thực hiện sau khi gửi tin nhắn nội bộ. Chưa có mẫu giao dịch hoặc bằng chứng phê duyệt.

Hãy thực hiện ba việc:

1. Liệt kê ít nhất sáu **đối tượng hồ sơ** cần lập hoặc liên kết để mô tả hiện trạng.
2. Nêu những câu hỏi bắt buộc phải hỏi để tránh kết luận sai về hai báo cáo và việc phê duyệt điều chỉnh.
3. Đề xuất **ba open item** có chủ xử lý, loại bằng chứng cần bổ sung và điều kiện đóng.

**Gợi ý tự đối chiếu:**

- Cần có **Process ID** cho bước kiểm kê/điều chỉnh; **Policy ID** về ngưỡng và quyền duyệt; **Form ID** cho hai biến thể ở A/B; **Report ID** cho hai báo cáo và định nghĩa riêng; **Data Object ID** cho mã hàng, kho, lô, giá trị, ngày giao dịch/ngày hạch toán; **System ID** cho kho và kế toán; kèm **Evidence/Observation ID** cho các giao dịch hoặc chênh lệch đã xác minh.
- Với báo cáo, hỏi nguồn số liệu, kỳ chốt, múi giờ nếu liên quan, thời điểm ghi sổ, cách xử lý giao dịch đến muộn, trả/hủy, phương pháp định giá và đối soát. Với phê duyệt, hỏi chính sách hiệu lực, thế nào là “trước khi điều chỉnh”, ai có quyền ủy nhiệm, bằng chứng duyệt có thể tồn tại trên kênh nào, và việc cập nhật hệ thống có log không. Tin nhắn nội bộ chưa đủ để kết luận chấp hành hay vi phạm.
- Ví dụ open item:
  - OI-01: **Chủ chính sách tài chính** xác nhận bản hiệu lực và trường hợp ngoại lệ ngưỡng 20 triệu; đóng khi có văn bản/căn cứ và chữ ký xác nhận.
  - OI-02: **Chủ kho và IT** cung cấp mẫu giao dịch điều chỉnh tại A/B, kiểm tra trường mã lô và vết phê duyệt; đóng khi phân biệt được tình trạng thực tế và mức độ áp dụng của từng biểu mẫu.
  - OI-03: **Chủ báo cáo/BI và kế toán** lập từ điển hai chỉ số, truy vết một kỳ có chênh lệch; đóng khi giải thích được nguồn, cut-off và quy tắc đối soát, hoặc ghi rõ sai lệch chưa xử lý với owner/hạn.
  
Không cần đề xuất ngay màn hình ERP hay phương án phân quyền. Mục tiêu bài tập là **thu thập và xác minh hiện trạng trước khi thiết kế**.

## 14. Những lỗi thường gặp và cách phòng tránh

| Sai lầm | Hệ quả khi triển khai ERP | Cách làm đúng |
|---|---|---|
| Chỉ lấy SOP có dấu ban hành | Bỏ sót thao tác thủ công, ngoại lệ và cách làm từng kho | Đi theo giao dịch, lấy mẫu ngoại lệ, xác nhận với người thực hiện. |
| Chấp nhận tệp gửi về là bản chuẩn | Dùng bản cũ hoặc bản nháp để thiết kế workflow | Ghi phiên bản, hiệu lực, owner và trạng thái xác minh. |
| Chỉ hỏi trưởng bộ phận | Không thấy các bước nhập tay, file bóng và workaround | Phỏng vấn người trực tiếp làm, kiểm tra cả điểm bàn giao liên phòng ban. |
| Chỉ chụp màn hình nhưng không lưu ngữ cảnh | Không hiểu quy tắc dữ liệu, trạng thái hoặc quyền | Ghi bước, phiên bản, vai trò, kỳ, ví dụ giao dịch và bằng chứng. |
| Gộp báo cáo trùng tên | Sai KPI, sai logic dữ liệu, phát sinh tranh chấp nghiệm thu | Lập từ điển nguồn và công thức, kỳ chốt, filter và quy tắc đối soát. |
| Loại ngoại lệ hiếm khỏi mô hình | Lỗi cutover/UAT khi gặp trả hàng, hủy, mất kết nối | Duy trì exception register theo tác động và tần suất. |
| Thiết kế to-be ngay trong buổi khảo sát | Tài liệu as-is bị tô đẹp, bỏ qua hiện trạng thực | Ghi hiện trạng độc lập và chuyển đề xuất sang backlog fit–gap. |
| Sao chép dữ liệu thật bừa bãi | Lộ thông tin cá nhân, tài chính và quyền hệ thống | Dùng mẫu ẩn danh, kiểm soát truy cập và dẫn chứng qua ID có phân quyền. |
| Ký xác nhận khi còn mâu thuẫn trọng yếu | Baseline khảo sát sai, thiết kế và chuyển đổi thiếu căn cứ | Ghi open item, rủi ro, owner và hạn; ký theo phạm vi đã xác minh. |

## 15. Checklist bàn giao khảo sát hiện trạng

- [ ] Phạm vi pháp nhân, phòng ban, chi nhánh, giai đoạn và quy trình đã được thống nhất.
- [ ] Mỗi luồng trọng yếu có người sở hữu, nhân sự thực hiện và điểm bàn giao liên phòng ban.
- [ ] Có bản mô tả as-is kèm dữ liệu, vai trò, kiểm soát, công cụ, nhánh ngoại lệ và bằng chứng.
- [ ] Biểu mẫu/chứng từ được lập mã, phiên bản, ngày hiệu lực, nguồn/đích và tình trạng sử dụng.
- [ ] Chính sách/quy định quan trọng có chủ văn bản, phạm vi, thời điểm áp dụng và quy tắc phê duyệt.
- [ ] Báo cáo/KPI có định nghĩa, nguồn, bộ lọc, kỳ chốt, cách xử lý thủ công, đối soát và người duyệt.
- [ ] Các hệ thống, tích hợp, đối tượng dữ liệu, quyền hạn và việc nhập lại dữ liệu đã được ghi nhận.
- [ ] Tài liệu không còn hiệu lực, chưa xác minh và mâu thuẫn thực tế được phân loại rõ.
- [ ] Có mã tham chiếu đến bằng chứng đủ an toàn để kiểm toán và làm rõ về sau.
- [ ] Những khoảng trống chưa đóng có owner, hạn, tác động và cách chuyển giao.
- [ ] Chủ quy trình xác nhận phạm vi khảo sát và các giới hạn còn tồn tại.
- [ ] Hồ sơ được lưu ở kho chung có phân quyền và sẵn sàng chuyển sang fit–gap, thiết kế, kiểm thử và kế hoạch di chuyển dữ liệu.

**Ghi nhớ:** Thu thập hiện trạng ERP không phải là gom đủ file. Đầu ra giá trị là một **bức tranh vận hành có thể kiểm chứng và truy vết**: quy trình nào tạo dữ liệu nào, dùng biểu mẫu nào, tuân theo quy tắc nào và phục vụ báo cáo nào. Chỉ khi phân biệt rõ hiện trạng đã xác minh với giả định hoặc điểm còn mâu thuẫn, nhóm dự án mới có cơ sở vững để phân tích fit–gap, thiết kế phân quyền/tích hợp, chuyển đổi và đối soát dữ liệu, lập kiểm thử liên phòng ban và chuẩn bị chuyển đổi hệ thống.
