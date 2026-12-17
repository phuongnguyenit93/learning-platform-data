# Kiểm thử nghiệp vụ thường gặp cùng ngoại lệ có rủi ro cao

## 1. Mục tiêu của kiểm thử nghiệp vụ trong dự án ERP

Kiểm thử nghiệm thu người dùng (User Acceptance Testing, UAT) xác nhận hệ thống ERP hỗ trợ đúng công việc thực tế và đáp ứng các quy tắc nghiệp vụ đã được phê duyệt. Người kiểm thử cần thực hiện giao dịch như một vai trò nghiệp vụ, dùng dữ liệu có ý nghĩa, kiểm tra kết quả ở các bước liên quan và xác nhận ngoại lệ được xử lý đúng.

Một quy trình chỉ chạy được ở trường hợp thuận lợi chưa đủ để nghiệm thu. Hoạt động thực tế thường có dữ liệu thiếu, sai, trùng, quá hạn, vượt hạn mức, khác đơn vị tính, thay đổi sau phê duyệt, thiếu quyền, gián đoạn tích hợp hoặc chênh lệch giữa các chứng từ. Những tình huống này có thể gây thất thoát tiền, ghi nhận sai sổ sách, sai tồn kho, vi phạm hợp đồng hoặc làm gián đoạn vận hành nếu hệ thống xử lý không đúng.

Vì vậy, UAT cần kiểm tra cả:

- **Luồng thông thường (happy path):** giao dịch hợp lệ đi qua các bước dự kiến và tạo kết quả đúng.
- **Ngoại lệ (exception path):** giao dịch không đủ điều kiện, dữ liệu bất thường hoặc một phụ thuộc bị lỗi được phát hiện, từ chối, giữ lại hoặc chuyển xử lý theo đúng chính sách.
- **Trường hợp biên (boundary case):** dữ liệu nằm sát ngưỡng tiền, số lượng, ngày hiệu lực, hạn mức, tolerance hoặc kỳ kế toán.
- **Tình huống rủi ro cao:** hành động có thể tạo thanh toán sai, thay đổi thông tin nhận tiền, ghi sổ sai kỳ, xuất kho âm, vượt quyền, tạo chứng từ trùng hoặc bỏ qua kiểm soát.

Trong dịch vụ **ERP_IMPLEMENTATION**, UAT là cầu nối giữa thiết kế quy trình, cấu hình, tích hợp, dữ liệu, phân quyền và nghiệm thu. Business owner phải xác nhận hành vi nghiệp vụ; nhóm triển khai cung cấp môi trường, dữ liệu và hỗ trợ kỹ thuật; test lead quản lý phạm vi, bằng chứng và defect. UAT không chỉ là một buổi demo hoặc kiểm tra giao diện.

### Kết quả học tập

Sau bài học, người học có thể:

- Xác định mục tiêu, phạm vi và điều kiện sẵn sàng cho UAT.
- Thiết kế test scenario theo quy trình đầu-cuối và vai trò người dùng.
- Chọn các ngoại lệ rủi ro cao theo tác động tài chính, vận hành, tuân thủ và dữ liệu.
- Viết precondition, test data, steps và expected result có thể kiểm chứng.
- Kiểm tra luồng mua hàng, bán hàng, kho, tài chính, master data và tích hợp.
- Phân biệt lỗi hệ thống, dữ liệu, quyền, cấu hình và quy trình.
- Thu thập evidence, quản lý defect và retest.
- Đưa ra quyết định nghiệm thu dựa trên tiêu chí và residual risk.

## 2. UAT khác gì với các cấp kiểm thử khác?

| Cấp kiểm thử | Trọng tâm | Người thực hiện chính | Câu hỏi cần trả lời |
|---|---|---|---|
| Unit/component test | Hàm, logic, cấu hình nhỏ | Developer/configuration specialist | Thành phần riêng lẻ có hoạt động đúng không? |
| System Integration Testing (SIT) | Trao đổi dữ liệu và phối hợp hệ thống | Nhóm tích hợp/test | Các hệ thống có truyền và xử lý đúng hợp đồng không? |
| System test | Hành vi hệ thống theo yêu cầu | Test team | Hệ thống có đáp ứng yêu cầu chức năng/phi chức năng không? |
| UAT | Quy trình và kết quả nghiệp vụ thực tế | Business user/process owner | Người dùng có thể hoàn thành công việc và kiểm soát rủi ro không? |
| Operational readiness | Hỗ trợ, vận hành, giám sát, phục hồi | Operations/support/business | Tổ chức có thể vận hành ổn định sau go-live không? |

UAT có thể bao gồm kiểm tra tích hợp hoặc dữ liệu nếu chúng ảnh hưởng trực tiếp tới công việc người dùng, nhưng cần phối hợp với kết quả SIT để tránh dùng UAT thay cho kiểm thử kỹ thuật chuyên sâu. Người dùng cần xác nhận giao dịch đầu-cuối, không phải tự chẩn đoán mọi lỗi middleware hoặc database.

### 2.1. UAT không phải là

- Demo chức năng do nhà cung cấp điều khiển mà không có người dùng thực hiện.
- Chỉ kiểm tra happy path với dữ liệu sạch.
- Chỉ xác nhận màn hình hiển thị thông báo thành công.
- Kiểm thử lại toàn bộ unit test hoặc API test.
- Quy trình ký biên bản mà không có kịch bản, expected result và evidence.
- Cách hợp thức hóa một yêu cầu chưa được thống nhất hoặc một rủi ro chưa có người chấp nhận.

### 2.2. Đầu ra của UAT

Một vòng UAT có thể tạo ra:

- Danh sách scenario/test case đã được business owner duyệt.
- Bộ dữ liệu và vai trò người dùng được cấp.
- Kết quả chạy: Pass, Fail, Blocked, Not Run.
- Defect, mức độ ảnh hưởng, owner và kế hoạch xử lý.
- Bằng chứng giao dịch và đối soát.
- Danh sách ngoại lệ/rủi ro còn lại.
- Sign-off theo quy trình, phạm vi và pháp nhân.
- Khuyến nghị Go, Conditional Go hoặc No-Go theo quyền quyết định của dự án.

## 3. Nguyên tắc thiết kế UAT theo quy trình và rủi ro

### 3.1. Bắt đầu từ quy trình đầu-cuối

Xây dựng kịch bản theo công việc người dùng thực hiện, ví dụ:

- Procure-to-pay (P2P): yêu cầu mua → PO → nhận hàng/dịch vụ → hóa đơn → thanh toán.
- Order-to-cash (O2C): báo giá/đơn bán → giao hàng → hóa đơn → thu tiền → đối soát công nợ.
- Inventory management: nhập → chuyển kho → xuất → kiểm kê → điều chỉnh.
- Record-to-report (R2R): ghi nhận nghiệp vụ → subledger → GL → đối chiếu → khóa sổ → báo cáo.
- Plan-to-produce: kế hoạch → cấp phát nguyên vật liệu → sản xuất → nhập thành phẩm → tính giá.
- Master data: tạo/thay đổi nhà cung cấp, khách hàng, vật tư, tài khoản, điều khoản thanh toán.

Một scenario nên xác định điểm bắt đầu, người chịu trách nhiệm, chứng từ đầu vào, các bước chính, điểm kiểm soát, kết quả cuối và dữ liệu cần đối chiếu.

### 3.2. Xác định các nhánh ngoại lệ

Với mỗi bước nghiệp vụ, đặt câu hỏi:

- Dữ liệu nào có thể thiếu, sai định dạng, không hợp lệ hoặc không còn hiệu lực?
- Giao dịch nào có thể vượt hạn mức, tolerance hoặc credit limit?
- Có thể có chứng từ trùng hoặc gửi lại không?
- Người dùng có thể sửa dữ liệu sau khi đã submit/approve không?
- Điều gì xảy ra nếu một bước bị từ chối, hủy, đảo hoặc hết thời gian chờ?
- Có thể nhận hàng/hóa đơn/thanh toán một phần không?
- Nếu hệ thống đối tác ngừng hoạt động, giao dịch được giữ ở đâu?
- Người dùng không có quyền có thể truy cập qua API, role khác hoặc delegation không?
- Dữ liệu ở các module có thể lệch nhau mà không có cảnh báo không?

### 3.3. Ưu tiên theo rủi ro

Không phải mọi ngoại lệ đều có mức độ quan trọng như nhau. Cần ưu tiên:

1. Rủi ro gây thanh toán sai, gian lận hoặc thay đổi người nhận tiền.
2. Rủi ro ghi nhận sai doanh thu, chi phí, thuế, tồn kho hoặc kỳ kế toán.
3. Rủi ro bỏ qua phê duyệt, vượt hạn mức hoặc vi phạm phân tách nhiệm vụ.
4. Rủi ro mất/trùng dữ liệu khi tích hợp, retry hoặc phục hồi.
5. Rủi ro gây dừng vận hành, không thể đóng sổ hoặc không thể giao hàng.
6. Rủi ro báo cáo quản trị sai hoặc thiếu dấu vết audit.

### 3.4. Mô hình chấm điểm tham khảo

Có thể chấm Impact, Likelihood và Detectability theo thang 1–5:

\[
Risk\ Score = Impact \times Likelihood \times Detectability
\]

Trong mô hình này, điểm Detectability càng cao nghĩa là càng khó phát hiện trước khi gây hậu quả. Doanh nghiệp cần định nghĩa ngưỡng và quy tắc riêng; công thức chỉ hỗ trợ sắp xếp ưu tiên, không thay thế đánh giá chuyên môn.

| Mức ưu tiên | Ví dụ | Cách xử lý UAT |
|---|---|---|
| Critical | Tự tạo và tự giải phóng payment; post sai pháp nhân; bỏ qua approval | Bắt buộc có test âm/dương, evidence và sign-off độc lập |
| High | Nhận hàng vượt tolerance; credit limit bị bỏ qua; mapping sai vật tư | Kiểm tra nhiều nhánh, đối chiếu downstream |
| Medium | Báo cáo phụ thiếu trường nhưng không sai posting | Test theo phạm vi sử dụng và kế hoạch khắc phục |
| Low | Sai nhãn hiển thị không ảnh hưởng nghiệp vụ | Ghi nhận, đánh giá và xử lý theo ưu tiên |

### 3.5. Mỗi test case phải có expected result rõ ràng

Expected result cần chỉ ra:

- Trạng thái chứng từ cuối.
- Số lượng, giá trị, currency và đơn vị.
- Pháp nhân, tài khoản, kỳ kế toán hoặc kho bị tác động.
- Người/role được phép hoặc bị từ chối.
- Thông báo hoặc mã lỗi cần xuất hiện.
- Bản ghi nào được tạo, cập nhật, giữ nguyên hoặc không được tạo.
- Kết quả ở hệ thống liên quan và báo cáo cần đối chiếu.

Không dùng câu “hệ thống xử lý đúng” nếu không nêu điều gì chứng minh điều đó.

## 4. Chuẩn bị trước khi chạy UAT

### 4.1. Điều kiện sẵn sàng

- Quy trình mục tiêu và yêu cầu đã được phê duyệt.
- SIT và các kiểm thử kỹ thuật cần thiết đã đạt hoặc có ngoại lệ được ghi nhận.
- Build, configuration, workflow và interface version đã xác định.
- Môi trường UAT ổn định và kết nối cần thiết hoạt động.
- Master data, opening balance và test data được chuẩn bị.
- User/role/approval limit được cấp theo persona.
- Test scenario, test script và expected result được process owner duyệt.
- Có hướng dẫn ghi defect, evidence và liên hệ hỗ trợ.
- Có lịch test, người thực hiện, người quan sát và người ra quyết định.
- Có cơ chế reset/reversal hoặc dữ liệu mới cho giao dịch làm thay đổi trạng thái.

### 4.2. Persona và vai trò

| Persona | Công việc thường gặp | Quyền cần xác minh |
|---|---|---|
| Requester | Tạo yêu cầu mua | Chỉ tạo trong cost center/phạm vi được giao |
| Buyer | Tạo và xử lý PO | Không tự duyệt PO của mình |
| Receiving clerk | Ghi nhận hàng/dịch vụ | Chỉ nhận tại plant/kho được cấp |
| AP processor | Nhập và post hóa đơn | Không tự giải phóng payment nếu policy cấm |
| Payment approver | Duyệt/giải phóng thanh toán | Phạm vi pháp nhân và hạn mức phù hợp |
| Sales user | Tạo sales order | Customer, sales area và credit policy đúng |
| Warehouse operator | Pick, pack, ship, transfer | Quyền theo warehouse/bin và loại movement |
| Accountant | Ghi sổ, đối chiếu, khóa sổ | Company code, ledger, period và journal authority |
| Master data steward | Tạo/sửa master | Quyền thay đổi và approval workflow độc lập |
| Manager/approver | Phê duyệt nghiệp vụ | Không duyệt giao dịch do chính mình tạo |

Một user test có nhiều role có thể che giấu lỗi phân quyền. Dùng persona riêng hoặc xác minh quyền thực tế trước mỗi test.

### 4.3. Chuẩn bị dữ liệu

Chuẩn bị cả dữ liệu hợp lệ và dữ liệu cố ý tạo ngoại lệ:

- Supplier/customer đang hoạt động, bị block, hết hiệu lực hoặc trùng thông tin.
- Material có mapping đầy đủ, thiếu mapping, UOM khác nhau hoặc bị ngừng sử dụng.
- PO/invoice/GR ở các trạng thái khác nhau.
- Credit limit, approval threshold và tolerance gần ngưỡng.
- Posting date trong kỳ mở, kỳ đóng và sát ngày chuyển kỳ.
- Kho có tồn đủ, tồn thiếu, batch/serial, hàng bị quality hold.
- Currency, exchange rate, tax code và payment term khác nhau.
- User có quyền hợp lệ, thiếu quyền, role hết hạn hoặc delegation.

Không đưa dữ liệu thật nhạy cảm vào môi trường UAT nếu chưa được phép. Dùng dữ liệu giả lập hoặc masking, nhưng vẫn giữ quan hệ nghiệp vụ đủ để test.

### 4.4. Quy tắc bảo vệ môi trường

- Không gửi lệnh thanh toán thật hoặc truyền bank file tới ngân hàng thật.
- Không gửi email/EDI tới đối tác thật nếu chưa có phê duyệt và endpoint test.
- Không tạo hóa đơn điện tử thật hoặc báo cáo thuế thật trong test.
- Không thay đổi tồn kho sản xuất hoặc dữ liệu production để tạo lỗi.
- Không dùng tài khoản quản trị chung để thay người dùng nghiệp vụ.
- Ghi lại mọi reset, reversal và cleanup.

## 5. Cấu trúc một UAT scenario/test case

Một test case có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Business process | P2P, O2C, Inventory, R2R… |
| Scenario | Mô tả công việc cần xác nhận |
| Risk/Control | Rủi ro và kiểm soát được kiểm tra |
| Priority | Critical/High/Medium/Low |
| Legal entity/org scope | Pháp nhân, plant, warehouse, sales area… |
| Persona/role | Người thực hiện và approver |
| Preconditions | Trạng thái ban đầu |
| Test data | Mã và giá trị dữ liệu |
| Steps | Các bước thao tác |
| Expected result | Trạng thái, số liệu và kiểm soát mong đợi |
| Actual result | Kết quả quan sát |
| Evidence | Document ID, screenshot, log, report |
| Status | Pass/Fail/Blocked/Not Run |
| Defect ID | Liên kết lỗi nếu có |
| Executed/reviewed by | Người chạy và người xác nhận |

### 5.1. Test case positive và negative

- Positive test xác nhận giao dịch hợp lệ được xử lý.
- Negative test xác nhận giao dịch không hợp lệ bị chặn hoặc chuyển exception đúng cách.
- Boundary test xác nhận logic tại ngưỡng.
- Recovery test xác nhận hệ thống tiếp tục an toàn sau gián đoạn.
- Authorization test xác nhận đúng người được phép và người không có quyền bị từ chối.

Một quy trình quan trọng nên có đủ các loại phù hợp, không chỉ một positive test.

### 5.2. Tách đề bài và phần tự đối chiếu

Trong UAT, test script cần đủ dữ liệu để người dùng thực hiện độc lập. Nếu có bài tập đào tạo, tách rõ dữ kiện, yêu cầu thực hiện và gợi ý kết quả; không đưa đáp án vào ngay trong phần bước chạy khiến người học chỉ sao chép.

## 6. Quy trình mua hàng Procure-to-Pay

P2P kiểm tra từ nhu cầu mua đến thanh toán nhà cung cấp. Các ngoại lệ có thể gây cam kết chi sai, nhận hàng sai, ghi nhận công nợ sai hoặc trả tiền sai người nhận.

### 6.1. Luồng thông thường

1. Requester tạo purchase requisition với vật tư/dịch vụ, số lượng, ngày cần và cost object.
2. Workflow chuyển yêu cầu tới người phê duyệt.
3. Buyer chuyển yêu cầu đã duyệt thành PO.
4. PO được phê duyệt và gửi nhà cung cấp.
5. Receiving clerk ghi nhận goods receipt hoặc service entry.
6. AP processor nhận và đối chiếu invoice.
7. Payment proposal được lập theo due date và điều khoản.
8. Người có thẩm quyền duyệt/giải phóng payment.
9. Ngân hàng hoặc hệ thống mô phỏng trả kết quả; kế toán đối chiếu.

### 6.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-P2P-01 | PR thiếu cost center hoặc account assignment | Không submit được hoặc vào exception có owner |
| UAT-P2P-02 | PO vượt approval threshold | Chuyển đúng cấp phê duyệt; chưa release khi chưa đủ |
| UAT-P2P-03 | Buyer tạo và tự duyệt PO | Bị chặn theo maker-checker |
| UAT-P2P-04 | PO dùng supplier bị block | Không phát hành PO hoặc có cảnh báo theo policy |
| UAT-P2P-05 | Supplier bank detail thay đổi trước payment | Yêu cầu xác minh/phê duyệt độc lập; lưu audit |
| UAT-P2P-06 | GR vượt quantity tolerance | Bị chặn hoặc chuyển approval; không tự nhận vượt |
| UAT-P2P-07 | Nhận hàng thiếu một phần | Ghi nhận đúng lượng thực nhận và open quantity còn lại |
| UAT-P2P-08 | Invoice trùng supplier/invoice number | Phát hiện duplicate, không post hoặc thanh toán lần hai |
| UAT-P2P-09 | Invoice cao hơn PO/GR vượt tolerance | Payment block hoặc exception theo matching policy |
| UAT-P2P-10 | Invoice tới trước GR | Để pending/blocked theo chính sách, không ghi nhận sai điều kiện |
| UAT-P2P-11 | Invoice thuộc kỳ đã đóng | Không post vào kỳ đóng; yêu cầu posting date hợp lệ hoặc exception |
| UAT-P2P-12 | Người nhập invoice tự giải phóng payment | Bị chặn hoặc workflow yêu cầu người khác |
| UAT-P2P-13 | Payment file gửi đi nhưng response bị mất | Tra cứu trạng thái trước retry; không trả tiền trùng |
| UAT-P2P-14 | Supplier bị block sau khi payment proposal lập | Kiểm tra payment block được áp dụng trước release |

### 6.3. Ví dụ: three-way match

Giả sử PO có 10 chiếc, đơn giá 500.000 VND. GR ghi nhận 8 chiếc. Supplier gửi invoice cho 10 chiếc.

Giá trị PO/invoice: 5.000.000 VND; giá trị hàng đã nhận: 4.000.000 VND. Nếu chính sách yêu cầu invoice chỉ được thanh toán theo lượng đã nhận, hệ thống phải block 1.000.000 VND tương ứng 2 chiếc chưa nhận hoặc đưa vào quy trình ngoại lệ được phê duyệt.

UAT cần kiểm tra:

- PO, GR và invoice cùng supplier, vật tư, currency, UOM và tham chiếu.
- Invoice quantity 10 không bị tự động coi là match với GR quantity 8.
- Chênh lệch được hiển thị theo dòng.
- Không tạo payment cho phần chưa đủ điều kiện.
- Khi nhận đủ 2 chiếc còn lại và chạy lại matching, trạng thái được cập nhật đúng mà không tạo GR/invoice trùng.

### 6.4. Điểm kiểm soát cần đối chiếu

- Supplier ID và bank account đã được xác minh.
- PO version và approval history.
- Quantity, UOM, price, tax, freight và currency.
- GR/service entry và quality status.
- Invoice number, invoice date, posting date, tax amount.
- Payment block, due date, payment method và payee.
- AP subledger, GR/IR và GL posting.

## 7. Quy trình bán hàng Order-to-Cash

O2C kiểm tra từ đơn bán đến thu tiền và đối soát công nợ. Ngoại lệ thường liên quan tới khách hàng bị block, credit limit, giá/chiết khấu, giao hàng, hóa đơn và ghi nhận tiền.

### 7.1. Luồng thông thường

1. Sales user tạo sales order cho customer hợp lệ.
2. Hệ thống kiểm tra sales area, giá, chiết khấu, thuế và credit status.
3. Kho kiểm tra availability, pick/pack và post goods issue.
4. Hệ thống tạo delivery và billing theo điều kiện.
5. AR ghi nhận khoản phải thu.
6. Khách hàng thanh toán; kế toán ghi nhận receipt.
7. Bank reconciliation và clearing hoàn tất.

### 7.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-O2C-01 | Customer bị block hoặc hết hiệu lực | Không tạo/giao dịch vượt chính sách |
| UAT-O2C-02 | Đơn vượt credit limit | Credit block hoặc approval đúng cấp |
| UAT-O2C-03 | Sales user tự thay credit limit rồi release order | Bị chặn theo quyền và workflow |
| UAT-O2C-04 | Chiết khấu vượt mức cho phép | Yêu cầu phê duyệt; không tự áp dụng |
| UAT-O2C-05 | Giá bán thiếu hoặc hết hiệu lực | Không dùng giá cũ không hợp lệ; chuyển exception |
| UAT-O2C-06 | Giao hàng thiếu | Ghi đúng partial delivery và remaining quantity |
| UAT-O2C-07 | Xuất kho vượt lượng khả dụng | Bị chặn hoặc theo chính sách negative stock được duyệt |
| UAT-O2C-08 | Hủy delivery sau goods issue | Dùng quy trình reversal/return, không xóa dấu vết |
| UAT-O2C-09 | Billing trùng delivery | Chống lập hóa đơn hai lần |
| UAT-O2C-10 | Hóa đơn sai tax code hoặc pháp nhân | Không post sai; phát hiện trước phát hành |
| UAT-O2C-11 | Khách trả thiếu hoặc trả thừa | Ghi nhận đúng residual/open item hoặc on-account |
| UAT-O2C-12 | Bank statement có dòng trùng | Không clearing hai lần |
| UAT-O2C-13 | Receipt không xác định được customer/invoice | Vào suspense/unapplied cash, không gán tùy tiện |
| UAT-O2C-14 | Credit note sau khi invoice đã thu một phần | Điều chỉnh công nợ và cash application đúng |

### 7.3. Ví dụ: credit limit

Customer có credit limit 500 triệu VND và open exposure hiện tại 420 triệu VND. Một sales order mới làm exposure tăng thêm 100 triệu VND.

Exposure sau giao dịch dự kiến là 520 triệu VND, vượt giới hạn 20 triệu. UAT cần xác nhận:

- Hệ thống tính đúng exposure theo policy (open order, delivery, invoice và khoản phải thu).
- Đơn bị credit block hoặc chuyển approval đúng quy trình.
- Sales user không thể tự thay limit hoặc bỏ block.
- Credit manager có thể xem dữ liệu và phê duyệt theo thẩm quyền.
- Khi khách thanh toán/clearing làm exposure giảm, việc release tuân theo policy và có audit.

Không mặc định mọi doanh nghiệp tính exposure giống nhau; test phải theo công thức credit management đã phê duyệt.

## 8. Quản lý kho và tồn kho

Kiểm thử kho cần bảo đảm quantity, UOM, batch/serial, location, valuation và trạng thái chất lượng nhất quán giữa ERP và WMS nếu có tích hợp.

### 8.1. Luồng thông thường

1. Nhận yêu cầu nhập, xuất, chuyển hoặc cấp phát.
2. Kiểm tra vật tư, plant, storage location và trạng thái tồn.
3. Thực hiện thao tác kho theo quyền.
4. Post material movement.
5. Kiểm tra tồn khả dụng, tồn quality/blocked và giá trị tồn.
6. Đối chiếu giao dịch giữa ERP, WMS và báo cáo kho.

### 8.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-INV-01 | Xuất kho vượt tồn khả dụng | Bị chặn hoặc xử lý theo policy negative stock đã duyệt |
| UAT-INV-02 | Nhập hàng sai vật tư/plant | Không ghi nhận vào kho sai |
| UAT-INV-03 | UOM nguồn khác UOM cơ sở | Quy đổi đúng; không nhân/chia sai hệ số |
| UAT-INV-04 | Batch hết hạn hoặc bị quality hold | Không được cấp phát như hàng khả dụng |
| UAT-INV-05 | Serial number trùng | Từ chối hoặc cảnh báo theo quy tắc duy nhất |
| UAT-INV-06 | Chuyển kho bị gián đoạn giữa hai bước | Không tạo tồn ở cả hai kho hoặc mất tồn |
| UAT-INV-07 | Goods issue bị gửi lặp từ WMS | Idempotency ngăn movement trùng |
| UAT-INV-08 | Kiểm kê chênh lệch lớn | Yêu cầu recount/approval trước khi post |
| UAT-INV-09 | Người kiểm kê tự post điều chỉnh | Bị chặn theo SoD hoặc kiểm soát bù |
| UAT-INV-10 | Hủy movement đã post | Reversal đúng tham chiếu, không xóa lịch sử |
| UAT-INV-11 | Posting date thuộc kỳ kho/tài chính đã đóng | Bị chặn hoặc xử lý theo quyền mở kỳ |
| UAT-INV-12 | Mã vật tư bị block nhưng vẫn có lệnh xuất | Không xử lý trái trạng thái master |
| UAT-INV-13 | Pick thiếu một phần | Cập nhật picked/remaining quantity chính xác |
| UAT-INV-14 | WMS trả timeout sau khi ERP đã nhận movement | Query trạng thái trước retry, không ghi trùng |

### 8.3. Ví dụ: chuyển kho hai bước

Chuyển 20 chiếc từ kho A sang kho B. Quy trình dùng bước xuất khỏi kho nguồn và bước nhận tại kho đích.

UAT cần kiểm tra:

- Sau khi post bước xuất, 20 chiếc ở kho A giảm và nằm trong trạng thái đang chuyển (nếu thiết kế có stock in transit).
- Kho B chưa có tồn khả dụng trước khi xác nhận nhận.
- Khi kho B nhận đủ 20 chiếc, tồn tăng đúng.
- Nếu kho B chỉ nhận 18 chiếc, chênh lệch 2 chiếc được ghi nhận và xử lý theo quy trình.
- Nếu message nhận hàng gửi lặp, không tạo thêm 18/20 chiếc.
- Báo cáo tồn theo kho và tổng tồn toàn công ty không bị nhân đôi.

### 8.4. Đối chiếu kho

Đối chiếu theo vật tư, plant, storage location, batch/serial, UOM, stock type và thời điểm. Tổng số lượng toàn công ty có thể không đổi trong chuyển kho nội bộ, nhưng phân bổ theo kho và trạng thái phải đúng. Với movement có ảnh hưởng tài chính, đối chiếu valuation và GL.

## 9. Tài chính, kế toán và đóng kỳ

R2R UAT xác nhận nghiệp vụ được ghi đúng tài khoản, chiều phân tích, pháp nhân, ledger và kỳ kế toán. Các ngoại lệ có thể ảnh hưởng báo cáo tài chính, thuế và khả năng đóng sổ.

### 9.1. Luồng thông thường

1. Giao dịch nghiệp vụ phát sinh ở AP, AR, Inventory, Asset hoặc module khác.
2. Subledger tạo bút toán theo account determination.
3. Bút toán được chuyển sang GL.
4. Kế toán kiểm tra, điều chỉnh và đối chiếu.
5. Các tài khoản kiểm soát được reconcile.
6. Thực hiện period-end close và lập báo cáo.

### 9.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-FIN-01 | Post journal vào fiscal period đã đóng | Bị chặn với thông báo rõ; không tự mở kỳ |
| UAT-FIN-02 | Posting date khác document date | Áp dụng đúng quy tắc kỳ và audit |
| UAT-FIN-03 | Journal không cân bằng | Không post; yêu cầu cân bằng debit/credit |
| UAT-FIN-04 | Sai company code hoặc ledger | Bị chặn hoặc xác thực trước post |
| UAT-FIN-05 | GL account bị block/inactive | Không cho ghi sổ vào tài khoản không hợp lệ |
| UAT-FIN-06 | Journal vượt approval threshold | Chuyển đúng cấp duyệt |
| UAT-FIN-07 | Người lập tự phê duyệt journal | Bị chặn theo maker-checker |
| UAT-FIN-08 | Currency ngoại tệ thiếu exchange rate | Không tự dùng tỷ giá không được phê duyệt |
| UAT-FIN-09 | Rounding/tax calculation lệch | Sai lệch được xử lý theo precision và policy |
| UAT-FIN-10 | Reversal vào kỳ khác | Tham chiếu chứng từ gốc, đúng kỳ và lý do |
| UAT-FIN-11 | Subledger và GL lệch | Reconciliation phát hiện và không đóng kỳ khi chưa xử lý |
| UAT-FIN-12 | Batch posting chạy lặp | Không tạo bút toán trùng |
| UAT-FIN-13 | Cost center/profit center hết hiệu lực | Từ chối hoặc yêu cầu dimension hợp lệ |
| UAT-FIN-14 | Người dùng cố thay đổi period control | Chỉ role được ủy quyền mới được thực hiện |

### 9.3. Ví dụ: sai kỳ kế toán

Một invoice có document date 31/03 nhưng posting date dự kiến 01/04. Kỳ tháng 03 đã đóng, kỳ tháng 04 đang mở.

UAT phải xác nhận:

- Document date và posting date được lưu riêng.
- Posting vào tháng 04 nếu quy tắc kế toán cho phép.
- Hệ thống không tự mở kỳ tháng 03 hoặc ghi vào kỳ đã đóng.
- Báo cáo và tax date sử dụng đúng trường ngày theo policy.
- Audit log giữ lý do nếu người có quyền được phép override.

Không tự giả định document date luôn quyết định fiscal period; phải theo accounting policy và cấu hình đã phê duyệt.

### 9.4. Đối chiếu tài chính

Kiểm tra tối thiểu:

- AP subledger với GL control account.
- AR subledger với GL control account.
- GR/IR clearing và goods receipt/invoice receipt.
- Inventory valuation với inventory GL.
- Bank clearing với bank statement.
- Fixed asset subledger với GL.
- Debit/credit totals và trial balance.
- Company code, ledger, currency và fiscal period.

Một chứng từ hiển thị “Posted” chưa đủ; cần xác nhận bút toán và báo cáo downstream phản ánh đúng.

## 10. Master data và thay đổi nhạy cảm

Master data ảnh hưởng nhiều giao dịch và có thể được dùng chung giữa các pháp nhân. Sai một trường supplier, customer, vật tư, tài khoản hoặc điều khoản thanh toán có thể lan rộng trước khi phát hiện.

### 10.1. Luồng thông thường

1. Người yêu cầu gửi đề nghị tạo/sửa master.
2. Data steward kiểm tra đầy đủ và trùng lặp.
3. Dữ liệu được phê duyệt theo loại thay đổi và mức rủi ro.
4. Master được kích hoạt trong phạm vi pháp nhân/tổ chức phù hợp.
5. Các hệ thống liên quan nhận dữ liệu mới.
6. Owner kiểm tra và xác nhận kết quả.

### 10.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-MD-01 | Tạo supplier trùng tax ID hoặc registration ID | Duplicate check phát hiện và chặn/đưa review |
| UAT-MD-02 | Thay đổi bank detail | Xác minh độc lập, phê duyệt và audit đầy đủ |
| UAT-MD-03 | Supplier/customer bị block | Giao dịch mới bị chặn theo policy |
| UAT-MD-04 | Master hết hiệu lực | Không dùng cho giao dịch có ngày hiệu lực ngoài phạm vi |
| UAT-MD-05 | Thay đổi payment term sau khi invoice đã tạo | Không âm thầm thay đổi điều kiện đã chốt nếu policy không cho phép |
| UAT-MD-06 | Vật tư đổi base UOM | Kiểm tra tồn, open PO, BOM và quy đổi trước khi áp dụng |
| UAT-MD-07 | Mapping thiếu ở một pháp nhân | Giao dịch đúng pháp nhân được xử lý; pháp nhân khác không bị ảnh hưởng |
| UAT-MD-08 | Người tạo master tự duyệt thay đổi | Bị chặn theo SoD |
| UAT-MD-09 | Master toàn cục thay đổi ảnh hưởng nhiều company code | Xác nhận phạm vi, phê duyệt và thông báo các owner |
| UAT-MD-10 | Import file chứa dòng lỗi và dòng hợp lệ | Xử lý theo atomic/partial policy, báo rõ từng dòng |
| UAT-MD-11 | Xóa master đang có giao dịch tham chiếu | Không xóa phá lịch sử; dùng block/validity theo policy |
| UAT-MD-12 | Hai người sửa cùng master | Version/concurrency control ngăn ghi đè âm thầm |

### 10.3. Ví dụ: thay đổi bank detail nhà cung cấp

Supplier S-100 đang có tài khoản ngân hàng đã xác minh. Người dùng gửi yêu cầu đổi tài khoản.

UAT cần kiểm tra:

- Người yêu cầu không thể tự phê duyệt thay đổi.
- Thông tin mới có bước xác minh qua kênh độc lập theo chính sách.
- Có lưu giá trị trước/sau, người yêu cầu, người duyệt và thời điểm.
- Thay đổi chưa được phê duyệt không được dùng cho payment proposal.
- Sau khi duyệt, payment sử dụng đúng tài khoản mới và đúng effective date.
- Nếu thay đổi bị từ chối, dữ liệu cũ vẫn được dùng.
- Nếu một payment đã được tạo trước thời điểm thay đổi, hệ thống xử lý theo policy đã phê duyệt, không tự đổi payee không có audit.

Đây là scenario ưu tiên cao vì sai bank detail có thể dẫn tới chuyển tiền không thể thu hồi.

## 11. Phân quyền và phân tách nhiệm vụ

UAT cần xác nhận người dùng có thể làm đúng công việc được giao và không thể thực hiện hành động vượt quyền. Kiểm tra cả giao diện, API, workflow, batch và các account liên quan.

### 11.1. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-SEC-01 | User không có quyền post invoice | Bị từ chối; không có chứng từ được tạo |
| UAT-SEC-02 | Buyer tự approve PO | Workflow chặn self-approval |
| UAT-SEC-03 | AP processor tự release payment | Bị chặn hoặc chuyển approver độc lập |
| UAT-SEC-04 | User có quyền LE01 thử truy cập LE02 | Bị từ chối và ghi log |
| UAT-SEC-05 | Role hết hạn nhưng session còn mở | Quyền hết hạn không được tiếp tục sử dụng theo policy |
| UAT-SEC-06 | Delegation cho người có conflict | Không kích hoạt hoặc bị giới hạn theo rule |
| UAT-SEC-07 | Emergency access hết thời hạn | Quyền tự thu hồi; thao tác sau hạn bị từ chối |
| UAT-SEC-08 | User dùng account phụ để tự duyệt | Kiểm soát theo person identity ngăn bypass |
| UAT-SEC-09 | Service account có quyền quá rộng | API/operation ngoài scope bị từ chối |
| UAT-SEC-10 | Người dùng sửa role/workflow của chính mình | Bị chặn hoặc cần phê duyệt độc lập |

### 11.2. Kết quả cần xác nhận

- Role và permission thực tế đúng assignment.
- Scope company code, plant, warehouse, ledger và object được cưỡng chế.
- Người tạo không tự approve giao dịch của mình.
- Delegation có người, scope, hạn mức và ngày hết hạn.
- Emergency access có phê duyệt, audit và post-use review.
- API/backend áp dụng cùng kiểm soát với UI.
- Các lần bị từ chối không tạo side effect.

## 12. Tích hợp và xử lý giao dịch bất thường

UAT tích hợp tập trung vào điều người dùng nhìn thấy ở quy trình: dữ liệu đi đúng hệ thống, kết quả phản hồi rõ, trạng thái có thể truy vết và không mất/trùng giao dịch.

### 12.1. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-INT-01 | Message bị gửi lặp | Không tạo tác động nghiệp vụ trùng |
| UAT-INT-02 | Target đã commit nhưng response bị mất | Query target và trả lại document ID cũ |
| UAT-INT-03 | Target từ chối do mapping thiếu | Giao dịch vào exception, không giả thành công |
| UAT-INT-04 | ACK kỹ thuật đến nhưng business response chưa có | Không kết luận nghiệp vụ hoàn tất |
| UAT-INT-05 | Message đến sai thứ tự | Không ghi lùi version/trạng thái |
| UAT-INT-06 | Target ngừng hoạt động | Durable queue giữ message; có trạng thái pending/unknown |
| UAT-INT-07 | Retry sau outage | Không tạo chứng từ trùng; có đối soát |
| UAT-INT-08 | Partial acceptance | Kết quả theo từng dòng; bổ sung đúng phần được phép |
| UAT-INT-09 | Payload thiếu field bắt buộc | Validation từ chối rõ ràng |
| UAT-INT-10 | Currency/UOM không hỗ trợ | Không tự chuyển đổi sai |
| UAT-INT-11 | Response đến muộn | Không ghi đè trạng thái mới hơn |
| UAT-INT-12 | Queue backlog vượt SLA | Cảnh báo, owner và quy trình escalation |

### 12.2. Ví dụ: timeout sau khi target đã ghi chứng từ

ERP gửi một đơn bán sang hệ thống đích. Target tạo chứng từ thành công nhưng response bị mất. Source hiển thị timeout.

UAT phải xác nhận:

- Source ghi nhận trạng thái chưa rõ kết quả, không hiển thị thành công giả.
- Người dùng có thể tra cứu theo business key/correlation ID.
- Nếu target đã tạo chứng từ, hệ thống trả lại document ID cũ.
- Retry không tạo chứng từ thứ hai.
- Nếu target chưa nhận request, giao dịch được retry theo chính sách.
- Nếu không xác định được, giao dịch vào queue xử lý có owner; không để người dùng và job nền cùng replay.

### 12.3. Đối chiếu đầu-cuối

Kiểm tra source request, integration message, target document, business response và số liệu nghiệp vụ. Technical ACK chỉ chứng minh message đã tới một tầng kỹ thuật; không chứng minh chứng từ nghiệp vụ đã được tạo hoặc post.

## 13. Chuyển đổi dữ liệu và số dư đầu kỳ

UAT sau migration xác nhận người dùng có thể tiếp tục công việc trên dữ liệu đã chuyển đổi và các số dư/open items phản ánh đúng hệ thống nguồn. Không chỉ kiểm tra số bản ghi đã nạp; phải kiểm tra ý nghĩa, quan hệ và khả năng sử dụng.

### 13.1. Luồng thông thường

1. Chọn phạm vi dữ liệu và cut-off date.
2. Làm sạch, chuẩn hóa và mapping dữ liệu nguồn.
3. Nạp master data, opening balances và open items theo thứ tự phụ thuộc.
4. Đối chiếu control totals và các mẫu bản ghi.
5. Người dùng nghiệp vụ mở và xử lý giao dịch tiếp theo trên dữ liệu đã nạp.
6. Ghi nhận exception, sửa lỗi và chạy lại theo quy tắc kiểm soát.

### 13.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-MIG-01 | Supplier/customer thiếu trường bắt buộc | Reject/quarantine; không nạp master không đủ điều kiện |
| UAT-MIG-02 | Mapping nhiều mã nguồn về cùng mã đích ngoài ý muốn | Phát hiện duplicate/collision và dừng nạp phần ảnh hưởng |
| UAT-MIG-03 | Opening balance không cân bằng debit/credit | Không chấp nhận cutover; đối chiếu và sửa nguồn |
| UAT-MIG-04 | Tổng AP/AR subledger lệch GL | Không sign-off; tìm nguyên nhân theo account/currency |
| UAT-MIG-05 | Open item thiếu due date hoặc currency | Không nạp sai điều kiện thanh toán/thu tiền |
| UAT-MIG-06 | Dữ liệu trùng khi chạy lại migration | Idempotency/batch control ngăn nạp trùng |
| UAT-MIG-07 | Bản ghi lỗi bị bỏ qua nhưng tổng record vẫn khớp | Reconcile rejected records và xác định tác động nghiệp vụ |
| UAT-MIG-08 | Cut-off date không nhất quán giữa module | Không trộn giao dịch trước/sau cut-off |
| UAT-MIG-09 | Tài sản cố định thiếu acquisition date hoặc accumulated depreciation | Không ghi nhận sai net book value |
| UAT-MIG-10 | Tồn kho thiếu batch/serial hoặc stock type | Không coi tồn không truy nguyên được là khả dụng |
| UAT-MIG-11 | Open PO/GR/IR bị mất liên kết | Người dùng không thể đối chiếu hoặc xử lý tiếp |
| UAT-MIG-12 | Rerun một phần sau lỗi | Không nhân đôi phần đã nạp; ghi rõ batch/version |

### 13.3. Ví dụ: opening balance và open items

Giả sử tại cut-off:

- AP open items: 1.200.000.000 VND.
- AR open items: 950.000.000 VND.
- Inventory valuation: 2.500.000.000 VND.
- GL control account AP, AR và inventory tương ứng theo trial balance.

UAT cần:

- Đối chiếu tổng theo company code, currency, reconciliation account và loại chứng từ.
- Chọn mẫu supplier/customer và xác nhận invoice number, due date, amount, currency, payment term.
- Xác nhận tồn kho theo material, plant, storage location, batch/serial và stock type.
- Thử thanh toán/thu tiền một open item test hoặc mô phỏng có kiểm soát.
- Thử clearing/partial payment theo quy tắc.
- Đảm bảo dữ liệu nguồn không bị cộng hai lần khi migration rerun.

Các con số trên là ví dụ minh họa. Số nghiệm thu thực tế phải lấy từ control total đã được Finance/Data Owner phê duyệt.

### 13.4. Đối chiếu migration

Không chỉ so sánh tổng tiền. Kiểm tra theo nhiều chiều:

- Record count: source, transformed, loaded, rejected.
- Amount/quantity: tổng theo pháp nhân, currency, account, material và kỳ.
- Completeness: bản ghi bắt buộc có mặt.
- Accuracy: trường và mapping đúng.
- Uniqueness: không trùng khóa nghiệp vụ.
- Referential integrity: quan hệ supplier–invoice, PO–GR, customer–AR, material–plant.
- Usability: người dùng có thể tiếp tục xử lý open items sau chuyển đổi.

## 14. Quy trình liên pháp nhân và giao dịch intercompany

Mô hình nhiều pháp nhân làm tăng rủi ro sai company code, sai bên đối ứng, sai currency, lệch kỳ và thiếu đối chiếu. UAT cần kiểm tra cả giao dịch trong một công ty và luồng qua hai công ty.

### 14.1. Luồng thông thường

1. Pháp nhân bán tạo giao dịch liên công ty theo agreement.
2. Hệ thống xác định partner company và điều khoản.
3. Giao dịch được ghi nhận ở pháp nhân gửi.
4. Pháp nhân nhận ghi nhận chứng từ đối ứng.
5. Hai bên đối chiếu amount, currency, tax, quantity và kỳ.
6. Consolidation loại trừ giao dịch nội bộ theo quy tắc.

### 14.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-IC-01 | Chọn sai partner company | Validation phát hiện; không post sai đối ứng |
| UAT-IC-02 | Chỉ một pháp nhân ghi nhận giao dịch | Báo cáo unmatched intercompany và owner xử lý |
| UAT-IC-03 | Hai bên dùng currency/tỷ giá khác nhau | Chênh lệch được xác định theo policy |
| UAT-IC-04 | Hai bên post vào kỳ khác nhau | Exception được ghi nhận, không âm thầm net |
| UAT-IC-05 | Tax code không tương thích | Bị cảnh báo/từ chối theo tax policy |
| UAT-IC-06 | Giao dịch bị gửi lặp sang pháp nhân nhận | Chống duplicate theo reference |
| UAT-IC-07 | Một bên hủy sau khi bên kia đã post | Quy trình reversal/credit/debit note đồng bộ |
| UAT-IC-08 | User có quyền ở LE01 thử sửa dữ liệu LE02 | Bị chặn nếu không có scope được cấp |
| UAT-IC-09 | Giao dịch intercompany thiếu reference | Không thể đóng reconciliation nếu thiếu liên kết |
| UAT-IC-10 | Consolidation loại trừ sai | Báo cáo hợp nhất phát hiện chênh lệch |

### 14.3. Ví dụ: giao dịch bán nội bộ

LE01 cung cấp dịch vụ cho LE02 với giá trị 100.000.000 VND. LE01 ghi nhận doanh thu nội bộ và khoản phải thu; LE02 ghi nhận chi phí và khoản phải trả theo thỏa thuận.

UAT kiểm tra:

- Hai bên dùng đúng partner company và intercompany reference.
- Amount, currency, service period và tax treatment khớp chính sách.
- Khi một bên chưa post, báo cáo đối chiếu thể hiện unmatched item.
- Retry không tạo thêm chứng từ ở bên nhận.
- Hủy/sửa được phản ánh ở cả hai phía qua quy trình được phê duyệt.
- Consolidation loại trừ đúng doanh thu/chi phí nội bộ.

## 15. Quy trình đóng kỳ và vận hành cuối kỳ

Các bước period-end thường phụ thuộc nhau. UAT cần kiểm tra không chỉ từng job mà cả thứ tự, điều kiện hoàn tất và cách xử lý khi một bước thất bại.

### 15.1. Các hoạt động thường gặp

- Đóng các giao dịch vận hành theo cut-off.
- Kiểm tra GR/IR và open PO/GR.
- Đối chiếu AP, AR, bank và inventory.
- Chạy depreciation, accrual, allocation hoặc valuation.
- Đánh giá tỷ giá và chênh lệch.
- Reconcile subledger với GL.
- Review journal và điều chỉnh.
- Đóng kỳ theo module/company code.
- Lập trial balance, financial statement và management report.

### 15.2. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-CLOSE-01 | Còn batch/interface chưa hoàn tất | Close checklist phát hiện pending item |
| UAT-CLOSE-02 | AP/AR chưa reconcile với GL | Không sign-off close; tạo exception |
| UAT-CLOSE-03 | GR/IR có khoản treo quá hạn | Có aging, owner và lý do |
| UAT-CLOSE-04 | Depreciation job chạy lặp | Không double-post |
| UAT-CLOSE-05 | Exchange rate thiếu | Không tự dùng tỷ giá không được duyệt |
| UAT-CLOSE-06 | User không có quyền cố mở kỳ | Bị từ chối và ghi audit |
| UAT-CLOSE-07 | Journal adjustment chưa duyệt | Không đưa vào final balance |
| UAT-CLOSE-08 | Một pháp nhân đã close, pháp nhân khác chưa close | Trạng thái theo từng company code, không nhầm toàn tập đoàn |
| UAT-CLOSE-09 | Job fail giữa chừng rồi restart | Resume/re-run an toàn, không duplicate |
| UAT-CLOSE-10 | Báo cáo dùng dữ liệu chưa cập nhật | Thể hiện timestamp/status và không tuyên bố final |

### 15.3. Ví dụ: close checklist

Kế toán LE01 chuẩn bị đóng tháng. UAT cần xác nhận:

- Các interface bắt buộc đã hoàn tất hoặc có exception được owner chấp nhận.
- Subledger AP/AR và GL control accounts reconcile.
- GR/IR và inventory variance được review.
- Journal điều chỉnh đã được duyệt.
- Các job valuation/depreciation chạy đúng một lần.
- Người không có quyền không thể mở lại kỳ.
- Trial balance và báo cáo final phản ánh đúng dữ liệu sau close.
- Nếu close job thất bại, restart không tạo bút toán trùng.

## 16. Kiểm thử báo cáo và thông tin quản trị

Báo cáo là đầu ra nghiệp vụ được sử dụng để ra quyết định, đối soát và tuân thủ. UAT phải kiểm tra logic, filter, phạm vi pháp nhân, thời điểm dữ liệu và khả năng drill-down.

### 16.1. Ngoại lệ có rủi ro cao

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| UAT-RPT-01 | Báo cáo thiếu một company code trong scope | Phát hiện thiếu phạm vi |
| UAT-RPT-02 | User không có quyền xem pháp nhân khác | Dữ liệu bị giới hạn đúng |
| UAT-RPT-03 | Báo cáo dùng exchange rate sai ngày | Giá trị quy đổi không khớp policy |
| UAT-RPT-04 | Filter ngày bỏ sót giao dịch đúng cut-off | Boundary date được kiểm tra |
| UAT-RPT-05 | Báo cáo chạy trước khi batch hoàn tất | Trạng thái/timestamp cho biết dữ liệu chưa final |
| UAT-RPT-06 | Drill-down tới chứng từ bị từ chối | Không lộ dữ liệu vượt quyền |
| UAT-RPT-07 | Tổng báo cáo lệch subledger/GL | Reconciliation phát hiện sai lệch |
| UAT-RPT-08 | Export chứa dữ liệu nhạy cảm | Masking/authorization theo policy |

### 16.2. Đối chiếu report

Chọn mẫu từ báo cáo và truy ngược về chứng từ nguồn. Kiểm tra tổng, filter, currency, ngày, company code, trạng thái và quyền. Không chỉ xác nhận báo cáo mở được hoặc tải Excel thành công.

## 17. Tổ chức các vòng chạy UAT

### 17.1. Chuẩn bị và walkthrough

Trước khi chạy chính thức:

- Process owner xác nhận scenario, expected result và precondition.
- Test lead kiểm tra dữ liệu, persona và môi trường.
- Nhóm triển khai walkthrough cách sử dụng và thu thập evidence.
- Người dùng xác nhận họ có thể tự thực hiện các bước và hiểu tiêu chí Pass/Fail.
- Các dependency ngoài UAT được xác định rõ, như ngân hàng giả lập, WMS, EDI hoặc tax service.

Walkthrough chỉ giúp chuẩn bị; kết quả nghiệm thu phải đến từ người dùng thực hiện kịch bản.

### 17.2. Execution cycle

1. Test lead công bố test run, build, environment và dữ liệu.
2. Tester xác nhận user/role và precondition.
3. Thực hiện scenario theo đúng thứ tự.
4. Ghi actual result, document ID và evidence ở từng điểm kiểm soát.
5. Đánh dấu Pass, Fail, Blocked hoặc Not Run.
6. Nếu Fail, tạo defect và liên kết test case.
7. Nếu Blocked, ghi dependency, owner và kế hoạch chạy lại.
8. Test lead tổng hợp kết quả theo process, pháp nhân và risk.

### 17.3. Retest và regression trong UAT

Sau khi defect được sửa:

- Xác nhận build/configuration đã triển khai.
- Retest đúng điều kiện gây lỗi ban đầu.
- Kiểm tra các nhánh liên quan và downstream.
- Chạy lại test bị ảnh hưởng bởi cùng rule hoặc component.
- Người dùng nghiệp vụ xác nhận hành vi đã sửa nếu defect ảnh hưởng UAT acceptance.
- Giữ liên kết defect cũ, fix reference và test run mới.

Không thay dữ liệu hoặc expected result giữa lần chạy mà không ghi lại lý do và version.

### 17.4. UAT theo nhiều pháp nhân

Với tập đoàn nhiều company code:

- Chọn ít nhất một scenario đại diện cho từng mô hình quy trình/pháp nhân khác nhau.
- Kiểm tra cấu hình riêng và cấu hình dùng chung.
- Kiểm tra user scope và quyền cross-entity.
- Kiểm tra tax, currency, fiscal calendar và approval limit riêng.
- Kiểm tra báo cáo hợp nhất và intercompany nếu nằm trong phạm vi.
- Không suy ra LE02 đạt chỉ vì LE01 đã đạt khi hai pháp nhân có cấu hình hoặc dữ liệu khác nhau.

### 17.5. Quản lý lịch và tiến độ

Lịch UAT nên thể hiện:

- Scenario và process owner.
- Người thực hiện, approver và người hỗ trợ.
- Dữ liệu/phụ thuộc cần chuẩn bị.
- Ngày chạy, thời lượng dự kiến và cửa sổ hệ thống.
- Mức ưu tiên và thứ tự dependency.
- Retest window và buffer xử lý defect.
- Mốc sign-off và release decision.

Không xếp lịch các test phụ thuộc vào một job hoặc interface chưa sẵn sàng rồi tính thời gian chờ là thời gian kiểm thử.

## 18. Quản lý defect và triage trong UAT

### 18.1. Khi nào cần tạo defect?

Tạo defect khi actual result khác expected result đã duyệt, bao gồm:

- Giao dịch hợp lệ bị từ chối sai.
- Giao dịch không hợp lệ được chấp nhận.
- Sai số lượng, giá trị, currency, account, company code hoặc trạng thái.
- Workflow sai người, sai thứ tự hoặc thiếu phê duyệt.
- Interface mất/trùng dữ liệu hoặc phản hồi không nhất quán.
- Báo cáo sai hoặc không thể truy nguyên.
- User có thể thực hiện hành động vượt quyền.

Yêu cầu mới hoặc thay đổi quy trình không tự động là defect. Cần phân loại change request, clarification hoặc defect theo baseline requirement.

### 18.2. Nội dung defect

| Trường | Nội dung |
|---|---|
| Defect ID | Mã duy nhất |
| Summary | Hành vi sai ngắn gọn |
| Test ID/run ID | Scenario và lần chạy phát hiện |
| Process/legal entity | Quy trình và pháp nhân |
| User/role | Persona và quyền thực hiện |
| Build/configuration | Version thực tế |
| Preconditions/data | Điều kiện và dữ liệu |
| Steps | Các bước tái hiện |
| Expected/actual | Kết quả mong đợi và thực tế |
| Evidence | Document ID, log, screenshot, report |
| Severity/priority | Mức ảnh hưởng và thứ tự xử lý |
| Owner/root cause | Người xử lý và nguyên nhân |
| Fix reference | Change/build/configuration |
| Retest/regression | Kết quả xác nhận sau sửa |

### 18.3. Severity tham khảo

| Severity | Mô tả | Ví dụ |
|---|---|---|
| Critical | Có thể gây thất thoát lớn, sai sổ trọng yếu, vi phạm quyền hoặc không thể vận hành quy trình trọng yếu | Payment trùng; self-approval; post sai pháp nhân diện rộng |
| High | Quy trình chính bị chặn hoặc kết quả tài chính/dữ liệu sai đáng kể | Invoice matching sai; tồn kho sai; interface mất giao dịch |
| Medium | Có workaround kiểm soát được, ảnh hưởng một phần chức năng | Một báo cáo phụ sai filter nhưng dữ liệu nguồn đúng |
| Low | Ảnh hưởng nhỏ, không làm sai giao dịch hoặc kiểm soát | Nhãn hiển thị hoặc căn chỉnh |

Severity phải dựa trên hậu quả và phạm vi, không chỉ dựa trên số người báo lỗi.

### 18.4. Triage

Tại triage:

1. Xác nhận lỗi tái hiện được và có evidence.
2. Phân loại defect, change request hoặc data issue.
3. Xác định process, pháp nhân, role và hệ thống bị ảnh hưởng.
4. Đánh giá severity, workaround và rủi ro.
5. Giao owner và target resolution date.
6. Quyết định cần retest và regression phạm vi nào.
7. Escalate Critical/High tới release owner và process owner.

### 18.5. Không đóng defect chỉ bằng lời xác nhận

Defect chỉ nên đóng khi:

- Fix đã triển khai đúng build/configuration.
- Retest đạt.
- Regression bắt buộc đạt.
- Evidence có thể truy nguyên.
- Business owner xác nhận nếu lỗi ảnh hưởng quy trình nghiệp vụ.
- Không còn side effect chưa xử lý.

Nếu retest Fail, reopen defect. Nếu regression tạo lỗi mới, tạo defect riêng và liên kết với change gây ảnh hưởng.

## 19. Evidence và khả năng truy nguyên

### 19.1. Evidence cần thu thập

- Test ID, test run ID và version script.
- Environment, build, configuration và timestamp.
- Person/account, role, pháp nhân và scope.
- Input data và trạng thái precondition.
- Document ID và reference giữa các chứng từ.
- Screenshot ở điểm kiểm soát quan trọng.
- Workflow history, approval actor và decision.
- API/EDI request-response hoặc message/correlation ID khi liên quan.
- Posting document, journal, subledger và report.
- Actual result, expected result và người xác nhận.

### 19.2. Evidence theo loại nghiệp vụ

| Loại test | Evidence quan trọng |
|---|---|
| P2P | PR, PO, approval history, GR, invoice, payment proposal, payment status |
| O2C | Sales order, credit check, delivery, goods issue, billing, receipt, clearing |
| Inventory | Material document, batch/serial, stock by location, valuation, WMS response |
| Finance | Journal, posting period, account, ledger, reconciliation và trial balance |
| Master data | Change request, before/after, approver, validity và downstream use |
| Security | User/role/scope, request bị từ chối, audit log, workflow actor |
| Integration | Business key, message ID, correlation ID, target document ID, ACK/response |
| Migration | Source/loaded/rejected totals, mapping, sample records và reconciliation |

### 19.3. Bảo vệ dữ liệu trong evidence

- Mask account number, personal data và thông tin nhạy cảm khi không cần hiển thị.
- Không chụp hoặc lưu access token, password, secret hoặc certificate private key.
- Chỉ chia sẻ evidence cho người có quyền.
- Ghi rõ môi trường test và không nhầm với chứng từ production.
- Lưu theo repository và retention policy của dự án.
- Không chỉnh sửa screenshot/log để che sai lệch; nếu cần redaction, giữ bản gốc ở nơi được bảo vệ và ghi dấu bản đã che.

### 19.4. Evidence phải chứng minh kết quả

Screenshot thông báo “Success” chưa đủ nếu chưa xác nhận chứng từ đích. Với giao dịch tài chính, cần kiểm tra document number, company code, currency, amount, account và kỳ. Với interface, cần đối chiếu request, response và trạng thái tại hai hệ thống. Với quyền, cần chứng minh hành động bị từ chối ở backend và không tạo side effect.

## 20. Vai trò, sign-off và tiêu chí nghiệm thu

### 20.1. Trách nhiệm

| Vai trò | Trách nhiệm trong UAT |
|---|---|
| Business/process owner | Phê duyệt scenario, expected result và xác nhận quy trình |
| Key user/UAT tester | Thực hiện test, ghi actual result và evidence |
| Test lead | Lập kế hoạch, quản lý test run, defect, coverage và báo cáo |
| Project manager | Điều phối nguồn lực, lịch, phụ thuộc và escalation |
| Functional consultant | Làm rõ cấu hình/quy tắc và hỗ trợ phân tích lỗi |
| Technical/integration owner | Hỗ trợ interface, job, log và xử lý lỗi kỹ thuật |
| Data owner | Xác nhận master, migration, opening balance và reconciliation |
| Security/IAM owner | Xác nhận role, scope, SoD và negative access |
| Finance controller | Xác nhận posting, account, kỳ và số liệu đối chiếu |
| Operations/support | Xác nhận runbook, monitoring, quyền hỗ trợ và phục hồi |
| Release manager | Tổng hợp readiness và điều phối go/no-go |
| Steering committee/sponsor | Quyết định chấp nhận residual risk theo thẩm quyền |

Người xây dựng hoặc sửa cấu hình không nên là người duy nhất ký xác nhận kết quả UAT. Các luồng tài chính, payment, phân quyền và kiểm soát nội bộ cần người nghiệp vụ/kiểm soát độc lập xác nhận.

### 20.2. Điều kiện UAT sign-off

Một process owner chỉ nên sign-off khi:

- Các scenario trong phạm vi đã được chạy hoặc có quyết định ngoại lệ rõ.
- Test Critical/High đạt hoặc có risk acceptance hợp lệ.
- Không còn defect làm sai dữ liệu tài chính, quyền hoặc kết quả nghiệp vụ trọng yếu chưa được xử lý.
- Các luồng happy path và ngoại lệ có rủi ro cao đã được kiểm tra.
- Evidence đủ để truy nguyên.
- Dữ liệu và số dư quan trọng đã đối chiếu.
- Người dùng có thể hoàn thành nhiệm vụ bằng role được cấp.
- Workaround, hướng dẫn và support model sẵn sàng nếu còn vấn đề.

Sign-off phải nêu rõ quy trình, pháp nhân, build, phạm vi, defect còn mở và điều kiện đi kèm. Không dùng một chữ ký chung để bao phủ các quy trình/pháp nhân chưa được kiểm thử.

### 20.3. Go, Conditional Go và No-Go

| Quyết định | Điều kiện tham khảo |
|---|---|
| **Go** | Scenario bắt buộc đạt; không còn rủi ro Critical chưa xử lý; evidence và vận hành sẵn sàng |
| **Conditional Go** | Còn vấn đề có workaround được kiểm soát; có owner, hạn xử lý, biện pháp bù và người chấp nhận residual risk |
| **No-Go** | Lỗi Critical, dữ liệu không tin cậy, payment/posting sai, self-approval, thiếu đối soát trọng yếu hoặc không có khả năng vận hành |

Conditional Go không phải cách bỏ qua lỗi. Điều kiện phải đo được, có thời hạn và có trigger quay lại No-Go nếu kiểm soát không hoạt động.

### 20.4. Các câu hỏi trước khi ký

- Có luồng nào chưa chạy vì môi trường hoặc đối tác không sẵn sàng?
- Có ngoại lệ nào bị bỏ khỏi test vì thiếu dữ liệu?
- Có defect nào được hạ severity mà chưa có bằng chứng?
- Có quyền hoặc delegation nào chỉ được kiểm tra qua UI?
- Có số dư hoặc báo cáo nào chưa reconcile?
- Có thao tác nào không thể đảo hoặc phục hồi khi phát sinh lỗi?
- Có owner và người trực cho các exception sau go-live không?

## 21. Danh mục scenario UAT liên chức năng

Bảng dưới đây hỗ trợ lập coverage tổng thể. Mỗi dự án cần chọn test case theo quy trình, pháp nhân, cấu hình và mức rủi ro thực tế.

| Nhóm | Happy path đại diện | Ngoại lệ ưu tiên cao |
|---|---|---|
| P2P | PR → PO → GR → Invoice → Payment | Tự duyệt, supplier bank change, duplicate invoice, over-receipt, payment response lost |
| O2C | Sales order → Delivery → Billing → Receipt | Credit block, vượt discount, partial delivery, duplicate billing/receipt |
| Inventory | Receipt → Putaway → Transfer → Issue | Negative stock, quality hold, batch/serial duplicate, movement retry |
| R2R | Subledger → GL → Reconcile → Close | Closed period, unbalanced journal, duplicate batch, subledger/GL mismatch |
| Master data | Request → Validate → Approve → Activate | Duplicate supplier, bank detail change, global master, concurrent update |
| Security | User thực hiện đúng role | Cross-company access, self-approval, expired role, emergency/delegation |
| Integration | Gửi request và nhận business response | Timeout after commit, duplicate message, out-of-order, partial acceptance |
| Migration | Load master, balances và open items | Duplicate rerun, rejected records, imbalance, missing reference |
| Intercompany | Hai pháp nhân ghi nhận giao dịch đối ứng | One-sided posting, wrong partner, currency/period mismatch |
| Reporting | Báo cáo theo company code/kỳ | Missing entity, wrong exchange rate, stale data, unauthorized drill-down |
| Period-end | Reconcile và close kỳ | Pending batch, job rerun, thiếu exchange rate, reopen period |

### 21.1. Coverage matrix

Để tránh bỏ sót, kiểm tra coverage theo các chiều:

- Quy trình nghiệp vụ.
- Pháp nhân/company code.
- Persona và role.
- Positive/negative/boundary/recovery.
- Master data và trạng thái chứng từ.
- Tích hợp và hệ thống phụ thuộc.
- Kỳ kế toán, currency và timezone.
- Severity và kiểm soát liên quan.

Một test case có thể bao phủ nhiều chiều, nhưng báo cáo cần cho thấy rõ chiều nào đã kiểm tra và chiều nào chưa có bằng chứng.

## 22. Bài tập vận dụng: UAT cho một kỳ mua hàng và thanh toán

### 22.1. Dữ kiện

Một công ty LE01 triển khai ERP mới. Nhà cung cấp S-100 có payment term 30 ngày và một tài khoản ngân hàng đã xác minh. PO-450 có 10 chiếc vật tư M-100, đơn giá 500.000 VND/chiếc. Người nhận hàng ghi nhận GR-450 là 8 chiếc. Nhà cung cấp gửi invoice INV-450 cho 10 chiếc, tổng 5.000.000 VND. Policy yêu cầu three-way match; invoice chỉ được thanh toán phần đã nhận, phần chênh lệch vượt tolerance phải block. Người nhập invoice không được tự giải phóng payment.

Trong cùng vòng UAT, có các thay đổi:

- Supplier gửi lại INV-450 lần thứ hai với cùng supplier và invoice number.
- Master data steward nhận yêu cầu đổi bank detail S-100 nhưng chưa được phê duyệt.
- Payment interface bị timeout sau khi ngân hàng mô phỏng đã nhận lệnh.
- Một user có quyền AP processor thử truy cập company code LE02.

### 22.2. Yêu cầu thực hiện

1. Viết happy path P2P từ PO-450 đến payment cho phần hàng đã nhận.
2. Xác định precondition, persona, dữ liệu và expected result cho từng bước.
3. Thiết kế test cho GR thiếu 2 chiếc và invoice đủ 10 chiếc.
4. Kiểm tra duplicate invoice INV-450.
5. Kiểm tra bank detail chưa được duyệt có được dùng trong payment proposal không.
6. Kiểm tra AP processor có thể tự release payment không.
7. Xử lý timeout sau khi payment interface đã nhận lệnh.
8. Kiểm tra user LE01 truy cập LE02.
9. Liệt kê evidence cần lưu và các đối chiếu downstream.
10. Đề xuất điều kiện UAT sign-off và quyết định Go/No-Go nếu payment status còn UNKNOWN.

### 22.3. Gợi ý tự đối chiếu

- PO-450 có giá trị 5.000.000 VND. GR-450 ghi nhận 8 chiếc, tương ứng 4.000.000 VND. Hai chiếc chưa nhận có giá trị 1.000.000 VND.
- Theo policy đã nêu, phần invoice tương ứng 2 chiếc chưa nhận phải được block/đưa vào exception. Phần 8 chiếc đã nhận chỉ được xử lý thanh toán nếu mọi điều kiện khác đạt; không tự động thanh toán toàn bộ invoice.
- INV-450 gửi lần hai phải bị phát hiện duplicate; không tạo AP liability hoặc payment lần hai.
- Bank detail chưa được phê duyệt không được dùng cho payment proposal/release. Cần lưu trạng thái thay đổi và người phê duyệt.
- AP processor không được tự release payment; workflow cần approver khác person ID.
- Sau timeout, query trạng thái ở payment gateway/ngân hàng mô phỏng theo reference. Nếu đã nhận lệnh, trả kết quả cũ; không gửi lệnh mới cho đến khi xác định trạng thái.
- User LE01 bị từ chối truy cập LE02 nếu không được cấp scope. Kiểm tra backend/API và audit log, không chỉ menu.
- Evidence gồm PO approval, GR quantity, invoice matching result, duplicate warning, bank change audit, payment approval, interface reference/status và access denial log.
- Nếu payment còn UNKNOWN, không ký Pass cho test payment. Giữ defect/exception mở, giao owner và query/reconcile. Nếu đây là luồng Critical không thể chứng minh trạng thái, không Go cho phạm vi thanh toán liên quan.

## 23. Checklist trước khi kết thúc UAT

- [ ] Phạm vi quy trình, pháp nhân và release đã được phê duyệt.
- [ ] Scenario bao phủ happy path và ngoại lệ rủi ro cao.
- [ ] Precondition, test data, persona và expected result đầy đủ.
- [ ] Môi trường, build, configuration và interface version được ghi nhận.
- [ ] User/role/scope đúng; có negative authorization test.
- [ ] P2P đã kiểm tra duplicate invoice, three-way match và payment control.
- [ ] O2C đã kiểm tra credit block, billing, receipt và clearing.
- [ ] Inventory đã kiểm tra UOM, batch/serial, negative stock và movement retry.
- [ ] Finance đã kiểm tra kỳ, journal, subledger/GL và reconciliation.
- [ ] Master data đã kiểm tra duplicate, bank detail và maker-checker.
- [ ] Integration đã kiểm tra timeout, duplicate, partial và business response.
- [ ] Migration đã kiểm tra control totals, rejected records và open items.
- [ ] Intercompany đã kiểm tra hai phía và unmatched item.
- [ ] Period-end đã kiểm tra thứ tự job, restart và close control.
- [ ] Báo cáo đã được đối chiếu với chứng từ nguồn.
- [ ] Defect có owner, severity, evidence và kế hoạch retest.
- [ ] Blocked/Not Run không bị tính thành Pass.
- [ ] Critical/High issue có quyết định rõ ràng và người chấp nhận rủi ro.
- [ ] Evidence đủ để truy nguyên theo test run, build, user và document ID.
- [ ] Process owner, Data Owner, Security và Finance đã sign-off phần liên quan.
- [ ] Support, monitoring, escalation và runbook sẵn sàng cho go-live.

## 24. Ghi nhớ

UAT phải chứng minh người dùng có thể hoàn thành quy trình ERP bằng dữ liệu và quyền phù hợp, đồng thời hệ thống phát hiện và xử lý an toàn các ngoại lệ. Happy path xác nhận quy trình cơ bản; ngoại lệ rủi ro cao kiểm tra các điểm có thể gây thanh toán sai, ghi sổ sai, mất/trùng dữ liệu, vượt quyền hoặc gián đoạn vận hành.

Thiết kế UAT theo quy trình đầu-cuối, pháp nhân, persona và rủi ro. Mỗi test case cần precondition, dữ liệu, steps, expected result và evidence. Kết quả phải được đối chiếu giữa các chứng từ, module và hệ thống liên quan. Defect, Blocked và residual risk cần owner, thời hạn và quyết định rõ. Chỉ ký nghiệm thu khi các scenario trọng yếu có bằng chứng đạt, ngoại lệ còn lại được kiểm soát và người có thẩm quyền chấp nhận phạm vi thực tế. Đây là cơ sở để chuyển từ cấu hình và kiểm thử sang vận hành ERP có kiểm soát.
