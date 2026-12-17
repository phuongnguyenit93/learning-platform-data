# Đào tạo quy trình xuyên phòng ban ngoài thao tác màn hình

## 1. Vì sao phải đào tạo quy trình xuyên phòng ban?

Người dùng ERP thường được hướng dẫn cách mở màn hình, nhập trường, bấm nút và lưu chứng từ. Những thao tác đó cần thiết nhưng chưa đủ để vận hành quy trình. Một nhân viên nhận hàng phải hiểu đơn mua được duyệt ở đâu, khi nào được nhận, trường hợp giao thiếu xử lý thế nào, dữ liệu nào chuyển sang kế toán và ai chịu trách nhiệm đối chiếu. Một kế toán công nợ cần hiểu chứng từ mua hàng, phiếu nhận, hóa đơn, điều kiện khớp và ngoại lệ trước khi ghi nhận phải trả.

Nếu đào tạo chỉ tập trung vào giao diện, người dùng có thể làm đúng từng bước nhưng không hiểu vì sao cần bước đó, dữ liệu đến từ đâu, ai là người tiếp theo, khi nào phải dừng và báo lỗi. Khi gặp tình huống ngoài kịch bản, họ dễ bỏ qua kiểm soát, nhập dữ liệu thay thế, gửi lại giao dịch chưa rõ trạng thái hoặc nhờ người khác dùng tài khoản của mình.

**Đào tạo quy trình xuyên phòng ban** giúp người học hiểu toàn bộ luồng nghiệp vụ từ đầu vào đến kết quả cuối, bao gồm vai trò, trách nhiệm, điểm bàn giao, dữ liệu, kiểm soát, ngoại lệ và tác động tới các bộ phận khác. Người học cần hiểu công việc của mình nằm ở đâu trong chuỗi, đầu ra của mình được ai sử dụng và điều gì xảy ra nếu dữ liệu sai hoặc bước kiểm soát bị bỏ qua.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — đào tạo phải chuẩn bị người dùng thực hiện quy trình thực tế, phối hợp giữa các đơn vị, xử lý ngoại lệ và bàn giao công việc cho đội vận hành.

### Kết quả học tập

Sau bài này, người thiết kế và tổ chức đào tạo có thể:

1. Phân biệt đào tạo thao tác màn hình với đào tạo quy trình đầu-cuối.
2. Lập bản đồ quy trình, vai trò, điểm bàn giao và đầu ra cần học.
3. Thiết kế bài học theo tình huống và kết quả nghiệp vụ.
4. Dạy người dùng cách xử lý ngoại lệ, kiểm soát và phối hợp liên phòng ban.
5. Xây dựng tài liệu, bài thực hành, môi trường và dữ liệu đào tạo.
6. Đánh giá năng lực bằng quan sát thực hành và kết quả đầu-cuối.
7. Chuẩn bị key user, end user và đội hỗ trợ theo trách nhiệm.
8. Đo mức độ sẵn sàng và cải tiến chương trình sau go-live.

## 2. Đào tạo màn hình và đào tạo quy trình khác nhau thế nào?

Đào tạo màn hình tập trung vào cách thực hiện một thao tác trong một ứng dụng. Đào tạo quy trình giải thích mục tiêu, điều kiện đầu vào, trình tự công việc, trách nhiệm, kết quả và kiểm soát giữa nhiều vai trò.

| Khía cạnh | Đào tạo thao tác màn hình | Đào tạo quy trình xuyên phòng ban |
|---|---|---|
| Câu hỏi chính | Bấm và nhập ở đâu? | Vì sao làm, ai làm trước/sau và kết quả là gì? |
| Phạm vi | Một chức năng hoặc vai trò | Chuỗi nghiệp vụ từ đầu vào tới kết quả |
| Nội dung | Trường dữ liệu, nút, menu, thông báo | Vai trò, dữ liệu, trạng thái, quyết định, kiểm soát, ngoại lệ |
| Tình huống | Happy path trên một màn hình | Happy path và nhánh lỗi qua nhiều bộ phận |
| Người tham gia | Một nhóm sử dụng chức năng | Các vai trò tham gia cùng quy trình |
| Đánh giá | Người học nhập đúng dữ liệu | Người học hoàn thành luồng, bàn giao đúng và xử lý ngoại lệ |
| Kết quả | Biết sử dụng chức năng | Có thể vận hành quy trình đúng và phối hợp với người khác |

Hai loại đào tạo bổ trợ nhau. Người học cần hiểu quy trình trước hoặc đồng thời với việc thực hành màn hình. Nếu giao diện thay đổi sau một bản nâng cấp, người hiểu quy trình vẫn biết mục tiêu và điểm kiểm soát; họ chỉ cần cập nhật thao tác tương ứng.

## 3. Bắt đầu từ quy trình nghiệp vụ đầu-cuối

Trước khi soạn slide hoặc video, cần xác định quy trình đang được đào tạo và ranh giới của nó. Mỗi quy trình nên có điểm bắt đầu, điểm kết thúc, điều kiện đầu vào, đầu ra và owner.

### 3.1. Câu hỏi xác định quy trình

- Sự kiện nào khởi tạo quy trình?
- Ai yêu cầu hoặc tạo giao dịch?
- Dữ liệu và chứng từ nào cần có?
- Ai kiểm tra tính hợp lệ?
- Ai phê duyệt và theo tiêu chí nào?
- Bộ phận nào tiếp nhận bước tiếp theo?
- Hệ thống nào trao đổi dữ liệu?
- Khi nào quy trình được xem là hoàn tất?
- Kết quả được ghi nhận vào báo cáo hoặc sổ nào?
- Ngoại lệ nào cần dừng, sửa hoặc escalation?

### 3.2. Các lớp của bản đồ quy trình

Một process map dùng cho đào tạo nên thể hiện:

1. **Sự kiện khởi tạo:** nhu cầu mua, đơn khách hàng, hàng đến kho, kỳ đóng sổ.
2. **Vai trò:** người yêu cầu, người kiểm tra, người duyệt, người thực hiện, người đối soát.
3. **Hoạt động:** tạo, xác nhận, xử lý, chuyển giao và đóng.
4. **Dữ liệu:** mã hàng, nhà cung cấp, khách hàng, pháp nhân, số lượng, tiền tệ, ngày hiệu lực.
5. **Trạng thái:** draft, submitted, approved, posted, rejected, pending, reconciled.
6. **Kiểm soát:** quyền, phê duyệt, giới hạn, đối chiếu, SoD và audit.
7. **Hệ thống:** ERP, WMS, MES, CRM, ngân hàng, e-invoice, data platform.
8. **Đầu ra:** hàng được nhận, đơn được giao, công nợ được ghi nhận, số dư được đối soát.

### 3.3. Không đào tạo theo sơ đồ tổ chức đơn thuần

Một quy trình có thể đi ngang qua nhiều phòng ban. Người học cần thấy luồng công việc thực tế thay vì chỉ học chức năng của phòng mình. Ví dụ, nhận hàng có thể do kho thực hiện nhưng kết quả ảnh hưởng tới mua hàng, quản lý tồn, AP và GL. Đào tạo từng bộ phận riêng mà không có buổi nối quy trình sẽ bỏ qua điểm bàn giao.

## 4. Thiết kế mục tiêu học theo vai trò và kết quả

Mục tiêu học phải mô tả hành vi quan sát được. Tránh mục tiêu chung như “hiểu ERP” hoặc “nắm quy trình”.

| Vai trò | Năng lực cần thể hiện |
|---|---|
| Người yêu cầu mua | Tạo yêu cầu đủ thông tin, chọn đúng mã và theo dõi trạng thái |
| Người duyệt mua | Kiểm tra nhu cầu, ngân sách, thẩm quyền và xung đột lợi ích |
| Nhân viên mua hàng | Chuyển yêu cầu thành PO, xử lý thay đổi và theo dõi nhà cung cấp |
| Nhân viên kho | Đối chiếu hàng thực nhận với PO, ghi nhận thiếu/thừa/hư hỏng |
| Kế toán AP | Khớp PO, receipt và invoice; xử lý mismatch theo quyền |
| Kế toán GL | Kiểm tra posting, kỳ, tài khoản và đối soát |
| Quản lý bán hàng | Theo dõi đơn, hạn mức, phê duyệt ngoại lệ |
| Nhân viên giao hàng | Xác nhận picking, shipment và bằng chứng bàn giao |
| Key user | Hướng dẫn đồng nghiệp, nhận diện lỗi và ghi ticket có đủ thông tin |
| IT/Operations | Theo dõi interface, batch, log và runbook mà không tự quyết định nghiệp vụ |

### 4.1. Viết mục tiêu theo động từ

Dùng các động từ như:
- Xác định.
- Kiểm tra.
- Phân biệt.
- Tạo.
- Phê duyệt.
- Đối chiếu.
- Từ chối.
- Ghi nhận ngoại lệ.
- Escalate.
- Giải thích kết quả.

Ví dụ: “Người học đối chiếu PO, phiếu nhận và hóa đơn, xác định dòng sai lệch, giữ hóa đơn ở trạng thái chờ và chuyển tới owner có thẩm quyền” có thể quan sát và đánh giá được.

## 5. Phân nhóm người học và lộ trình đào tạo

Không phải mọi người dùng cần học toàn bộ quy trình với cùng mức chi tiết. Thiết kế theo vai trò, tần suất thực hiện, mức rủi ro và quyền quyết định.

### 5.1. Các nhóm học viên

- **End user:** thực hiện tác vụ hằng ngày và nhận biết khi nào cần hỗ trợ.
- **Key user/champion:** hiểu sâu quy trình, tham gia UAT, hỗ trợ đơn vị và phân loại vấn đề.
- **Process owner:** hiểu thiết kế, kiểm soát, ngoại lệ, KPI và trách nhiệm phê duyệt.
- **Manager/approver:** kiểm tra yêu cầu, quyết định theo hạn mức và xử lý trường hợp cần escalation.
- **Finance/control user:** hiểu tác động kế toán, kỳ, đối soát và audit.
- **IT/Operations:** hiểu luồng tích hợp, trạng thái kỹ thuật, giám sát và khôi phục.
- **Support/service desk:** hiểu cách hỏi thông tin, phân loại ticket và chuyển đúng owner.

### 5.2. Lộ trình theo độ sâu

| Cấp độ | Nội dung | Kết quả |
|---|---|---|
| Awareness | Mục tiêu, phạm vi, thay đổi và tác động | Biết vì sao và khi nào thay đổi |
| Process overview | Luồng đầu-cuối và vai trò | Hiểu điểm bắt đầu/kết thúc |
| Role-based learning | Công việc và kiểm soát theo vai trò | Biết trách nhiệm của mình |
| Guided practice | Thực hành có hướng dẫn | Thực hiện đúng happy path |
| Scenario practice | Ngoại lệ và bàn giao liên phòng ban | Xử lý tình huống thực tế |
| Proficiency assessment | Bài thực hành độc lập | Chứng minh năng lực |
| On-the-job support | Hỗ trợ trong công việc thật | Duy trì cách làm đúng |

Người phê duyệt và người xử lý ngoại lệ cần đào tạo sâu về kiểm soát, thẩm quyền và bằng chứng. Người dùng chỉ tra cứu trạng thái không cần học quyền quản trị hoặc cấu hình.

## 6. Dạy điểm bàn giao giữa các bộ phận

Điểm bàn giao là nơi một vai trò hoàn thành đầu ra và vai trò khác tiếp nhận trách nhiệm. Đây thường là nơi phát sinh chậm trễ, dữ liệu thiếu hoặc tranh luận về ownership.

Mỗi điểm bàn giao cần giải thích:
- Điều kiện để chuyển bước.
- Đầu ra và chứng từ cần có.
- Trạng thái trước/sau bàn giao.
- Người gửi và người nhận.
- SLA hoặc thời hạn xử lý.
- Cách xác nhận đã tiếp nhận.
- Cách xử lý khi thiếu dữ liệu hoặc bị từ chối.
- Bằng chứng cần lưu.

| Bàn giao | Người gửi | Người nhận | Điều kiện nhận |
|---|---|---|---|
| Purchase request → Buyer | Người yêu cầu | Mua hàng | Nhu cầu, mã, số lượng và ngân sách đủ |
| PO → Warehouse | Mua hàng | Kho | PO đã duyệt và đúng địa điểm |
| Goods receipt → AP | Kho | Kế toán AP | Receipt hợp lệ, có PO reference |
| Sales order → Warehouse | Bán hàng | Kho | Đơn được xác nhận và đủ điều kiện xuất |
| Shipment → Billing | Kho/vận tải | Kế toán AR | Bằng chứng giao hàng theo policy |
| Timesheet → Payroll | Nhân viên/quản lý | Payroll | Công đã được duyệt theo kỳ |
| Payroll → Finance/Treasury | Payroll | Kế toán/Thủ quỹ | Bảng lương duyệt, tổng kiểm soát khớp |
| Journal → Controller | Kế toán | Controller | Chứng từ và supporting evidence đầy đủ |

Người học phải biết từ chối hoặc trả lại đầu vào không đạt điều kiện. Không nên dạy họ “làm tiếp cho xong” bằng cách bỏ qua kiểm soát.

## 7. Đào tạo quy trình Procure-to-Pay

Procure-to-Pay (P2P) đi từ nhu cầu mua tới thanh toán nhà cung cấp. Đây là ví dụ tốt để dạy mối liên hệ giữa yêu cầu, phê duyệt, mua hàng, kho và kế toán.

### 7.1. Luồng đầu-cuối

1. Bộ phận yêu cầu tạo purchase requisition.
2. Quản lý kiểm tra nhu cầu, ngân sách và phê duyệt.
3. Mua hàng tạo PO và gửi nhà cung cấp.
4. Nhà cung cấp giao hàng.
5. Kho đối chiếu PO, số lượng và chất lượng.
6. ERP ghi nhận goods receipt hoặc exception.
7. AP nhận hóa đơn và thực hiện matching.
8. Kế toán xử lý mismatch hoặc hold.
9. Người có thẩm quyền duyệt thanh toán.
10. Treasury phát hành payment instruction.
11. Ngân hàng phản hồi và gửi sao kê.
12. Kế toán đối soát khoản phải trả và tiền ngân hàng.

### 7.2. Những điều người học cần hiểu

- PO được duyệt là căn cứ mua, không phải bằng chứng hàng đã nhận.
- Goods receipt phản ánh hàng thực nhận theo quy trình, không tự chứng minh hóa đơn hợp lệ.
- Hóa đơn cần đối chiếu với PO và receipt theo chính sách.
- Sai lệch giá, lượng, thuế hoặc nhà cung cấp phải được đưa vào exception.
- ACK ngân hàng nhận tệp không đồng nghĩa tiền đã chuyển.
- Không gửi lại lệnh thanh toán đang có kết quả chưa xác định.
- Chỉ đóng công nợ theo bằng chứng và quy tắc kế toán.

### 7.3. Bài tập

Nhà cung cấp giao 95 đơn vị trong khi PO là 100. Học viên phải:
- Ghi nhận số thực nhận theo quy trình.
- Xác định 5 đơn vị thiếu.
- Không sửa số PO để làm khớp receipt.
- Thông báo mua hàng và owner xử lý giao thiếu.
- Giải thích AP cần kiểm tra gì nếu hóa đơn ghi 100 đơn vị.

Đánh giá dựa trên việc giữ đúng số liệu thực tế, phân công xử lý và không tạo nghĩa vụ thanh toán ngoài bằng chứng.

## 8. Đào tạo quy trình Order-to-Cash

Order-to-Cash (O2C) đi từ đơn hàng khách tới thu tiền và đối soát. Người dùng bán hàng, kho, vận tải, AR và treasury phải hiểu các trạng thái khác nhau trong cùng chuỗi.

### 8.1. Luồng đầu-cuối

1. Nhận yêu cầu/đơn hàng khách.
2. Kiểm tra customer master, giá, hạn mức và điều kiện bán.
3. Xác nhận đơn.
4. Kiểm tra tồn khả dụng và giữ hàng.
5. Picking, packing và goods issue.
6. Bàn giao vận tải và xác nhận giao hàng.
7. Lập hóa đơn.
8. Ghi nhận AR.
9. Nhận tiền hoặc thông báo chuyển khoản.
10. Match receipt với hóa đơn.
11. Xử lý thiếu tiền, phí, trả hàng hoặc tranh chấp.
12. Đóng khoản phải thu và đối soát GL.

### 8.2. Điểm cần dạy

- Đơn được xác nhận không có nghĩa hàng đã giao.
- Hàng đã pick không nhất thiết đã goods issue.
- Hóa đơn và bằng chứng giao hàng phải tuân theo điều kiện ghi nhận.
- Khách thanh toán một phần cần được phân bổ đúng.
- Khoản thu chưa rõ reference phải vào exception, không tự match chỉ theo số tiền.
- Credit note, return và reversal phải có liên kết chứng từ gốc.

### 8.3. Bài tập

Một đơn có ba dòng hàng; kho chỉ giao hai dòng và dòng thứ ba đang chờ. Người học phải thể hiện trạng thái từng dòng, chứng từ giao hàng, phần có thể lập hóa đơn theo policy và cách thông báo cho bán hàng. Không được đánh dấu toàn bộ đơn hoàn tất nếu còn dòng chưa xử lý.

## 9. Đào tạo Record-to-Report và đóng kỳ

Record-to-Report (R2R) nối nghiệp vụ với sổ cái và báo cáo tài chính. Đào tạo cần giải thích dữ liệu từ subledger đi vào GL, kiểm soát kỳ và trách nhiệm của controller.

### 9.1. Luồng đầu-cuối

1. Nhận chứng từ từ AP, AR, inventory, payroll, fixed assets và các phân hệ.
2. Kiểm tra master data, account mapping và posting date.
3. Post hoặc xử lý chứng từ bị lỗi.
4. Chạy allocation, depreciation, valuation và accrual theo lịch.
5. Đối soát subledger với GL.
6. Kiểm tra suspense/clearing và giao dịch chưa xử lý.
7. Review journal và phê duyệt.
8. Đóng kỳ theo quyền.
9. Tạo báo cáo và snapshot được duyệt.
10. Xử lý late adjustment theo policy.

### 9.2. Điều người học phải phân biệt

- Document date, posting date và event date.
- Draft, approved, posted, reversed và cleared.
- Số dư chi tiết và tài khoản kiểm soát.
- Giao dịch đang chờ và giao dịch đã ghi sổ.
- Điều chỉnh kỳ hiện tại và restatement kỳ đã chốt.
- Người lập, người duyệt và người post.

### 9.3. Bài tập

Một chứng từ có ngày nghiệp vụ cuối tháng nhưng posting date thuộc tháng sau. Học viên phải giải thích báo cáo nào sử dụng trường thời gian nào, cần bằng chứng gì và ai quyết định xử lý cutoff. Không tự sửa ngày để làm báo cáo khớp.

## 10. Đào tạo quy trình Kho và Sản xuất

### 10.1. Kho

Đào tạo cần nối:
- Kế hoạch nhận hàng.
- PO/transfer order.
- Kiểm tra hàng thực tế.
- Receipt và putaway.
- Picking và packing.
- Goods issue/shipment.
- Cycle count/stock count.
- Điều chỉnh tồn và phê duyệt.
- Đối chiếu WMS với ERP.

Người học cần hiểu mã hàng, đơn vị tính, lot/serial, vị trí, trạng thái chất lượng và ownership. Họ phải biết không tự điều chỉnh tồn để khớp báo cáo khi chưa có kiểm kê và phê duyệt.

### 10.2. Sản xuất

Đào tạo cần nối:
- Demand và production planning.
- BOM, routing và work center.
- Material issue.
- Shop-floor confirmation.
- Scrap/rework.
- Quality inspection.
- Finished goods receipt.
- Costing và variance.

Một xác nhận sản lượng có thể ảnh hưởng tồn nguyên liệu, bán thành phẩm, thành phẩm và chi phí. Người dùng phải hiểu quan hệ này để không xác nhận lặp hoặc nhập sai đơn vị.

### 10.3. Bài tập liên bộ phận

Một lệnh sản xuất cần 100 đơn vị nguyên liệu nhưng kho chỉ cấp được 90. Học viên lập kế hoạch, kho và sản xuất phải phối hợp để:
- Xác định thiếu hụt.
- Kiểm tra tồn và nhu cầu khác.
- Ghi nhận cấp thực tế.
- Điều chỉnh kế hoạch qua thẩm quyền.
- Không xác nhận tiêu hao 100 nếu mới cấp 90.
- Theo dõi ảnh hưởng tới lịch hoàn thành.

## 11. Đào tạo HR, Chấm công và Payroll

Quy trình HR/payroll đi qua hồ sơ nhân viên, phân công tổ chức, quản lý, chấm công, phê duyệt, tính lương, kế toán và thanh toán.

### 11.1. Các điểm nối

- HR master data và ngày hiệu lực.
- Đơn vị, cost center và quản lý.
- Lịch làm việc, timesheet và leave.
- OT và phê duyệt.
- Payroll calculation và payroll lock.
- Cost allocation và GL.
- Advance, deduction và payable.
- Payment file, bank statement và reconciliation.
- Phân quyền sau điều chuyển hoặc nghỉ việc.

### 11.2. Những điều cần dạy

- Phân bổ theo ngày làm việc và khoảng hiệu lực.
- Không dùng đơn vị hiện tại để ghi đè lịch sử.
- Không sửa bảng lương đã khóa; dùng quy trình adjustment.
- Phân biệt chi phí, khoản phải trả, tạm ứng và dòng tiền.
- Không coi ACK tệp lương là bằng chứng thanh toán.
- Giữ phân tách giữa người lập, người duyệt, người post và người phát hành.
- Bảo vệ dữ liệu lương và hồ sơ cá nhân.

### 11.3. Bài tập

Một nhân viên chuyển cost center giữa tháng và có OT được duyệt bổ sung ở kỳ sau. Người học phải xác định ngày làm việc gốc, cost center chịu chi phí, chứng từ adjustment, người duyệt và báo cáo theo kỳ ghi sổ so với tháng làm việc.

## 12. Đào tạo quy trình tích hợp và xử lý ngoại lệ

Người dùng không cần biết mọi chi tiết kỹ thuật của middleware, nhưng cần biết trạng thái nào có ý nghĩa nghiệp vụ, khi nào chờ và khi nào phải báo hỗ trợ.

### 12.1. Trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành động người dùng |
|---|---|---|
| Draft | Chưa gửi | Kiểm tra và hoàn thiện |
| Submitted | Đã gửi từ hệ thống nguồn | Theo dõi kết quả |
| Received/ACK | Hệ thống đích/kênh nhận đã tiếp nhận | Chưa tự coi là hoàn tất nghiệp vụ |
| Pending | Chưa có kết quả cuối | Chờ theo SLA hoặc hỏi owner |
| Rejected | Bị từ chối có lý do | Đọc reject reason, sửa theo workflow |
| Unknown outcome | Mất phản hồi, chưa biết đã xử lý chưa | Không gửi lại ngay; yêu cầu inquiry |
| Completed/Posted | Đã hoàn tất theo định nghĩa quy trình | Kiểm tra chứng từ đích |
| Reconciled | Đã đối soát | Lưu bằng chứng và đóng theo policy |

### 12.2. Hành vi an toàn cần dạy

- Không gửi lại giao dịch chỉ vì màn hình chậm.
- Không tạo chứng từ thay thế khi trạng thái cũ chưa rõ.
- Ghi mã chứng từ, thời điểm, môi trường và correlation/reference.
- Phân biệt lỗi dữ liệu với lỗi kết nối.
- Chuyển ticket tới đúng owner.
- Không tự sửa mapping, master data hoặc payload ngoài quyền.
- Không dùng tài khoản đồng nghiệp để tiếp tục quy trình.

### 12.3. Bài tập

Một giao dịch gửi đi nhưng người dùng không nhận được phản hồi. Học viên phải xác định trạng thái, thông tin cần ghi ticket, việc không được làm và đầu mối cần inquiry. Chấm điểm dựa trên việc tránh tạo giao dịch trùng.

## 13. Dạy kiểm soát, phân quyền và trách nhiệm

Quy trình xuyên phòng ban chứa nhiều điểm kiểm soát. Đào tạo cần giải thích mục đích kiểm soát và hậu quả nếu bỏ qua.

### 13.1. Kiểm soát thường gặp

- Approval limit và delegation.
- Separation of Duties.
- Role theo pháp nhân, đơn vị, plant và cost center.
- Kiểm soát master data.
- Duplicate prevention/idempotency.
- Reconciliation và control total.
- Posting period/cutoff.
- Audit trail.
- Access review và thu hồi quyền tạm.
- Bảo vệ dữ liệu nhạy cảm.

### 13.2. Dạy quyền theo hành vi

Người dùng phải biết:
- Họ có thể tạo hoặc sửa loại giao dịch nào.
- Ai có quyền duyệt.
- Khi nào hệ thống từ chối và cần chuyển ai.
- Vì sao không được chia sẻ tài khoản.
- Quyền tạm thời có thời hạn và phạm vi.
- Khi đổi vai trò hoặc nghỉ việc, quyền nào thay đổi.

Không dạy người dùng cách lách quyền bằng tài khoản khác hoặc nhờ người có quyền cao làm thay mà không có quy trình.

## 14. Phương pháp đào tạo theo tình huống

### 14.1. Walkthrough đầu-cuối

Giảng viên dẫn một giao dịch qua các bước và vai trò. Mỗi điểm dừng giải thích dữ liệu đầu vào, điều kiện, đầu ra, trạng thái và bộ phận tiếp nhận.

### 14.2. Role-play

Chia học viên thành vai trò người yêu cầu, người duyệt, kho, kế toán và support. Mỗi người chỉ thấy thông tin cần thiết cho vai trò, sau đó phải bàn giao cho người tiếp theo. Phương pháp này làm rõ trách nhiệm và phụ thuộc.

### 14.3. Scenario-based practice

Cung cấp một tình huống có dữ liệu, ràng buộc và ngoại lệ. Học viên phải chọn hành động, giải thích lý do và lưu bằng chứng.

### 14.4. Tabletop exercise

Dùng sơ đồ quy trình, thẻ sự kiện và quyết định để diễn tập mà không cần thao tác hệ thống. Phù hợp cho cutover, sự cố tích hợp, mất kết nối, sai lệch số dư hoặc quyền bị thiếu.

### 14.5. Teach-back

Sau khi học, người tham gia giải thích lại quy trình cho đồng nghiệp hoặc trình bày cách xử lý một tình huống. Giảng viên đánh giá độ chính xác và điểm kiểm soát bị bỏ sót.

### 14.6. Guided practice rồi independent practice

Bắt đầu với bài có hướng dẫn, sau đó yêu cầu người học tự hoàn thành một case mới. Không đánh giá năng lực chỉ dựa trên việc làm theo từng cú nhấp chuột của giảng viên.

## 15. Xây dựng bài thực hành liên phòng ban

Một case tốt cần có đủ dữ kiện để người học ra quyết định và kiểm tra kết quả.

### 15.1. Cấu trúc case

1. Bối cảnh doanh nghiệp và mục tiêu.
2. Các pháp nhân, đơn vị và vai trò tham gia.
3. Dữ liệu master liên quan.
4. Chứng từ đầu vào và trạng thái ban đầu.
5. Timeline sự kiện.
6. Các quy tắc nghiệp vụ và kiểm soát.
7. Một hoặc nhiều nhánh ngoại lệ.
8. Kết quả mong đợi tại từng bước.
9. Bằng chứng cần nộp.
10. Câu hỏi tự đối chiếu và tiêu chí chấm.

### 15.2. Độ khó tăng dần

- **Cấp 1:** happy path, dữ liệu đầy đủ.
- **Cấp 2:** thiếu trường hoặc sai master data.
- **Cấp 3:** nhiều phòng ban, approval và ngoại lệ.
- **Cấp 4:** giao dịch đến muộn, timeout, duplicate hoặc cutoff.
- **Cấp 5:** xử lý sự cố và đối soát sau khi phục hồi.

Không đưa quá nhiều lỗi vào một case khiến người học không biết nguyên nhân của kết quả. Mỗi nhánh cần có dữ kiện và mục tiêu đánh giá riêng.

### 15.3. Expected result phải đo được

Không viết “quy trình chạy thành công”. Hãy nêu:
- Số chứng từ được tạo.
- Trạng thái cuối.
- Số lượng và giá trị.
- Cost center hoặc pháp nhân.
- Posting period.
- Người duyệt.
- Số dư hoặc control total.
- Các giao dịch không được tạo.
- Bằng chứng cần lưu.

## 16. Tài liệu đào tạo và job aid

Tài liệu nên phục vụ cả học trước lớp, thực hành trong lớp và tra cứu khi làm việc.

| Loại tài liệu | Mục đích | Nội dung cần có |
|---|---|---|
| Process map | Hiểu luồng đầu-cuối | Vai trò, trạng thái, bàn giao, hệ thống |
| Role guide | Hiểu trách nhiệm | Công việc, quyền, đầu vào/đầu ra |
| SOP/work instruction | Thực hiện quy trình | Bước, điều kiện, kiểm soát, ngoại lệ |
| Quick reference card | Tra cứu nhanh | Thao tác thường gặp, lưu ý và đầu mối |
| Scenario workbook | Thực hành | Dữ liệu, case, expected result |
| Decision tree | Chọn hành động | Điều kiện, nhánh, escalation |
| FAQ | Trả lời câu hỏi lặp lại | Câu hỏi, câu trả lời, link nguồn |
| Video/demo | Quan sát thao tác | Quy trình ngắn, phiên bản hệ thống |
| Runbook | Vận hành và xử lý sự cố | Trigger, bước xử lý, owner, rollback |
| Knowledge article | Tra cứu lâu dài | Triệu chứng, nguyên nhân, cách xử lý |

### 16.1. Tiêu chuẩn tài liệu

Mỗi tài liệu quan trọng cần có:
- Document ID và tiêu đề.
- Process owner và content owner.
- Đối tượng sử dụng.
- Phiên bản và ngày hiệu lực.
- Hệ thống/môi trường áp dụng.
- Tiền điều kiện và quyền cần có.
- Các bước, kiểm soát và ngoại lệ.
- Liên kết tới tài liệu liên quan.
- Lịch sử thay đổi và người phê duyệt.

Ảnh chụp màn hình cần có chú thích, dùng dữ liệu giả lập/masked và phản ánh đúng phiên bản hệ thống được đào tạo. Không để ảnh chứa mật khẩu, token, dữ liệu lương hoặc thông tin cá nhân thật.

## 17. Môi trường và dữ liệu đào tạo

Môi trường học tập phải đủ giống quy trình thực tế nhưng an toàn và có thể reset.

### 17.1. Yêu cầu môi trường

- Tách khỏi production.
- Role theo vai trò học viên.
- Dữ liệu giả lập hoặc đã mask.
- Tích hợp được mô phỏng hoặc kiểm soát.
- Có log để giảng viên kiểm tra.
- Có cơ chế reset theo lớp hoặc nhóm.
- Không phát sinh giao dịch thật tới ngân hàng, nhà cung cấp hoặc khách hàng.
- Có hướng dẫn khi môi trường không khả dụng.

### 17.2. Bộ dữ liệu thực hành

Nên có:
- Master data và quan hệ tham chiếu hợp lệ.
- Dữ liệu đầu vào đủ cho happy path.
- Bản ghi lỗi có chủ đích cho negative test.
- Số dư hoặc trạng thái ban đầu đã xác nhận.
- Mã giao dịch riêng cho từng học viên/nhóm.
- Kết quả kỳ vọng và dữ liệu đối chiếu.
- Cleanup/reset plan.

### 17.3. Kiểm soát dữ liệu

Không sao chép dữ liệu production vào lớp học nếu chưa được phê duyệt và bảo vệ theo chính sách. Dùng tài khoản giả lập, số tiền và tên đối tượng giả lập. Phân quyền truy cập thư mục bài tập, tránh chia sẻ dữ liệu của nhóm khác.

## 18. Đánh giá năng lực người học

Đánh giá cần đo khả năng hoàn thành quy trình và giải thích kiểm soát, không chỉ ghi nhận tham dự.

### 18.1. Các phương pháp

- Câu hỏi kiểm tra kiến thức.
- Walkthrough và teach-back.
- Thực hành trên môi trường đào tạo.
- Case đầu-cuối theo nhóm.
- Kiểm tra nhánh ngoại lệ.
- Quan sát thao tác và cách bàn giao.
- Review chứng từ và reconciliation.
- Manager sign-off theo vai trò.

### 18.2. Rubric tham khảo

| Tiêu chí | Tỷ trọng tham khảo | Bằng chứng |
|---|---:|---|
| Hiểu luồng và vai trò | 15% | Giải thích process map |
| Dữ liệu và chứng từ | 20% | Nhập đúng và truy vết |
| Trình tự và bàn giao | 15% | Chuyển đúng người, đúng trạng thái |
| Kiểm soát và phê duyệt | 20% | Không bỏ qua SoD/approval |
| Xử lý ngoại lệ | 15% | Chọn hành động và escalation đúng |
| Đối soát/kết quả cuối | 15% | Số lượng, giá trị, trạng thái khớp |

Tỷ trọng là ví dụ để thiết kế rubric; process owner phải điều chỉnh theo rủi ro. Một lỗi critical như bỏ qua phê duyệt hoặc tạo thanh toán trùng có thể khiến bài không đạt dù tổng điểm số học cao.

### 18.3. Tiêu chí đạt

- Hoàn thành các bước bắt buộc.
- Dữ liệu và kết quả nằm trong expected range.
- Không bỏ qua kiểm soát critical.
- Xử lý đúng ngoại lệ hoặc biết dừng và escalation.
- Lưu đủ evidence.
- Giải thích được đầu ra ảnh hưởng tới bộ phận tiếp theo.

Người chưa đạt cần học bổ sung và thực hành lại. Không cấp quyền production chỉ dựa trên điểm danh.

## 19. Đào tạo key user và mô hình hỗ trợ đồng nghiệp

Key user là cầu nối giữa dự án và đơn vị vận hành. Họ cần đào tạo sâu hơn end user.

Key user cần:
- Hiểu process map và thiết kế được duyệt.
- Biết vai trò và quyền của từng nhóm.
- Thực hiện được happy path và các ngoại lệ thường gặp.
- Hướng dẫn đồng nghiệp mà không chia sẻ tài khoản.
- Thu thập thông tin ticket có cấu trúc.
- Phân biệt lỗi thao tác, dữ liệu, quyền, tích hợp và cấu hình.
- Biết khi nào phải chuyển process owner hoặc IT.
- Biết phiên bản SOP và FAQ hiện hành.
- Tham gia UAT, readiness và hypercare.
- Chuyển giao tri thức cho người thay thế.

### 19.1. Train-the-trainer

1. Chọn key user theo đơn vị và quy trình.
2. Đào tạo sâu về process, control và scenario.
3. Hướng dẫn cách giảng, demo và đánh giá.
4. Cho key user thực hiện teach-back.
5. Đánh giá chất lượng truyền đạt.
6. Cung cấp tài liệu chuẩn và cách cập nhật.
7. Theo dõi câu hỏi và phản hồi từ lớp thực tế.

Key user không được tự thay đổi quy trình hoặc đưa ra hướng dẫn trái với thiết kế đã duyệt. Nếu phát hiện bất cập, họ ghi nhận và chuyển tới owner.

## 20. Đào tạo cho cutover, go-live và hypercare

Đào tạo phải chuẩn bị cả công việc trước chuyển đổi và cách vận hành khi hệ thống mới mở.

### 20.1. Trước cutover

Người dùng cần biết:
- Giao dịch nào phải hoàn tất trước cutoff.
- Chứng từ mở nào được chuyển hoặc xử lý riêng.
- Dữ liệu nào cần kiểm tra sau migration.
- Thời gian hệ thống cũ dừng.
- Ai được phép nhập dữ liệu trong cửa sổ cutover.
- Cách báo lỗi dữ liệu và quyền.
- Việc không được làm, như nhập đồng thời hai hệ thống ngoài hướng dẫn.

### 20.2. Trong ngày go-live

Người dùng cần:
- Đăng nhập đúng tài khoản và xác nhận role.
- Tra cứu SOP/quick guide.
- Thực hiện giao dịch đầu tiên có giám sát khi cần.
- Kiểm tra trạng thái và chứng từ đầu ra.
- Báo lỗi với transaction ID, thời điểm và bước thao tác.
- Không tự gửi lại giao dịch có kết quả chưa rõ.
- Biết kênh hỗ trợ và thời gian trực.

### 20.3. Hypercare

Đào tạo đội hỗ trợ về:
- Phân loại incident và service request.
- Câu hỏi cần hỏi để tái hiện lỗi.
- Mức độ ưu tiên và escalation.
- Cách tra log/reference theo quyền.
- Hướng dẫn workaround đã được duyệt.
- Cách cập nhật trạng thái cho người dùng.
- Cách bổ sung FAQ và knowledge article.

Workaround phải có owner, phạm vi, thời hạn và phê duyệt; không biến workaround thành quy trình chính thức mà không review.

## 21. Đo lường hiệu quả đào tạo

Không chỉ đo số người tham dự. Cần đánh giá khả năng thực hiện và tác động sau đào tạo.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Training coverage | Người được đào tạo / người cần đào tạo | Độ bao phủ |
| Completion rate | Người hoàn thành / người được chỉ định | Hoàn thành chương trình |
| Assessment pass rate | Người đạt / người được đánh giá | Mức nắm kiến thức |
| Practical proficiency | Người hoàn thành case đạt / người thực hành | Năng lực thao tác/quy trình |
| Cross-functional handoff accuracy | Bàn giao đúng / tổng lượt bàn giao kiểm tra | Hiểu ranh giới trách nhiệm |
| Critical control adherence | Lượt tuân thủ kiểm soát / lượt kiểm tra | An toàn quy trình |
| Repeat error rate | Lỗi thao tác lặp lại theo loại | Điểm cần đào tạo thêm |
| Time to proficiency | Thời gian tới khi người dùng tự làm đạt | Tốc độ thành thạo |
| Training feedback closure | Phản hồi được xử lý / phản hồi cần xử lý | Chất lượng cải tiến |
| Post-go-live support demand | Ticket do thiếu hiểu biết quy trình | Khoảng trống đào tạo |

### 21.1. Phân tích theo nhóm

Xem kết quả theo vai trò, đơn vị, ca làm, ngôn ngữ và quy trình. Một tỷ lệ hoàn thành toàn công ty cao có thể che giấu việc nhân viên kho ca đêm chưa được đào tạo hoặc nhóm AP chưa hiểu matching.

### 21.2. Dùng dữ liệu vận hành có trách nhiệm

Ticket và log sau go-live có thể cho biết nơi người dùng thường gặp khó khăn. Chỉ dùng dữ liệu theo quyền, mục đích và chính sách; tránh gán mọi lỗi hệ thống thành lỗi người dùng. Phân biệt lỗi quy trình, cấu hình, dữ liệu, tích hợp và năng lực.

## 22. RACI cho đào tạo quy trình

| Hoạt động | Sponsor | OCM/Training lead | Process owner | Key user | IT/Operations | Line manager |
|---|---|---|---|---|---|---|
| Phê duyệt mục tiêu đào tạo | A | R | C | I | I | C |
| Xác định impact và audience | I | R | A | C | C | C |
| Thiết kế nội dung quy trình | I | R | A | C | C | I |
| Chuẩn bị môi trường/dữ liệu | I | C | C | I | A/R | I |
| Xây dựng bài thực hành | I | R | A | R | C | I |
| Tổ chức lớp | I | A/R | C | R | C | C |
| Đánh giá năng lực | I | R | A | R | C | C |
| Xác nhận readiness đơn vị | I | C | C | R | C | A |
| Cập nhật tài liệu sau go-live | I | R | A | R | C | C |
| Bàn giao đào tạo sang BAU | I | R | A | C | R | C |

A = chịu trách nhiệm cuối cùng; R = thực hiện; C = tham vấn; I = được thông báo. Điều chỉnh RACI theo mô hình dự án nhưng phải có một owner chịu trách nhiệm cuối cho từng đầu ra.

## 23. Tình huống thực hành: đào tạo P2P xuyên phòng ban

**Bối cảnh giả định:** Doanh nghiệp triển khai ERP cho quy trình mua hàng, kho và AP. Một PO đã được duyệt cho 100 đơn vị hàng hóa. Nhà cung cấp giao 95 đơn vị; 5 đơn vị còn thiếu. Hóa đơn nhà cung cấp lại ghi đủ 100 đơn vị. Kho đã ghi nhận receipt 95; AP nhận hóa đơn và hệ thống hiển thị mismatch. Người dùng mới chỉ được đào tạo thao tác tạo PO và nhập hóa đơn, chưa học quy trình đầu-cuối.

### 23.1. Nhiệm vụ của học viên

1. Vẽ luồng từ purchase requisition đến payment.
2. Xác định ai chịu trách nhiệm cho PO, receipt, invoice matching và payment approval.
3. Nêu chứng từ và trạng thái tại từng điểm bàn giao.
4. Giải thích vì sao receipt phải phản ánh 95 đơn vị thực nhận.
5. Xác định AP phải làm gì với hóa đơn 100 đơn vị.
6. Nêu cách mua hàng xử lý 5 đơn vị thiếu.
7. Xác định ai có quyền sửa PO, nhận bổ sung hoặc duyệt ngoại lệ.
8. Giải thích khi nào khoản phải trả có thể được ghi nhận/thanh toán theo policy.
9. Nêu bằng chứng cần lưu trước khi đóng case.
10. Trình bày cách hướng dẫn người dùng mới tránh lặp lỗi này.

### 23.2. Gợi ý tự đối chiếu

- PO đã duyệt là cam kết mua 100 đơn vị, không phải bằng chứng hàng đã nhận.
- Kho ghi nhận 95 đơn vị theo thực tế và liên kết với PO.
- AP không tự sửa receipt thành 100 để khớp hóa đơn; hóa đơn phải vào trạng thái mismatch/hold theo cấu hình.
- Mua hàng liên hệ nhà cung cấp và xác định giao thiếu, giao sau hay điều chỉnh hóa đơn.
- Nếu nhà cung cấp giao bổ sung, kho tạo receipt cho phần thực nhận còn lại theo quy trình.
- Nếu hóa đơn cần điều chỉnh, AP nhận hóa đơn thay thế/credit note theo policy.
- Người có thẩm quyền duyệt thay đổi PO hoặc ngoại lệ; người lập không tự duyệt.
- Payment chỉ thực hiện sau khi các điều kiện kiểm soát và matching theo policy đạt.
- Evidence gồm PO, receipt 95, hóa đơn, mismatch log, trao đổi/điều chỉnh được duyệt và kết quả đối soát.
- Người dùng cần được học cả điểm bàn giao và nhánh lỗi, không chỉ thao tác tạo PO hoặc nhập invoice.

## 24. Bộ đánh giá sau đào tạo

| Test ID | Năng lực | Câu hỏi/thực hành | Kết quả mong đợi |
|---|---|---|---|
| TRN-01 | Hiểu quy trình | Vẽ P2P đầu-cuối | Đúng vai trò và điểm bàn giao |
| TRN-02 | Hiểu chứng từ | Phân biệt PO, receipt và invoice | Không coi các chứng từ thay thế nhau |
| TRN-03 | Kiểm soát | Hóa đơn 100, receipt 95 | Giữ mismatch, không tự sửa receipt |
| TRN-04 | Phân quyền | Người lập tự duyệt | Nhận diện vi phạm SoD |
| TRN-05 | Ngoại lệ | Thiếu hàng | Chuyển đúng owner và giữ trạng thái |
| TRN-06 | Đối soát | Kiểm tra payment eligibility | Có bằng chứng matching/approval |
| TRN-07 | Bàn giao | Chuyển case từ kho sang AP | Đủ reference và trạng thái |
| TRN-08 | Tích hợp | Không có phản hồi sau gửi | Không gửi lại ngay, thực hiện inquiry |
| TRN-09 | Audit | Yêu cầu evidence | Lưu đúng chứng từ, log và approver |
| TRN-10 | Teach-back | Hướng dẫn đồng nghiệp | Giải thích được mục tiêu và ngoại lệ |

Người học cần đạt các tiêu chí critical về số lượng thực nhận, matching, quyền và phê duyệt. Nếu sai một kiểm soát critical, phải đào tạo lại phần đó và thực hành lại trước khi được xác nhận năng lực.

## 25. Quản trị cập nhật tài liệu và đào tạo liên tục

ERP thay đổi theo release, cấu hình, quy trình và chính sách. Tài liệu đào tạo phải có owner và vòng đời.

### 25.1. Trigger cập nhật

- Thay đổi quy trình hoặc approval matrix.
- Thay đổi role/authorization.
- Thay đổi giao diện ảnh hưởng thao tác.
- Thay đổi mapping hoặc integration contract.
- Thay đổi chart of accounts, kỳ hoặc quy tắc hạch toán.
- Thay đổi chính sách dữ liệu hoặc bảo mật.
- Incident cho thấy người dùng hiểu sai bước kiểm soát.
- Phản hồi UAT/hypercare lặp lại.
- Thay đổi pháp lý hoặc chính sách nội bộ.

### 25.2. Quy trình cập nhật

1. Process owner ghi nhận yêu cầu.
2. Đánh giá ảnh hưởng tới vai trò và tài liệu.
3. Cập nhật process map, SOP, job aid và bài tập liên quan.
4. Kiểm tra nội dung với system owner và control owner.
5. Phê duyệt version mới.
6. Thông báo người dùng bị ảnh hưởng.
7. Đào tạo lại khi thay đổi tác động tới năng lực.
8. Thu hồi hoặc đánh dấu bản cũ hết hiệu lực.
9. Lưu lịch sử và bằng chứng hoàn thành.

### 25.3. Kiểm soát phiên bản

Tài liệu phải thể hiện version, ngày hiệu lực, owner và phạm vi áp dụng. Người dùng cần có thể nhận biết bản hiện hành. Không để file tải xuống cũ tiếp tục được chia sẻ như hướng dẫn chính thức.

## 26. Checklist nghiệm thu chương trình đào tạo quy trình

1. **Quy trình đầu-cuối rõ:** có trigger, điểm kết thúc, đầu vào và đầu ra.
2. **Vai trò đầy đủ:** người tạo, kiểm tra, duyệt, thực hiện và đối soát.
3. **Điểm bàn giao được dạy:** điều kiện, chứng từ, trạng thái và owner nhận.
4. **Mục tiêu đo được:** hành vi và kết quả quan sát được theo vai trò.
5. **Nội dung theo nhóm:** end user, key user, manager, finance và operations.
6. **Kiểm soát được giải thích:** approval, SoD, quyền, audit và reconciliation.
7. **Ngoại lệ được thực hành:** reject, mismatch, pending, duplicate và late data.
8. **Case đầu-cuối có expected result:** dữ liệu, số lượng, giá trị, trạng thái và evidence.
9. **Môi trường an toàn:** tách production, dữ liệu giả lập/masked, role phù hợp.
10. **Tài liệu có owner:** process map, SOP, job aid, FAQ, runbook và version.
11. **Giảng viên/key user sẵn sàng:** hiểu quy trình và đạt teach-back.
12. **Đánh giá năng lực:** có rubric và tiêu chí critical.
13. **Đào tạo theo ca/địa điểm:** không bỏ sót nhóm ít dùng email hoặc làm ngoài giờ.
14. **Cutover/go-live:** người dùng biết cutoff, việc cuối và kênh hỗ trợ.
15. **Hypercare:** support team biết phân loại, escalation và cập nhật knowledge.
16. **Readiness đo được:** coverage, proficiency, handoff và action completion.
17. **Bảo mật:** dữ liệu và tài khoản thực hành được bảo vệ.
18. **Tài liệu được cập nhật:** có trigger, owner và version control.
19. **Sign-off:** process owner, training lead và quản lý đơn vị xác nhận.
20. **Bàn giao BAU:** có owner đào tạo lâu dài và cơ chế onboarding người mới.

Đào tạo quy trình xuyên phòng ban đạt yêu cầu khi người dùng hiểu công việc của mình trong toàn chuỗi, biết đầu vào phải nhận, đầu ra phải bàn giao, kiểm soát phải tuân thủ và cách xử lý khi quy trình không diễn ra như dự kiến. Thao tác màn hình là một phần của năng lực; khả năng phối hợp, ra quyết định đúng thẩm quyền, đối soát và lưu bằng chứng mới giúp quy trình ERP vận hành bền vững sau khi dự án kết thúc.
