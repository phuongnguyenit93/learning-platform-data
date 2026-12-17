# Phỏng vấn tình huống ERP theo vai trò key user, BA hoặc tư vấn triển khai và giải thích phần tự kiểm chứng

## 1. Mục đích của phỏng vấn tình huống ERP

Phỏng vấn tình huống ERP đánh giá cách ứng viên suy nghĩ và xử lý một vấn đề triển khai hoặc vận hành có nhiều bên liên quan. Người phỏng vấn thường đưa ra một bối cảnh chưa hoàn toàn rõ, một số dữ kiện nghiệp vụ, ràng buộc về thời gian hoặc kiểm soát, rồi yêu cầu ứng viên đặt câu hỏi, phân tích nguyên nhân, đề xuất hành động và giải thích cách xác nhận kết quả.

Một câu trả lời tốt không chỉ nêu tên module hoặc chức năng ERP. Ứng viên cần chứng minh mình hiểu quy trình đầu-cuối, dữ liệu, vai trò, kiểm soát, tích hợp, tác động tới người dùng và bằng chứng cần có. Cùng một tình huống có thể có câu trả lời khác nhau tùy vai trò:

- **Key user** tập trung vào nghiệp vụ thực tế, ngoại lệ, dữ liệu đầu vào, kiểm soát tại điểm làm việc, UAT, đào tạo và xác nhận kết quả.
- **Business analyst (BA)** tập trung làm rõ nhu cầu, mô hình hóa quy trình, yêu cầu chức năng/phi chức năng, quy tắc nghiệp vụ, acceptance criteria, traceability và quản lý thay đổi yêu cầu.
- **Tư vấn triển khai** tập trung vào fit-gap, thiết kế giải pháp, cấu hình, tích hợp, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover, quản trị rủi ro và chuyển giao vận hành.

Một ứng viên có thể có kinh nghiệm ở nhiều vai trò, nhưng cần xác định mình đang trả lời từ trách nhiệm nào. Key user không nên tự nhận quyền phê duyệt kiến trúc tích hợp; BA không nên tự quyết định chính sách kế toán thay Finance; tư vấn không nên tự chấp nhận rủi ro nghiệp vụ thay chủ quy trình.

Trong phạm vi ERP_IMPLEMENTATION — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — các tình huống phỏng vấn thường đi qua nhiều giai đoạn và bộ phận. Bài này hướng dẫn cách trả lời theo vai trò, dùng dữ kiện, phân biệt giả định và chứng minh phần tự kiểm chứng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân tích yêu cầu phỏng vấn và xác định vai trò đang được đánh giá.
2. Đặt câu hỏi làm rõ trước khi đưa ra giải pháp.
3. Phân tích một tình huống P2P xuyên mua hàng, kho, AP và Finance.
4. Trả lời cùng một tình huống theo góc nhìn key user, BA và tư vấn triển khai.
5. Nhận diện rủi ro dữ liệu, phân quyền, tích hợp và kiểm soát.
6. Đề xuất UAT, tiêu chí nghiệm thu và bằng chứng.
7. Xử lý câu hỏi đào sâu, dữ kiện thiếu và ý kiến bất đồng.
8. Tự chấm câu trả lời theo rubric và giải thích vì sao đáp án đạt hoặc chưa đạt.

## 2. Khung tư duy khi nhận một câu hỏi tình huống

Không vội đưa giải pháp khi chưa biết vấn đề nằm ở đâu. Một câu trả lời có cấu trúc giúp người phỏng vấn thấy cách ứng viên đi từ dữ kiện tới quyết định.

### 2.1. Sáu bước phân tích

1. **Làm rõ bối cảnh:** đơn vị, quy trình, hệ thống, thời điểm, phạm vi và mục tiêu.
2. **Xác nhận sự kiện:** điều gì đã xảy ra, điều gì mới là giả thuyết, dữ kiện nào còn thiếu.
3. **Xác định rủi ro:** tác động tới tiền, hàng, dữ liệu, khách hàng, kiểm soát, thời hạn và vận hành.
4. **Chọn hành động an toàn:** dừng, giữ, tra cứu, đối soát, phân công điều tra hoặc dùng workaround đã được duyệt.
5. **Đưa ra phương án:** lựa chọn, owner, dependency, tiêu chí thành công và phương án dự phòng.
6. **Tự kiểm chứng:** bằng chứng nào chứng minh kết quả, ai xác nhận và điều kiện nào khiến phải dừng hoặc chuyển cấp.

### 2.2. Phân biệt dữ kiện, giả định và câu hỏi

| Loại | Cách trình bày | Ví dụ |
|---|---|---|
| Dữ kiện | Nêu điều đã được xác nhận | PO là 100 đơn vị; kho xác nhận nhận 95 |
| Giả định | Nói rõ giả định đang dùng | Giả sử chưa có tolerance được phê duyệt |
| Câu hỏi cần làm rõ | Nêu thông tin còn thiếu | Invoice đã post hay đang bị hold? |
| Kết luận tạm thời | Chỉ kết luận trong phạm vi dữ kiện | Chưa đủ căn cứ để thanh toán toàn bộ hóa đơn |
| Bằng chứng cần có | Chỉ rõ cách xác minh | PO, receipt, invoice, trạng thái match và approval log |

Không biến giả định thành sự thật. Nếu thiếu dữ kiện, hãy nói rõ câu trả lời sẽ thay đổi thế nào khi có thông tin mới.

### 2.3. Cấu trúc trả lời ngắn

Có thể dùng cấu trúc:

- Tôi hiểu vấn đề là...
- Trước khi quyết định, tôi cần xác nhận...
- Rủi ro chính là...
- Hành động đầu tiên của tôi là...
- Tôi sẽ phối hợp với...
- Kết quả được coi là đạt khi...
- Nếu điều kiện không đạt, tôi sẽ...

Đây là khung hỗ trợ tư duy, không phải đoạn văn phải học thuộc. Người phỏng vấn có thể thay đổi dữ kiện để xem ứng viên có hiểu nguyên tắc hay chỉ nhớ mẫu câu.

## 3. Tình huống nền: chênh lệch PO, hàng nhận và hóa đơn

### 3.1. Bối cảnh doanh nghiệp

Công ty VN01 đang triển khai ERP cho quy trình mua hàng và phải trả. Một nhà cung cấp giao hàng cho đơn mua PO-701. Bộ phận kho ghi nhận hàng thực nhận thấp hơn số đặt. Hóa đơn nhà cung cấp đến sau đó có số lượng bằng số đặt ban đầu.

| Chứng từ | Số lượng | Đơn giá | Giá trị trước thuế | Trạng thái |
|---|---:|---:|---:|---|
| PO-701 | 100 | 200.000 đồng | 20.000.000 đồng | Đã duyệt |
| GR-701 | 95 | 200.000 đồng | 19.000.000 đồng | Đã ghi nhận nhận hàng |
| INV-701 | 100 | 200.000 đồng | 20.000.000 đồng | Đã nhận, đang chờ xử lý |

Giả định đề bài:
- Hệ thống đang bật đối chiếu PO–receipt–invoice.
- Chưa cung cấp chính sách tolerance cho giao thiếu.
- Chưa có xác nhận rằng 5 đơn vị còn lại đã giao sau.
- Chưa có bằng chứng hóa đơn đã được post hoặc thanh toán.
- Mục tiêu là xử lý đúng nghĩa vụ, giữ truy vết và tránh thanh toán sai hoặc tạo chứng từ trùng.

### 3.2. Các dữ kiện cần hỏi thêm

Ứng viên nên hỏi:
- GR-701 có phải receipt cuối cùng hay còn shipment đang đi đường?
- 5 đơn vị thiếu đã được nhà cung cấp xác nhận giao bù, hủy hay còn tranh chấp?
- Invoice đang ở trạng thái parked, blocked, posted hay pending interface?
- Có tolerance được phê duyệt theo số lượng/giá trị không?
- PO có điều khoản giao từng phần hoặc invoice theo đợt không?
- Hàng nhận có đạt chất lượng và đã được đưa vào tồn khả dụng chưa?
- Có debit note, credit note hoặc hóa đơn điều chỉnh không?
- Ai là người có thẩm quyền quyết định xử lý ngoại lệ?
- Hệ thống có ghi nhận receipt và invoice bằng cùng đơn vị tính không?

### 3.3. Phân tích sơ bộ

Theo dữ kiện hiện có, kho đã nhận 95 đơn vị, còn invoice yêu cầu thanh toán 100 đơn vị. Phần chênh lệch là 5 đơn vị, tương đương 1.000.000 đồng trước thuế. Không thể mặc nhiên coi 5 đơn vị đã nhận chỉ vì PO được duyệt hoặc invoice ghi 100.

Hành động an toàn là giữ invoice ở trạng thái chờ/blocked theo quy trình cấu hình, xác minh trạng thái giao hàng và đối chiếu chứng từ. Nếu hàng được giao bù hợp lệ, ghi nhận receipt theo chứng từ thực tế rồi chạy lại matching. Nếu nhà cung cấp xác nhận không giao phần còn thiếu, xử lý điều chỉnh PO/invoice bằng chứng từ phù hợp và phê duyệt. Chỉ giải phóng thanh toán sau khi nghĩa vụ và kiểm soát được xác nhận.

Không tự sửa GR từ 95 thành 100 để khớp invoice. Không ghi nhận receipt giả. Không thanh toán phần chưa có bằng chứng chỉ để tránh quá hạn.

## 4. Trả lời theo vai trò Key User

Key user là người hiểu công việc thực tế và đại diện nghiệp vụ trong các hoạt động thiết kế, kiểm thử, đào tạo và hỗ trợ. Key user thường không sở hữu kiến trúc kỹ thuật, nhưng phải biết cách quy trình hoạt động, ngoại lệ phát sinh và tiêu chí nghiệp vụ để xác nhận hệ thống.

### 4.1. Câu hỏi phỏng vấn mẫu

**Câu hỏi:** Kho nhận 95 đơn vị theo PO 100, nhưng AP nhận invoice 100. Bạn sẽ làm gì với vai trò key user kho hoặc AP?

**Câu trả lời mẫu theo key user kho:**

“Tôi sẽ kiểm tra PO-701 và GR-701 để xác nhận 95 là số lượng thực nhận đã được kiểm đếm và ghi nhận đúng. Tôi kiểm tra khu vực nhận hàng, chứng từ giao hàng, hàng bị từ chối hoặc đang chờ kiểm tra chất lượng, và xác nhận có giao bù hay không. Tôi không sửa receipt để bằng invoice. Tôi thông báo AP rằng hệ thống đang có chênh lệch 5 đơn vị và cung cấp bằng chứng nhận hàng. Nếu nhà cung cấp giao bù, kho chỉ ghi nhận receipt khi hàng thực tế đến và được kiểm tra. Nếu không giao bù, tôi phối hợp buyer xử lý PO và yêu cầu điều chỉnh từ nhà cung cấp. Tôi xác nhận kết quả cuối bằng số lượng tồn, receipt document và trạng thái ngoại lệ.”

**Câu trả lời mẫu theo key user AP:**

“Tôi kiểm tra trạng thái invoice và kết quả three-way match. Với dữ kiện hiện tại, invoice 100 không khớp receipt 95, nên tôi không giải phóng thanh toán phần chênh. Tôi kiểm tra tolerance và chính sách được duyệt, đối chiếu với buyer/kho để biết 5 đơn vị còn lại có được giao bù hay không. Nếu invoice cần điều chỉnh, tôi yêu cầu chứng từ phù hợp theo quy trình. Tôi giữ lại mã invoice, PO, GR và lý do block để có thể truy vết. Tôi chỉ tiếp tục khi có bằng chứng và approval theo policy.”

### 4.2. Câu hỏi đào sâu

- Nếu kho nói đã nhận đủ nhưng GR chỉ có 95, bạn làm gì?
- Nếu 5 đơn vị nằm ở khu vực staging chưa putaway thì xử lý thế nào?
- Nếu hàng nhận 95 nhưng 2 đơn vị bị hỏng, bạn ghi nhận ra sao?
- Nếu invoice đã post nhưng chưa thanh toán thì xử lý khác gì invoice đang parked?
- Nếu người mua yêu cầu bạn sửa receipt để kịp close, bạn phản hồi thế nào?
- Nếu giao dịch không hiển thị do quyền truy cập, bạn làm gì?
- Nếu ERP timeout sau khi bấm post, bạn có bấm lại không?

### 4.3. Điểm cần thể hiện

- Phân biệt hàng thực nhận, hàng chờ kiểm tra, hàng hỏng và hàng chưa giao.
- Hiểu chứng từ và trạng thái trong quy trình.
- Không sửa dữ liệu để làm đẹp báo cáo.
- Biết ai cần phối hợp: buyer, warehouse supervisor, AP, quality và process owner.
- Lưu mã chứng từ và bằng chứng.
- Tuân thủ quyền, phê duyệt và SoD.
- Biết cách báo incident khi hệ thống hoạt động sai.

### 4.4. Phần tự kiểm chứng cho Key User

Tự hỏi:
1. Tôi đã xác nhận số lượng vật lý hay chỉ đọc số trên màn hình?
2. Tôi có kiểm tra hàng staging, quality, damaged và rejected không?
3. Tôi có phân biệt event time với posting time không?
4. Tôi có giữ nguyên chứng từ gốc và lịch sử thay đổi không?
5. Tôi có tránh tạo receipt hoặc invoice trùng không?
6. Tôi có nêu đúng owner và người phê duyệt không?
7. Tôi có xác định bằng chứng cần lưu không?

Nếu câu trả lời chỉ là “tôi báo IT sửa” thì chưa đủ. Key user phải mô tả được tình trạng nghiệp vụ, tác động và cách xác nhận sau khi xử lý.

## 5. Trả lời theo vai trò Business Analyst

BA chuyển nhu cầu nghiệp vụ thành yêu cầu có thể thiết kế, kiểm thử và nghiệm thu. BA cần giữ tính trung lập, làm rõ quy tắc và giúp các bên thống nhất cách xử lý.

### 5.1. Câu hỏi phỏng vấn mẫu

**Câu hỏi:** Là BA, bạn sẽ phân tích yêu cầu xử lý chênh lệch PO 100, receipt 95 và invoice 100 như thế nào?

**Câu trả lời mẫu:**

“Tôi sẽ làm rõ quy trình hiện tại và quy trình mong muốn trước khi đề xuất cấu hình. Tôi phỏng vấn buyer, warehouse, AP, Finance và quality để xác định các trường hợp giao từng phần, hàng hỏng, giao bù, invoice trước receipt và tolerance. Tôi lập process map từ PO approval đến receipt, invoice matching, block/release và payment. Sau đó tôi đặc tả rule cho từng trạng thái: khi invoice vượt receipt, hệ thống phải cảnh báo hoặc block theo tolerance được phê duyệt; ai được xử lý ngoại lệ; dữ liệu và approval nào bắt buộc; cách ghi nhận giao bù hoặc credit note. Tôi viết acceptance criteria có số liệu kiểm thử, liên kết yêu cầu với test case và báo cáo. Tôi không tự đặt tolerance hoặc quyết định chính sách kế toán; các owner nghiệp vụ và Finance phải xác nhận.”

### 5.2. Câu hỏi làm rõ yêu cầu

- Mục tiêu là giảm thanh toán sai, giảm thời gian xử lý hay cả hai?
- Quy trình có cho phép giao hàng từng phần không?
- Tolerance được tính theo số lượng, giá trị, tỷ lệ hay từng loại hàng?
- Tolerance khác nhau theo vendor, material hoặc company code không?
- Ai có quyền override và giới hạn đến đâu?
- Override có yêu cầu lý do và approval độc lập không?
- Hàng bị reject có ảnh hưởng receipt quantity không?
- Có trường hợp invoice trước receipt không?
- Cần báo cáo exception nào và ai theo dõi?
- Hệ thống tích hợp với e-invoice, procurement portal hoặc nhà cung cấp thế nào?

### 5.3. Ví dụ acceptance criteria

| ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| AC-01 | PO 100, receipt 95, invoice 100; chưa có tolerance | Invoice bị block/hold theo policy |
| AC-02 | PO 100, receipt 100, invoice 100 | Matching đạt, chuyển bước tiếp theo |
| AC-03 | PO 100, receipt 95, invoice 95 | Matching đạt nếu các điều kiện khác đúng |
| AC-04 | PO 100, receipt 95, invoice 100; có giao bù 5 được xác nhận và post | Matching chạy lại theo dữ liệu mới |
| AC-05 | Người dùng không có quyền override | Không thể giải phóng block |
| AC-06 | Người có quyền override theo policy | Bắt buộc nhập lý do và approval/audit |
| AC-07 | Invoice đã post, người dùng gửi lại cùng reference | Không tạo chứng từ trùng |
| AC-08 | Dữ liệu receipt chưa đồng bộ từ kho | Trạng thái pending/reconciliation rõ, không tự coi là đã nhận |

Các acceptance criteria phải được xác nhận với process owner, Finance và control owner. Nếu chưa có tolerance, BA ghi nhận là quyết định nghiệp vụ còn thiếu, không tự chọn một con số.

### 5.4. Deliverable BA cần nêu

- Stakeholder map và RACI.
- Current-state và future-state process map.
- Business requirements.
- Business rules và exception matrix.
- Functional/non-functional requirements.
- Data mapping và data ownership.
- Integration requirement.
- Role/access requirement.
- Acceptance criteria.
- Requirement traceability matrix.
- UAT scenario và defect log.
- Change request khi scope thay đổi.

### 5.5. Phần tự kiểm chứng cho BA

Tự hỏi:
1. Yêu cầu có đo được và kiểm thử được không?
2. Tôi đã phân biệt policy với hành vi hệ thống chưa?
3. Tolerance và quyền override có owner phê duyệt không?
4. Tôi đã mô tả happy path, negative path và ngoại lệ chưa?
5. Có traceability từ yêu cầu tới test và bằng chứng không?
6. Dữ liệu, tích hợp và phân quyền có nằm trong scope không?
7. Acceptance criteria có thể dẫn tới kết quả pass/fail rõ ràng không?

Nếu câu trả lời dùng các từ như “nhanh hơn”, “dễ dùng”, “linh hoạt” mà không có định nghĩa hoặc tiêu chí đo, yêu cầu chưa đủ rõ.

## 6. Trả lời theo vai trò Tư vấn triển khai ERP

Tư vấn triển khai chịu trách nhiệm biến yêu cầu đã xác nhận thành giải pháp có thể cấu hình, tích hợp, kiểm thử và đưa vào vận hành. Tư vấn cần kết hợp kiến thức nền tảng với hiểu biết nghiệp vụ, đồng thời chỉ ra giới hạn và rủi ro.

### 6.1. Câu hỏi phỏng vấn mẫu

**Câu hỏi:** Bạn sẽ triển khai xử lý three-way match và ngoại lệ giao thiếu như thế nào?

**Câu trả lời mẫu:**

“Tôi bắt đầu bằng fit-gap với quy trình P2P và xác nhận chính sách matching, tolerance, invoice block và approval. Tôi kiểm tra khả năng chuẩn của ERP trước khi đề xuất customization. Tôi xác định dữ liệu cần có từ PO, goods receipt và invoice, gồm đơn vị tính, giá, thuế, vendor reference, trạng thái chất lượng và thời điểm ghi nhận. Nếu receipt từ WMS hoặc hệ thống kho được tích hợp, tôi xác minh mapping, message status, retry và cơ chế chống trùng. Tôi cấu hình rule theo quyết định được phê duyệt, thiết kế role để AP xử lý ngoại lệ nhưng không tự duyệt vượt thẩm quyền, rồi chuẩn bị SIT và UAT cho giao đủ, giao thiếu, giao bù, hàng hỏng, invoice trùng, timeout và override. Trước go-live, tôi đối soát dữ liệu mở, diễn tập cutover, xác nhận rollback và bàn giao runbook cho operations. Tôi không tự đặt tolerance hoặc mở quyền production để xử lý nhanh.”

### 6.2. Các bước triển khai cần trình bày

1. Fit-gap và xác nhận quy trình.
2. Solution design và quyết định dùng chuẩn/cấu hình/extension.
3. Data design: vendor, material, UoM, PO, receipt và invoice.
4. Integration design: WMS/ERP/e-invoice/vendor portal nếu có.
5. Security design: role, approval, SoD và scope.
6. Configuration và build.
7. Unit test, SIT, regression và UAT.
8. Data migration/reconciliation.
9. Training và readiness.
10. Cutover rehearsal và go/no-go.
11. Go-live, hypercare và incident management.
12. Handover, SLA và benefits tracking.

### 6.3. Trade-off cần giải thích

- Dùng chức năng chuẩn thường giảm chi phí bảo trì nhưng có thể cần điều chỉnh quy trình.
- Customization có thể đáp ứng đặc thù nhưng tăng regression và phụ thuộc vendor.
- Tích hợp real-time giảm độ trễ nhưng cần xử lý timeout, retry và idempotency.
- Batch có thể đơn giản hơn nhưng phải quản lý cutoff và đối soát.
- Quyền rộng giúp giảm thao tác xin quyền nhưng tăng rủi ro SoD.
- Tự động block bảo vệ tài chính nhưng cần quy trình xử lý ngoại lệ để không gây đình trệ không cần thiết.

Tư vấn cần trình bày lợi ích, rủi ro, chi phí vòng đời và tiêu chí lựa chọn, không chỉ nói một phương án là tốt nhất.

### 6.4. Phần tự kiểm chứng cho Tư vấn

Tự hỏi:
1. Giải pháp có bao phủ quy trình đầu-cuối không?
2. Tôi đã kiểm tra fit-gap và tính năng chuẩn trước customization chưa?
3. Data mapping và ownership có rõ không?
4. Interface có xử lý timeout, duplicate và replay không?
5. Role và SoD có được kiểm thử không?
6. SIT/UAT có đủ các nhánh ngoại lệ không?
7. Migration có control total và reconciliation không?
8. Cutover có decision deadline và rollback window không?
9. Operations có runbook, monitoring và support owner không?
10. Mọi quyết định nghiệp vụ có đúng người phê duyệt không?

## 7. Một tình huống khác: interface timeout và giao dịch chưa rõ kết quả

### 7.1. Bối cảnh

Một invoice được gửi từ hệ thống nhận hóa đơn vào ERP. Người dùng thấy timeout và trạng thái nguồn vẫn pending. Sau khi tra cứu, đội tích hợp phát hiện ERP đã tạo chứng từ AP-902 nhưng ACK trả về bị mất. Người dùng định gửi lại invoice với cùng source reference.

### 7.2. Câu hỏi theo từng vai trò

| Vai trò | Câu hỏi phỏng vấn | Trọng tâm trả lời |
|---|---|---|
| Key user AP | Bạn hướng dẫn người dùng thế nào? | Không retry ngay; inquiry theo reference; kiểm tra chứng từ đích |
| BA | Bạn đặc tả yêu cầu xử lý trạng thái unknown outcome ra sao? | Trạng thái, correlation, idempotency, acceptance criteria |
| Tư vấn | Bạn thiết kế và kiểm thử luồng tích hợp thế nào? | Message lifecycle, retry, duplicate detection, reconciliation, monitoring |

### 7.3. Câu trả lời mẫu

- **Key user:** Tôi yêu cầu người dùng giữ source reference, không gửi lại và tạo incident nếu chưa xác định trạng thái. Tôi phối hợp AP kiểm tra AP-902, xác nhận chứng từ chỉ được tạo một lần và cập nhật trạng thái nguồn theo quy trình.
- **BA:** Tôi định nghĩa các trạng thái submitted, received, processing, posted, rejected và unknown outcome; quy định inquiry trước retry; xác định key chống trùng và tiêu chí đồng bộ trạng thái giữa hai hệ thống.
- **Tư vấn:** Tôi kiểm tra correlation ID, message ID, source reference, target document ID và log ACK. Tôi kiểm thử timeout trước/sau khi target commit, retry cùng key, message duplicate, replay và recovery. Tôi xác nhận một source reference chỉ tạo một chứng từ nghiệp vụ.

### 7.4. Phần tự kiểm chứng

Đáp án chưa đạt nếu chỉ nói “gửi lại message” hoặc “restart interface”. Cần chứng minh trạng thái giao dịch ở hệ thống đích, cơ chế chống trùng, cách cập nhật hệ thống nguồn và đối soát sau xử lý.

## 8. Tình huống về dữ liệu chuyển đổi và đối soát

### 8.1. Bối cảnh

Sau migration, tổng số dư phải thu khớp với GL nhưng hai khách hàng bị hoán đổi khoản mở. Một khoản quá hạn bị gán sang khách hàng khác. Finance phát hiện khi chạy báo cáo tuổi nợ.

### 8.2. Câu hỏi theo vai trò

- **Key user AR:** Bạn kiểm tra chứng từ, khách hàng, hạn thanh toán và báo cáo tuổi nợ thế nào?
- **BA:** Bạn mô tả yêu cầu đối chiếu dữ liệu và acceptance criteria ra sao?
- **Tư vấn:** Bạn kiểm tra mapping, migration log, reset/reversal và chạy lại thế nào?

### 8.3. Câu trả lời mẫu

Key user AR truy từ khoản mở về chứng từ nguồn, xác nhận customer ID, due date và trạng thái thanh toán; không tự sửa customer master hoặc chuyển khoản mở. BA đặc tả đối soát ở cấp tổng và chi tiết theo source key, customer, document, due date và currency. Tư vấn kiểm tra mapping version, nguồn khóa, load log và target record; giữ bằng chứng lần nạp sai, dùng reset/reversal được phê duyệt trong môi trường phù hợp, sửa mapping và chạy lại có kiểm soát. Finance ký xác nhận sau khi số dư từng khách hàng và GL đều đúng.

### 8.4. Tự kiểm chứng

Tổng GL cân không đủ chứng minh migration đúng. Phải kiểm tra:
- Mỗi source key có một target record đúng.
- Customer mapping đúng.
- Due date và trạng thái giữ nguyên.
- Không duplicate hoặc mất khoản mở.
- Tổng AR và control account không bị double count.
- Có log và approval cho correction.

## 9. Tình huống về phân quyền và SoD

### 9.1. Bối cảnh

Một người dùng được đề nghị cấp quyền tạo nhà cung cấp, sửa thông tin ngân hàng, nhập hóa đơn và phát hành thanh toán. Đơn vị cho rằng chỉ có một nhân viên phụ trách nên cần gộp quyền.

### 9.2. Câu hỏi theo vai trò

- **Key user:** Bạn cần làm gì khi công việc yêu cầu nhiều quyền?
- **BA:** Bạn thu thập nhiệm vụ và định nghĩa rule SoD ra sao?
- **Tư vấn:** Bạn cấu hình role, kiểm tra effective access và kiểm soát bù thế nào?

### 9.3. Câu trả lời mẫu

Không chấp nhận gộp quyền chỉ vì thiếu nhân sự. Trước tiên tách các bước tạo/sửa vendor, nhập invoice, duyệt và phát hành payment; xác định ai có thể thực hiện kiểm tra độc lập. Nếu không thể tách hoàn toàn, risk owner đánh giá ngoại lệ có giới hạn phạm vi/thời hạn và kiểm soát bù, chẳng hạn người độc lập review thay đổi bank details và payment proposal theo báo cáo có audit trail. Tư vấn phải kiểm tra quyền kế thừa/composite và chạy negative test để chứng minh người dùng không thể tự thực hiện chuỗi nhiệm vụ bị cấm. Ngoại lệ cần approver và ngày hết hạn.

### 9.4. Tự kiểm chứng

- Đã xét effective access hay chỉ từng role riêng lẻ?
- Có tính quyền kế thừa và quyền tạm không?
- Có phân biệt maker/checker không?
- Kiểm soát bù có owner, tần suất và bằng chứng không?
- Ngoại lệ có thời hạn và review không?

## 10. Tình huống về UAT và người dùng từ chối quy trình mới

### 10.1. Bối cảnh

Trong UAT, key user kho phản ánh quy trình mới có thêm bước xác nhận vị trí lưu trữ, khiến thao tác chậm hơn. Một số người đề nghị bỏ bước này để tăng tốc. Tuy nhiên, dự án đưa ra mục tiêu tăng độ chính xác tồn kho và truy xuất vị trí.

### 10.2. Câu hỏi theo vai trò

- **Key user:** Bạn phản hồi thế nào và cần kiểm thử gì?
- **BA:** Bạn làm rõ yêu cầu, pain point và acceptance criteria ra sao?
- **Tư vấn:** Bạn đánh giá cấu hình, thiết bị và phương án cải tiến thế nào?

### 10.3. Câu trả lời mẫu

Không loại bỏ kiểm soát chỉ vì thao tác tăng. Trước hết đo thời gian hiện tại và thời gian theo quy trình mới, xác định bước nào tạo giá trị kiểm soát, bước nào có thể giảm thao tác bằng barcode hoặc mặc định vị trí có điều kiện. BA làm rõ mục tiêu, quy tắc bắt buộc, ngoại lệ và KPI. Tư vấn đánh giá khả năng chuẩn của ERP, thiết bị quét, cấu hình bin determination và tác động tới kiểm kê. UAT cần kiểm tra cả tốc độ lẫn độ chính xác, sai vị trí, hàng batch/serial và khả năng truy xuất. Process owner quyết định chấp nhận trade-off.

### 10.4. Tự kiểm chứng

Một đáp án chỉ nói “người dùng phải làm quen” chưa xử lý vấn đề. Cần dữ liệu về thời gian, sai lệch, mục tiêu kiểm soát, thiết kế giải pháp và tiêu chí nghiệm thu.

## 11. Tình huống về cutover và quyết định hoãn

### 11.1. Bối cảnh

Trong rehearsal, đối soát phát hiện dữ liệu khách hàng bị ánh xạ sai. Sửa và chạy lại cần 40 phút, xác minh cần 20 phút. Khôi phục cần 45 phút, xác minh khôi phục 15 phút và buffer 15 phút. Dịch vụ phải sẵn sàng trước 00:00.

### 11.2. Câu hỏi theo vai trò

- **Key user:** Bạn xác nhận số liệu và thông báo cho đơn vị thế nào?
- **BA:** Bạn ghi nhận defect, tác động và acceptance criteria sau sửa ra sao?
- **Tư vấn:** Bạn tính decision deadline và đề xuất Go/No-go thế nào?

### 11.3. Câu trả lời mẫu

Tổng thời gian rollback là 45 + 15 + 15 = 75 phút. Mốc bắt đầu rollback muộn nhất là 22:45 nếu deadline là 00:00. Nếu tại 22:10 mới bắt đầu sửa và chạy lại, 40 phút cộng 20 phút xác minh dự kiến kết thúc 23:10, vượt mốc 22:45. Vì vậy không đủ cửa sổ để tiếp tục an toàn; cần No-go/hoãn và bắt đầu rollback trước hoặc tại 22:45 theo runbook. Không bỏ đối soát hoặc xác minh để giữ lịch.

### 11.4. Tự kiểm chứng

- Tính đúng 75 phút?
- Trừ ngược từ hard deadline?
- Phân biệt thời lượng ước lượng và kết quả đã hoàn tất?
- Giữ bằng chứng rehearsal lỗi?
- Có thông báo hệ thống nào được phép hoạt động?
- Có owner và điều kiện cho lần diễn tập tiếp theo?

## 12. Cách xử lý câu hỏi khó và dữ kiện thiếu

Phỏng vấn tình huống thường cố ý không cung cấp đủ dữ kiện. Điều này kiểm tra khả năng làm rõ và quản trị rủi ro.

### 12.1. Khi không biết câu trả lời kỹ thuật

Nói rõ giới hạn hiểu biết, sau đó trình bày cách kiểm chứng:
- Tài liệu cấu hình hoặc tài liệu vendor nào cần xem?
- Ai là technical owner?
- Log, test hoặc môi trường nào có thể xác minh?
- Quyết định nào cần được phê duyệt?
- Trong lúc chờ, hành động an toàn nào cần áp dụng?

Không bịa tên transaction code, API, bảng dữ liệu hoặc khả năng nền tảng.

### 12.2. Khi dữ kiện mâu thuẫn

Nêu mâu thuẫn, giữ nguyên bằng chứng và hỏi nguồn chuẩn. Ví dụ, kho báo đã nhận 100 nhưng ERP chỉ ghi 95; cần kiểm tra phiếu nhận, staging, interface và posting status trước khi quyết định.

### 12.3. Khi bị yêu cầu bỏ kiểm soát

Giải thích rủi ro cụ thể và đề xuất phương án khác: xử lý theo workflow, tăng nguồn lực, dùng workaround được phê duyệt hoặc hoãn. Không tự bypass quyền hoặc điều chỉnh dữ liệu production.

### 12.4. Khi người phỏng vấn thay đổi giả định

Nhắc lại giả định mới và cập nhật kết luận. Ví dụ, nếu 5 đơn vị đã giao bù và receipt mới được kiểm tra/post, matching có thể chạy lại. Nếu nhà cung cấp xác nhận không giao phần thiếu, phải xử lý invoice/PO theo chứng từ điều chỉnh và policy.

## 13. Câu hỏi đào sâu theo vai trò

### 13.1. Key User

1. Bạn làm gì khi số hệ thống khác số đếm thực tế?
2. Bạn phân biệt receipt, putaway và quality release thế nào?
3. Khi người dùng gửi giao dịch nhưng timeout, bạn hướng dẫn gì?
4. Bạn chuẩn bị UAT theo quy trình thật ra sao?
5. Bạn ghi nhận defect thế nào để đội dự án tái hiện?
6. Bạn đào tạo đồng nghiệp bằng tình huống nào?
7. Khi workaround được dùng, bạn kiểm soát giao dịch ngoài hệ thống ra sao?
8. Bạn xác nhận một giao dịch đã hoàn tất bằng bằng chứng gì?

### 13.2. Business Analyst

1. Bạn chuyển pain point thành business requirement thế nào?
2. Bạn phân biệt business rule, functional requirement và solution design ra sao?
3. Bạn quản lý requirement traceability thế nào?
4. Bạn xử lý xung đột giữa hai process owner thế nào?
5. Bạn viết acceptance criteria cho ngoại lệ ra sao?
6. Bạn kiểm soát scope creep và change request thế nào?
7. Bạn làm gì khi yêu cầu không có baseline hoặc KPI?
8. Bạn xác định dữ liệu và interface trong phạm vi thế nào?

### 13.3. Tư vấn triển khai

1. Bạn tổ chức fit-gap và ưu tiên standard solution thế nào?
2. Bạn thiết kế migration và reconciliation ra sao?
3. Bạn kiểm tra SoD và role inheritance thế nào?
4. Bạn thiết kế interface retry/idempotency thế nào?
5. Bạn lập SIT/UAT và regression coverage thế nào?
6. Bạn quản lý cutover dependency và rollback window ra sao?
7. Bạn xử lý defect critical sát go-live thế nào?
8. Bạn bàn giao runbook, monitoring và known error cho BAU ra sao?

## 14. Cách trình bày câu trả lời có bằng chứng

Mỗi đề xuất nên gắn với một hoặc nhiều loại bằng chứng:

| Kết luận | Bằng chứng phù hợp |
|---|---|
| Hàng thực nhận là 95 | Phiếu nhận, kiểm đếm, GR document |
| Invoice đang bị block | Invoice status và matching log |
| Giao dịch đã post | Target document ID và posting status |
| Không tạo duplicate | Source reference, idempotency key và duplicate check |
| Quyền được cấp đúng | Role assignment, effective access và access test |
| SoD được kiểm soát | Conflict scan, exception approval và control evidence |
| Migration đúng | Source-target reconciliation và load log |
| Cutover sẵn sàng | Runbook, timeline, sign-off và restore evidence |
| UAT đạt | Test case, expected/actual, defect closure và business sign-off |
| Lợi ích đạt | Baseline, KPI trước/sau và benefit owner xác nhận |

Nêu bằng chứng cụ thể giúp câu trả lời có thể kiểm chứng. Tránh nói “tôi sẽ kiểm tra hệ thống” mà không cho biết kiểm tra màn hình, chứng từ, log, báo cáo hay owner nào.

## 15. Rubric tự đánh giá câu trả lời phỏng vấn

Có thể chấm từng tiêu chí từ 0 đến 4:

| Điểm | Mô tả |
|---:|---|
| 0 | Không trả lời hoặc đưa ra hành động nguy hiểm |
| 1 | Nêu được một phần nhưng thiếu logic và owner |
| 2 | Có quy trình cơ bản nhưng thiếu ngoại lệ, bằng chứng hoặc kiểm soát |
| 3 | Phân tích rõ, hành động phù hợp, có owner và tiêu chí xác nhận |
| 4 | Phân tích xuyên phòng ban, cân nhắc trade-off, rủi ro, dependency và tự kiểm chứng đầy đủ |

### 15.1. Tiêu chí chấm

1. Hiểu vai trò và ranh giới trách nhiệm.
2. Đặt câu hỏi làm rõ đúng trọng tâm.
3. Phân biệt dữ kiện và giả định.
4. Hiểu quy trình đầu-cuối.
5. Nhận diện dữ liệu và tích hợp.
6. Nhận diện quyền và kiểm soát.
7. Đưa ra hành động an toàn.
8. Có phương án và owner rõ.
9. Xác định bằng chứng và tiêu chí pass/fail.
10. Giải thích được giới hạn và điều kiện hoãn.

Tổng điểm tối đa 40. Có thể dùng mức tham khảo:
- 0–15: cần củng cố kiến thức nền và cách phân tích.
- 16–25: hiểu một phần quy trình nhưng cần bổ sung kiểm soát và bằng chứng.
- 26–33: có thể xử lý tình huống có cấu trúc; cần đào sâu trade-off hoặc vai trò.
- 34–40: câu trả lời toàn diện, có tư duy hệ thống và tự kiểm chứng tốt.

Ngưỡng này chỉ là công cụ luyện tập, không phải chuẩn tuyển dụng phổ quát. Nhà tuyển dụng cần hiệu chỉnh theo cấp bậc và phạm vi công việc.

## 16. Những dấu hiệu câu trả lời chưa đạt

- Đưa giải pháp trước khi hỏi dữ kiện.
- Coi số liệu trên ERP luôn đúng mà không kiểm tra bằng chứng.
- Tự đặt tolerance, chính sách kế toán hoặc quyền phê duyệt.
- Đổ mọi lỗi cho IT hoặc người dùng.
- Chỉ nói về module, không nói về quy trình.
- Chỉ kiểm tra happy path.
- Không đề cập SoD hoặc quyền dữ liệu.
- Retry giao dịch khi chưa biết trạng thái.
- Sửa dữ liệu để làm khớp báo cáo.
- Không có owner, deadline hoặc tiêu chí hoàn thành.
- Dùng tổng số dư để kết luận chi tiết đúng.
- Bỏ qua đào tạo, adoption và bàn giao.
- Không phân biệt workaround với sửa nguyên nhân gốc.
- Không biết khi nào phải dừng hoặc hoãn.

## 17. Chuẩn bị trước buổi phỏng vấn

### 17.1. Nghiên cứu vai trò

Đọc mô tả công việc và xác định:
- Module chính.
- Quy trình phụ trách.
- Mức độ tham gia dự án.
- Trách nhiệm vận hành hay triển khai.
- Công cụ/nền tảng được yêu cầu.
- Mức độ làm việc với nghiệp vụ, vendor và IT.

### 17.2. Chuẩn bị ví dụ cá nhân

Chọn 3–5 ví dụ thực tế đã tham gia. Với mỗi ví dụ, ghi:
- Bối cảnh.
- Trách nhiệm cá nhân.
- Vấn đề và ràng buộc.
- Hành động đã làm.
- Người phối hợp.
- Kết quả đo được.
- Bài học và điều sẽ làm khác.

Không nhận thành tích của nhóm là kết quả cá nhân. Nói rõ phần mình trực tiếp làm, phần do team quyết định và phần cần escalation.

### 17.3. Không tiết lộ dữ liệu mật

Khi mô tả dự án cũ, ẩn tên khách hàng, nhà cung cấp, tài khoản, dữ liệu cá nhân, số tiền nhạy cảm và cấu hình bảo mật. Có thể dùng số liệu đã làm tròn hoặc tình huống giả lập, nhưng phải nói rõ khi dữ kiện được thay đổi.

## 18. Tình huống thực hành tổng hợp: phỏng vấn ba vai trò

### 18.1. Dữ kiện

VN01 triển khai ERP cho P2P. PO-701 có 100 đơn vị, đơn giá 200.000 đồng. Kho đã ghi nhận GR-701 là 95 đơn vị. AP nhận INV-701 là 100 đơn vị, chưa có bằng chứng post hoặc thanh toán. Chưa có tolerance được cung cấp. Sau đó người phỏng vấn bổ sung rằng hệ thống nhận invoice qua interface và có thể timeout sau khi ERP đã tạo chứng từ.

### 18.2. Câu hỏi

**Cho Key User**
1. Bạn xác minh số lượng thực nhận và trạng thái invoice thế nào?
2. Bạn hướng dẫn AP và kho xử lý 5 đơn vị chênh lệch ra sao?
3. Bạn làm gì nếu người dùng định gửi lại invoice sau timeout?
4. Bằng chứng nào cho phép bạn xác nhận quy trình đã hoàn tất?

**Cho Business Analyst**
1. Bạn làm rõ tolerance, giao hàng từng phần và invoice block thế nào?
2. Bạn viết acceptance criteria cho matching và unknown outcome ra sao?
3. Bạn mô hình hóa các trạng thái invoice và message thế nào?
4. Bạn xử lý khi Finance và Procurement bất đồng về ngoại lệ ra sao?

**Cho Tư vấn triển khai**
1. Bạn xác định fit-gap và cấu hình three-way match thế nào?
2. Bạn kiểm tra interface, idempotency và reconciliation ra sao?
3. Bạn thiết kế role/SoD cho AP, buyer và approver thế nào?
4. Bạn tổ chức SIT, UAT, cutover và support readiness ra sao?

### 18.3. Phần tự đối chiếu

Một câu trả lời tốt cần có các thành phần:
- Nhận diện chênh lệch 5 đơn vị, trị giá 1.000.000 đồng trước thuế.
- Không tự tạo receipt để khớp invoice.
- Hỏi rõ trạng thái invoice, receipt, delivery, quality và tolerance.
- Giữ invoice ở trạng thái phù hợp theo policy cho tới khi có bằng chứng.
- Xác định owner nghiệp vụ và thẩm quyền override.
- Kiểm tra interface bằng source reference, correlation/message ID và target document ID.
- Inquiry trước retry; không tạo chứng từ trùng.
- Kiểm thử cả happy path, giao thiếu, giao bù, timeout, duplicate và negative authorization.
- Đối chiếu AP, receipt, tồn kho và GL theo phạm vi.
- Chỉ nghiệm thu khi có evidence và business sign-off.

## 19. Bộ câu hỏi luyện tập nhanh và gợi ý trọng tâm

| Câu hỏi | Trọng tâm cần thể hiện |
|---|---|
| Tổng GL khớp nhưng khách hàng bị hoán đổi khoản mở, bạn làm gì? | Đối soát chi tiết, giữ log, sửa mapping có kiểm soát |
| Người dùng muốn quyền tạo và duyệt cùng chứng từ? | SoD, least privilege, workflow, ngoại lệ và control |
| Interface timeout nhưng đích có thể đã post? | Inquiry, correlation, idempotency, duplicate check |
| UAT fail sát go-live? | Severity, impact, owner, retest và No-go |
| Master data không sạch? | Data owner, cleansing, validation, migration gate |
| Kho không thể freeze khi kiểm kê? | Movement log, event/posting time, bridge và cutoff |
| Vendor đề xuất customization? | Fit-gap, standard-first, TCO, supportability |
| Process owner không đồng ý acceptance criteria? | Workshop, policy owner, decision log, traceability |
| Người dùng không áp dụng quy trình mới? | Adoption, training, usability, manager support |
| Hypercare kết thúc nhưng ticket critical còn mở? | Exit criteria, risk acceptance, BAU ownership và escalation |

## 20. Checklist tự kiểm chứng trước khi kết thúc câu trả lời

1. Tôi đã xác định đúng vai trò đang được hỏi chưa?
2. Tôi đã hỏi đủ dữ kiện quan trọng chưa?
3. Tôi phân biệt sự thật, giả định và điểm chưa biết chưa?
4. Tôi hiểu tác động tới quy trình đầu-cuối chưa?
5. Tôi xác định đúng owner và thẩm quyền chưa?
6. Tôi có đề cập dữ liệu, tích hợp và phân quyền khi liên quan chưa?
7. Tôi đã nêu hành động an toàn trước mắt chưa?
8. Tôi có phương án xử lý ngoại lệ và recovery không?
9. Tôi có tiêu chí đo được để xác nhận kết quả không?
10. Tôi biết điều kiện nào khiến phải dừng, escalate hoặc hoãn không?
11. Tôi có giải thích bằng chứng cần lưu không?
12. Tôi có tự kiểm tra lại số liệu và logic không?

Một câu trả lời phỏng vấn ERP tốt thể hiện được ba điều: hiểu trách nhiệm của vai trò, xử lý vấn đề theo quy trình và chứng minh kết quả bằng bằng chứng. Key user phải bảo vệ tính đúng đắn của nghiệp vụ; BA phải chuyển nhu cầu thành yêu cầu rõ và kiểm thử được; tư vấn triển khai phải đưa ra giải pháp xuyên module có thể cấu hình, tích hợp, chuyển đổi và vận hành. Khi dữ kiện thiếu, ứng viên cần làm rõ thay vì đoán; khi kiểm soát chưa đạt, cần nêu điều kiện dừng hoặc hoãn. Phần tự kiểm chứng giúp người học hiểu vì sao câu trả lời đúng, từ đó thích ứng được khi người phỏng vấn thay đổi tình huống.
