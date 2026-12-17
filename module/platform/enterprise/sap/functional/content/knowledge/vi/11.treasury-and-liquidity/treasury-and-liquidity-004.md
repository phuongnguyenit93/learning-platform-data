# Phân loại dòng tiền theo nguồn, mức độ chắc chắn và khoản mục thanh khoản

## 1. Mục tiêu: biết dòng tiền đến từ đâu, đang ở giai đoạn nào và dùng cho việc gì

Một dòng chi 120 triệu có thể xuất hiện từ đơn mua hàng, hóa đơn phải trả, chứng từ thanh toán hoặc sao kê ngân hàng. Các dòng đó có thể liên quan cùng một nghĩa vụ, nhưng có nguồn, trạng thái và ý nghĩa báo cáo khác nhau.

Phân loại dòng tiền trong SAP cần trả lời ba câu hỏi độc lập:

- **Nguồn:** ứng dụng và chứng từ nào tạo thông tin dòng tiền?
- **Mức độ chắc chắn:** hệ thống đang biểu diễn kỳ vọng hoặc giai đoạn xử lý nào của dòng tiền?
- **Khoản mục thanh khoản:** dòng tiền phục vụ mục đích nghiệp vụ gì, như thu khách hàng, trả nguyên vật liệu, chi đầu tư hoặc nhận khoản vay?

Một khoản có nguồn FI không mặc nhiên là tiền đã ra ngân hàng. Một khoản có certainty level ACTUAL không tự nói đó là chi vận hành hay chi đầu tư. Một liquidity item đúng không chứng minh ngày dự kiến hoặc trạng thái thanh toán cũng đúng.

Trong vai trò SAP Functional, bạn cần đọc các thuộc tính cùng nhau, kiểm cách suy ra từ chứng từ nguồn và chứng minh tổng báo cáo không bị đếm đôi. Bài tập trung Cash and Liquidity Management trên SAP S/4HANA cùng liên kết FI, MM, SD, TRM và dữ liệu nhập tay được hỗ trợ.

Các mã liquidity item và các nhóm báo cáo trong ví dụ đều là giả định của doanh nghiệp học tập. Chúng không phải bộ mã SAP bắt buộc, cũng không thay thế quy tắc lập báo cáo lưu chuyển tiền tệ theo một chuẩn mực cụ thể.

### Phạm vi phiên bản

One Exposure from Operations và các app Fiori là trọng tâm của bài. Hệ thống SAP ERP dùng Classic Cash Management có khái niệm tương ứng về planning level/group, nhưng không được giả định có cùng cấu trúc tích hợp, certainty codes hoặc màn hình.

Tên nguồn, khả năng của memo records, cash flow reconciliation và liquidity item derivation thay đổi theo edition, release, scope và cấu hình. Khi tài liệu viện dẫn Public Edition 2608 hoặc on-premise 2025, cần kiểm đúng release thực tế trước khi dùng bước kỹ thuật.

## 2. Một dòng tiền cần nhiều chiều phân loại

Hãy coi mỗi cash flow item là một bản ghi có số tiền, ngày và các thuộc tính bổ sung. Ba chiều chính của bài không thay thế nhau.

| Chiều | Câu hỏi | Ví dụ | Điều không thể suy riêng từ chiều đó |
|---|---|---|---|
| Source application | Dữ liệu do ứng dụng nào cung cấp? | MM, Financial Operations, TRM, bank statements | Dòng đó chắc chắn thu/chi đúng ngày |
| Source document/reference | Dòng này đến từ giao dịch cụ thể nào? | PO item, accounting document, treasury transaction | Mọi bản ghi cùng số tiền đều là cùng nghĩa vụ |
| Certainty level | Dòng được tạo theo loại nguồn/giai đoạn nào? | PAY_N, REC_N, SI_CIT, ACTUAL | Một xác suất phần trăm cố định |
| Liquidity item | Nguồn hoặc mục đích sử dụng tiền về nghiệp vụ | Thu bán hàng, trả vật liệu, nhận vay | Trạng thái đã thanh toán |
| Planning level | Loại thông tin/giao dịch phục vụ phân tích cash management | Bank posting, clearing, thông tin logistics | Toàn bộ mục đích kinh tế của khoản tiền |
| Planning group | Nhóm đối tác có đặc tính được quản lý chung | Khách hàng nội địa, supplier đặc thù | Một tài khoản ngân hàng cụ thể |
| Bank account | Tiền đi/đến tài khoản nào hoặc được dự kiến gán cho đâu? | House bank account A | Bản chất thu vận hành hay nhận khoản vay |
| Date và currency | Khi nào, bằng loại tiền nào? | Value/expected date, VND | Mức chắc chắn hoặc mục đích thanh khoản |

Ví dụ: một hóa đơn mua máy có source Financial Operations, certainty Regular Payable, liquidity item “Chi mua thiết bị” và ngày trả dự kiến 20/10. Đổi liquidity item thành “Chi vật liệu” không thay đổi nghĩa vụ kế toán nhưng sẽ làm sai phân tích dòng tiền theo mục đích.

Ngược lại, đổi cách nhóm khách hàng trong planning group không tự biến khoản phải thu thành actual cash. Phải kiểm đúng cơ chế hình thành từng thuộc tính.

## 3. Phân loại theo nguồn: bắt đầu từ chứng từ gốc

### 3.1. One Exposure và ứng dụng nguồn

One Exposure from Operations tập hợp dữ liệu liên quan cash/liquidity từ các nguồn được tích hợp. SAP mô tả certainty level được chương trình gán dựa trên source application và quy trình tạo dòng tiền trong [One Exposure from Operations, on-premise 2025 FPS01](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/abd32554225fea6fe10000000a423f68.html).

Có chứng từ trong nghiệp vụ không đồng nghĩa cash management đã nhận được flow. Nguồn phải được hỗ trợ, kích hoạt và xử lý thành công trong phạm vi company code, ngày và cấu hình liên quan.

Phân biệt **source application group** với **source application**. Nhóm nguồn có thể là đơn vị kích hoạt trừu tượng; nó không nhất thiết là giá trị source hiển thị trên từng flow. SAP giải thích trong [Source Application Group and Source Application](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/8d827949574b4b04896e2b809aa88c7c.html).

Chẳng hạn, Accounting và Financial Operations không nên được coi là hai tập giao dịch độc lập rồi cộng trùng nếu một bên là nhóm còn bên kia là nguồn thành viên.

### 3.2. Các nguồn nghiệp vụ thường gặp

| Nguồn nghiệp vụ | Thông tin có thể đóng góp | Cần kiểm gì trước khi dùng? |
|---|---|---|
| FI — Financial Operations | Khoản phải thu/phải trả, thanh toán đang chuyển, actual liên quan chứng từ kế toán | Dòng nguồn, loại tài khoản, clearing và cách tạo flow |
| MM | Dự kiến chi từ yêu cầu/đơn mua hàng hoặc lịch mua sắm được hỗ trợ | Phần chưa được invoicing thay thế, số lượng/giá và ngày kỳ vọng |
| SD | Dự kiến thu từ đơn bán hàng/lịch giao dịch được hỗ trợ | Phần chưa billing và sự liên kết với FI sau billing |
| Bank statements | Dòng ngân hàng theo thông tin nhận và mô hình tích hợp | Import, trạng thái xử lý, bank reference và tránh trùng với FI actual |
| TRM | Dòng gốc, lãi, phí và dòng hợp đồng tài chính được tích hợp | Loại sản phẩm, kỳ hạn, optional/deterministic và currency |
| Memo records | Dòng actual hoặc forecast bổ sung chưa được nguồn khác cung cấp | Category/type, ngày, hiệu lực, reference và nguy cơ trùng |
| Hệ thống từ xa | Dòng được gửi qua cơ chế tích hợp | Origin system, mapping, thời điểm nhận và khóa phân biệt |

Các tên này là nhóm giải thích nghiệp vụ. Khi kiểm thật, ghi technical source key hiển thị trên item. Ví dụ Financial Operations có thể mang khóa BSEGV, Materials Management là MM; không dùng nhãn tự đặt trong bảng Excel thay cho giá trị nguồn thực tế khi điều tra.

Một dòng ngân hàng sau khi sao kê đã được xử lý có thể được biểu diễn actual qua bank ledger document thay vì giữ nguyên cách người dùng kỳ vọng ở nguồn bank statement. Vì vậy, phải lần theo chứng từ và trạng thái, không chỉ lọc một tên nguồn rồi kết luận mất dòng tiền. SAP nêu đường truy này trong [KBA 3215652](https://userapps.support.sap.com/sap/support/knowledge/en/3215652).

### 3.3. Nguồn không phải mục đích tiền

FI chứa cả thu khách hàng, chi nhà cung cấp, thu khoản vay và chi mua tài sản. TRM chứa nhiều loại dòng như gốc, lãi và phí. Chỉ nhóm theo ứng dụng sẽ không tạo được phân tích nguồn và sử dụng tiền có ý nghĩa kinh doanh.

Cùng một supplier có thể bán nguyên vật liệu và thiết bị đầu tư. Không gán mọi khoản trả cho supplier đó vào một liquidity item vận hành nếu chứng từ có bản chất khác nhau.

Cũng không lấy tài khoản ngân hàng chi trả làm mục đích. Một tài khoản có thể trả lương, trả vật liệu và thanh toán khoản vay; phân loại theo account chỉ trả lời nơi tiền đi ra.

### 3.4. Các thông tin truy nguyên nên giữ

Giữ company code, origin system, source application, reference chứng từ và item, ngày cash flow, amount/currency, certainty level, liquidity item và các liên kết clearing/reconciliation liên quan.

Với FI, khóa company code + fiscal year + accounting document + item là điểm bắt đầu. Với PO hoặc treasury deal, dùng khóa riêng của nguồn và liên kết sang các bước sau. Không nối hai bản ghi chỉ bằng số tiền và tên đối tác.

Nếu cùng số PO có nhiều item hoặc nhiều đợt hóa đơn, cần mức chi tiết đủ để biết phần nào đã thay thế và phần nào còn dự báo. Một mã PO đứng riêng không đủ để loại toàn bộ forecast khi mới invoicing một phần.

## 4. Mức độ chắc chắn: đọc theo ngữ nghĩa SAP, không tự gán xác suất

### 4.1. Certainty level phản ánh nguồn và giai đoạn

“Chắc chắn” trong ngữ cảnh này không phải một thang điểm mà bạn có thể tự xếp mọi mã từ thấp đến cao rồi nhân một tỷ lệ cố định. Nó giúp phân biệt loại dòng và quy trình đã tạo dòng đó.

Một hóa đơn đã ghi sổ tạo nghĩa vụ/phải thu rõ hơn đơn đặt hàng, nhưng ngày thu tiền vẫn có thể thay đổi. Một lệnh thanh toán đang chuyển có thể bị từ chối. Actual đã được ghi nhận cho một thời điểm vẫn có thể có dòng hoàn trả ở thời điểm sau.

Do đó, cần giữ riêng:

- Certainty level do hệ thống hình thành.
- Trạng thái nghiệp vụ như payment block, approval, bank response hoặc clearing.
- Giả định quản trị về ngày và xác suất thu/chi nếu doanh nghiệp có mô hình như vậy.

Không sửa certainty thành ACTUAL chỉ vì người dùng rất tin rằng khách hàng sẽ trả tuần sau.

### 4.2. Một số mã thường dùng và giới hạn cách hiểu

| Mã minh họa | Ý nghĩa thường gặp | Cách dùng khi kiểm |
|---|---|---|
| REC_N | Regular Receivable | Khoản phải thu thường; chưa tự chứng minh ngân hàng đã nhận tiền |
| PAY_N | Regular Payable | Khoản phải trả thường; chưa tự chứng minh đã gửi/đã thực hiện lệnh |
| SI_CIT | Self-Initiated Cash in Transit | Dòng thanh toán do doanh nghiệp khởi tạo đang ở giai đoạn chuyển tiếp |
| ACTUAL | Actual Cash Flow | Dòng thực tế theo cơ chế nguồn đã tích hợp; vẫn cần nguồn/chứng từ cụ thể |
| MEMO | Memo Record trong các trường hợp tương ứng | Kiểm category/type và quan hệ với nguồn khác |
| TRM_D | Financial Instrument | Dòng từ công cụ tài chính không thuộc phần optional theo quy tắc nguồn |
| TRM_O | Optional Financial Instrument | Dòng tùy chọn; không gộp mặc định vào mọi kịch bản cơ sở |

Danh sách không bao quát mọi certainty level hoặc mọi loại memo records. Phải xem tên và giá trị thực tế của hệ thống, nhất là khi dùng Memo Records 2.0 và các category mới.

SAP nêu REC_N, PAY_N và SI_CIT là các loại forecasted accounting flows trong phạm vi cash flow reconciliation tại [Cash Flows Reconciliation, Best Practices J78](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-gb/cash-flows-reconciliation). Điều này giúp tránh hiểu SI_CIT là xác nhận tiền đã ghi Nợ ngân hàng trong mọi trường hợp.

Đối với TRM, SAP mô tả TRM_O cho dòng dự báo từ option và TRM_D cho các công cụ còn lại theo phạm vi tích hợp; sau khi exercise, dòng liên quan có thể chuyển cách biểu diễn. Xem [Treasury and Risk Management in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/848f8ce21bcd4f67bce77494799e2257/eb383c57e236d820e10000000a44147b.html?locale=de-DEversion%3D1709+000).

### 4.3. Certainty không thay cho xác nhận ngân hàng

Một payment document đã posted và hóa đơn đã clearing có thể vẫn đang chờ duyệt hoặc chưa có phản hồi ngân hàng. Khi kiểm một SI_CIT, phải mở batch/payment status và bank reference nếu có; không kết luận hoàn tất từ certainty level.

Tương tự, một actual flow không tự là bằng chứng tiền hoàn toàn khả dụng để chi. Cần bank balance, value date và các điều kiện khả dụng nếu câu hỏi liên quan sử dụng tiền ngay.

### 4.4. Dự báo có trọng số là mô hình riêng

Nếu doanh nghiệp có mô hình quản trị giả định thu 80% của một tập khoản phải thu, kết quả trọng số phải được gắn nhãn là kịch bản. Không biến 80% thành ý nghĩa chính thức của REC_N.

Ví dụ độc lập: khoản phải thu 100, giả định kịch bản thu 80, thì giá trị nguồn vẫn là 100. Dòng chênh 20 không phải khoản đã được xóa nợ trên FI và không tạo journal entry chỉ vì mô hình dự báo dùng 80.

Khi so forecast với actual, phải biết đang so giá trị gốc hay giá trị kịch bản có trọng số. Nếu không, mức độ chính xác dự báo sẽ bị tính trên hai cơ sở khác nhau.

## 5. Planning level, planning group và flow type hỗ trợ phân tích

Planning level mô tả loại thông tin/giao dịch như bank posting hoặc clearing; planning group phân nhóm khách hàng/nhà cung cấp theo đặc tính được doanh nghiệp quản lý. SAP mô tả hai thuộc tính trong [Planning Levels and Planning Groups, on-premise 2025 FPS02](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/ad33aa6f8c724653bd23cf4e65869dc9.html?locale=en-US).

Không dùng planning group làm liquidity item. Nhóm “supplier nước ngoài” có thể có cả trả vật liệu, mua máy và phí dịch vụ. Nhóm đối tác và mục đích chi là hai chiều bổ sung.

Flow type cung cấp ngữ nghĩa về loại dòng/giai đoạn cho quá trình tạo cash flow. Nó cũng không phải liquidity item. Không tự đặt một flow type có tên “CAPEX” rồi coi mọi thuộc tính còn lại đã được suy ra đúng.

Khi báo cáo khác kỳ vọng, xem tổ hợp các thuộc tính và quy tắc tạo chúng. Thay một mã để đưa dòng vào báo cáo có thể che nguyên nhân sai phân loại ở nguồn.

## 6. Liquidity item: phân loại mục đích và nguồn sử dụng tiền

### 6.1. Thiết kế mục đích trước khi đặt mã

Liquidity item giúp tổ chức các dòng tiền theo ý nghĩa kinh doanh. Một cấu trúc có thể phân biệt thu bán hàng, chi nguyên vật liệu, tiền lương, mua thiết bị, nhận vay, trả gốc vay và lãi/phí.

Không có một mã liquidity item duy nhất đúng cho mọi doanh nghiệp. Trước khi cấu hình, cần thống nhất định nghĩa, ranh giới, căn cứ nhận diện và cách xử lý ngoại lệ.

Ví dụ cấu trúc học tập:

| Mã minh họa | Tên khoản mục | Quy tắc nghiệp vụ trong ví dụ |
|---|---|---|
| LI_CUST | Thu khách hàng | Thu liên quan hoạt động bán hàng thông thường |
| LI_MAT | Trả nguyên vật liệu | Chi mua vật liệu cho hoạt động |
| LI_UTIL | Chi điện/nước/dịch vụ hạ tầng | Chi phí vận hành thuộc định nghĩa này |
| LI_PAY | Chi lương | Chi lương theo hồ sơ payroll/dự báo tương ứng |
| LI_CAPEX | Chi mua tài sản | Dòng chi đầu tư được xác định từ nghiệp vụ |
| LI_LOAN_IN | Nhận gốc vay | Tiền vay nhận về, tách khỏi doanh thu |
| LI_LOAN_OUT | Trả gốc vay | Tiền trả gốc, tách khỏi lãi |
| LI_INT | Chi lãi | Lãi trả theo hợp đồng, không gộp gốc |
| LI_FEE | Phí ngân hàng | Dòng phí đã xác minh |
| LI_INTERNAL | Chuyển nội bộ | Hai phía chuyển tiền trong phạm vi được xác định |
| LI_UNCLASS | Chưa phân loại | Nhóm ngoại lệ có người xử lý, không coi là kết luận cuối |

Các mã LI_ ở đây là quy ước bài tập. Một số doanh nghiệp cần chia tiếp theo loại hoạt động hoặc đối tượng. Không tạo thêm cấp chi tiết nếu không có nguồn dữ liệu để phân biệt ổn định.

### 6.2. Liquidity item không phải G/L account

Một tài khoản phải trả có thể tổng hợp hóa đơn mua nhiều loại hàng/dịch vụ. Một tài khoản ngân hàng có thể nhận tiền bán hàng, khoản vay hoặc hoàn thuế. Vì vậy, gán theo tài khoản phải trả hoặc ngân hàng chung có thể chưa đủ để xác định mục đích.

Ngược lại, một liquidity item có thể tổng hợp các khoản đến từ nhiều G/L accounts. Đây là góc nhìn thanh khoản, không phải bản sao của chart of accounts.

Ví dụ, chi mua thiết bị và chi mua vật liệu có thể đều có dòng Có supplier trên cùng reconciliation account. Cần dữ liệu invoice/PO/account assignment hoặc căn cứ nghiệp vụ phù hợp để tách hai mục đích.

Không dùng tên supplier làm điều kiện duy nhất nếu supplier cung cấp cả thiết bị và dịch vụ bảo trì. Khi chưa đủ dữ kiện, giữ ngoại lệ để điều tra thay vì chọn một mục đích có vẻ gần đúng.

### 6.3. Tách gốc, lãi, phí và thuế theo cơ sở được phê duyệt

Một khoản chuyển ngân hàng gộp 105 có thể gồm gốc vay 100 và lãi 5. Nếu chỉ nhìn số dòng sao kê, người dùng dễ gán toàn bộ vào một item “trả ngân hàng”.

Cần nối với treasury transaction hoặc chứng từ nguồn và giữ tổng phân bổ:

~~~
105 tiền chi = 100 trả gốc + 5 trả lãi
~~~

Việc tách mục đích không tạo thêm tiền chi. Nếu nguồn chi tiết có thuế hoặc khoản khấu trừ, phải xác định quy tắc trình bày dòng tiền tương ứng; không cộng số trước thuế và số chuyển ngân hàng như hai dòng chi độc lập.

Bài không quy định lãi, cổ tức hoặc thuế luôn thuộc một nhóm báo cáo chuẩn mực nào. Phân loại hoạt động vận hành/đầu tư/tài trợ trong các ca số là giả định quản trị đã nêu, cần đối chiếu chính sách khi áp dụng thực tế.

### 6.4. Một dòng có thể cần được chia theo nhiều mục đích

Giả sử một payment 90 thanh toán hai hóa đơn, trong đó 60 mua vật liệu và 30 mua thiết bị. Phân tích mục đích có thể cần 60 ở LI_MAT và 30 ở LI_CAPEX, dù giao dịch ngân hàng chỉ có một dòng.

Tổng sau phân tích phải giữ 90; không gắn nguyên 90 cho cả hai item. Khả năng tách tự động phụ thuộc đường truy clearing, dữ liệu nguồn và cơ chế derivation thực tế. Không mặc định hệ thống luôn truy ngược đủ mọi mức trong mọi trường hợp.

Khi chưa tách được, hồ sơ cần ghi rõ dòng gộp nào thiếu căn cứ. Không làm báo cáo cân bằng bằng cách phân bổ 50/50 mà không có quy tắc phù hợp.

## 7. Suy liquidity item: kiểm đúng origin và đường xử lý

### 7.1. “Origin” của query khác source application của flow

Trong cấu hình derivation, origin cho biết loại ngữ cảnh/dữ liệu mà quy tắc sử dụng. Nó không phải tên ứng dụng nguồn trên từng cash flow item và cũng không phải tên khoản mục nghiệp vụ.

Ví dụ, cùng một source Financial Operations có thể liên quan quy tắc từ invoice hoặc clearing. Không đặt technical source bằng một chữ origin rồi coi đó là ánh xạ đầy đủ.

Tài liệu [Define Queries for Liquidity Item Derivation, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/520074a30d3541b98dc5264197be41e7.html?locale=fr-FRversion%3D2208.503) liệt kê các origin B từ thông tin text sao kê, C từ clearing, D từ invoice, U từ TRM và X từ One Exposure. Khi dùng Cash Register, cần kiểm thêm Query Context theo hướng dẫn của release.

Không áp nguyên một hướng dẫn cũ về query origin/context vào hệ thống đã đổi cơ chế xử lý. Người Functional cần xác định đường derivation được dùng cho đúng nguồn trước khi sửa rule.

### 7.2. Chuỗi kiểm tra quy tắc

Một quy tắc có nội dung đúng nhưng không được gán vào query sequence/company code phù hợp vẫn có thể không được dùng. Một rule quá rộng cũng có thể che rule cụ thể theo cách xử lý sequence của hệ thống.

Trình tự kiểm:

1. Xác định flow và chứng từ nguồn cần phân loại.
2. Xác định cơ chế/origin và context đang áp dụng.
3. Kiểm trường dữ liệu cần dùng có thực sự có trong ngữ cảnh đó không.
4. Kiểm điều kiện query, sequence, assignment và hiệu lực.
5. Kiểm fallback/default hoặc enhancement nếu có.
6. Xem kết quả thực tế trên item và các bước cập nhật dữ liệu liên quan.

Không khẳng định chỉ cần thêm một G/L account vào rule là mọi actual/forecast của mọi nguồn đều được cập nhật giống nhau.

### 7.3. Ví dụ ưu tiên nghiệp vụ có thể kiểm chứng

Một thiết kế minh họa cho invoice:

| Điều kiện có đủ dữ kiện | Kết quả dự kiến | Điều cần kiểm |
|---|---|---|
| Liên quan chi đầu tư đã xác nhận | LI_CAPEX | Dữ liệu account assignment/chứng từ gốc |
| Là điện/nước theo tiêu chí đã phê duyệt | LI_UTIL | Trường nguồn đủ phân biệt |
| Mua vật liệu thông thường | LI_MAT | Tránh gom cả mua thiết bị |
| Chưa đủ căn cứ | LI_UNCLASS hoặc ngoại lệ được hỗ trợ | Có người và thời hạn điều tra |

Đây là bảng đặc tả nghiệp vụ, không phải cú pháp query chuẩn để nhập trực tiếp. Phải chuyển nó sang trường, origin và điều kiện được hệ thống hỗ trợ.

Khi kiểm, cần cả ca đúng và ca gần giống nhưng phải rơi vào item khác. Chỉ kiểm một invoice mua máy được gán LI_CAPEX chưa đủ để chứng minh rule không vô tình gán cả hóa đơn bảo trì vào LI_CAPEX.

### 7.4. Dữ liệu cũ không tự thay đổi vì vừa sửa rule

Thay đổi cấu hình có thể ảnh hưởng nghiệp vụ mới nhưng dữ liệu đã tạo trước đó còn cần cơ chế cập nhật/rebuild phù hợp. Trước khi chạy, cần biết đối tượng nào sai, phạm vi nào bị ảnh hưởng và kết quả mong đợi.

Không chạy lại toàn bộ dữ liệu như bước đầu tiên cho mọi lỗi. Nếu nguyên nhân là thiếu field ở nguồn hoặc query không được gán đúng, rebuild với cùng điều kiện sai có thể tạo lại cùng kết quả.

Không sửa trực tiếp bảng dữ liệu hoặc xóa cash flows để chữa phân loại. Giữ dấu vết nguồn, rule trước/sau và số tổng để kiểm ảnh hưởng.

## 8. Liquidity item hierarchy và tính nhất quán của báo cáo

Một hierarchy gom các item thành nhóm và cấp tổng. Nó thay đổi cách trình bày, không tự thay đổi bản chất nguồn hoặc trạng thái giao dịch.

[Manage Liquidity Item Hierarchies, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/e8153e9f3c044856a1f990a550afa050.html) hỗ trợ hierarchy và validity timeframes, draft/active. Vì vậy, phải kiểm đúng hierarchy ID, thời gian hiệu lực và trạng thái sử dụng.

Ví dụ hierarchy quản trị của bài:

~~~
Dòng tiền
  Vận hành
    Thu khách hàng
    Trả vật liệu
    Chi tiện ích
    Chi lương
    Chi lãi theo chính sách ca học
    Phí ngân hàng
  Đầu tư
    Chi mua tài sản
  Tài trợ
    Nhận gốc vay
    Trả gốc vay
  Chuyển nội bộ
  Chưa phân loại
~~~

Không cộng một dòng tổng cha với các dòng con một lần nữa. Khi xuất dữ liệu từ báo cáo, kiểm có subtotal/total lẫn trong file không.

Một item chưa được gắn đúng hierarchy có thể không xuất hiện trong một nhánh kỳ vọng dù vẫn tồn tại trên flow. Cần phân biệt lỗi suy item với lỗi trình bày hierarchy.

Với trường hợp cần điều chuyển phân loại đã có, hệ thống có thể hỗ trợ liquidity item transfer theo phạm vi triển khai. SAP mô tả việc tạo các dòng chuyển có tổng bằng 0 và giữ dấu vết chuyển mục trong [Manage Liquidity Item Transfer, S/4HANA 2023](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/4c62e3d1af0348ce8af229bfd4f6e279-310.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Điều chuyển liquidity item không phải chuyển tiền giữa ngân hàng và không tự là bút toán sửa G/L. Khi phân tích gross inflow/outflow, phải nhận diện các dòng phân loại lại này để không gọi chúng là tiền mới thu/chi bên ngoài.

## 9. Vòng đời dòng tiền và cách tránh đếm đôi

### 9.1. Chọn biểu hiện còn hiệu lực của từng phần nghĩa vụ

Luồng mua sắm minh họa:

~~~
PO chưa hóa đơn
  → Invoice phải trả
  → Payment/cash in transit
  → Dòng ngân hàng/actual đã xác nhận
~~~

Các mũi tên thể hiện quan hệ kế tiếp, không có nghĩa luôn có bốn dòng cùng tồn tại cần cộng. Cách hệ thống giảm, thay thế hoặc phân loại lại phụ thuộc nguồn và quy trình.

SAP mô tả dự báo từ MM được điều chỉnh bởi invoicing và follow-up processes trong [Materials Management in One Exposure from Operations, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/27fbca0f32da40d39bb66ef161008d27.html).

Khi PO 200 đã hóa đơn và trả 120, phần còn chưa hóa đơn 80 có thể vẫn là forecast hợp lệ. Không loại toàn bộ PO 200 chỉ vì tìm thấy một invoice 120. Ngược lại, không giữ cả PO 200 và invoice/payment 120 như các khoản chi cộng thêm.

### 9.2. Memo cần quy tắc hết hiệu lực hoặc đối chiếu

Memo có thể bổ sung dự báo lương trước khi nguồn khác cung cấp dữ liệu. Khi nguồn chính thức đến, cần xử lý quan hệ giữa chúng để không tính hai lần.

SAP nêu Memo Records 2.0 có thể tạo actual/forecast chưa được hệ thống sinh và có category Residual Forecast phục vụ reconciliation trong [Memo Record 2.0, Best Practices 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-cash-operations-bfb-pl/memo-record-2-0?locale=en-US&state=PRODUCTION&version=2608).

Không nói mọi memo đều ít chắc chắn hoặc đều là MEMO theo một quy tắc duy nhất. Cần đọc record category/type, source và certainty thực tế. Một memo xác nhận bổ sung và một planned item sơ bộ có ý nghĩa khác nhau.

Không xóa mọi memo có cùng số tiền với một invoice. Trước hết xác định cùng nghĩa vụ, cùng phạm vi và có cùng ngày/đối tượng không; hai khoản riêng biệt có thể tình cờ bằng nhau.

### 9.3. Cash flow reconciliation và accounting clearing khác nhau

Accounting clearing xử lý các khoản mục kế toán theo quy trình FI. Cash flow reconciliation nối forecast với bank statement flows để cải thiện cash position theo phạm vi được hỗ trợ.

Trong Short-Term Cash Positioning, profile có thể xét reconciliation result để loại forecasts đã được bank statement xác nhận. Xem [Reconcile Cash Flows, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/eb100328e8464540b2616356eec2f62f.html).

Một forecast không còn được đưa vào báo cáo không chứng minh invoice đã được clearing trên FI; ngược lại, invoice đã clearing không bảo đảm mọi dữ liệu forecast ở mọi nguồn/ảnh chụp đã cập nhật. Phải kiểm đúng hai cơ chế và thời điểm xử lý.

## 10. Ca số: cùng một nghĩa vụ có nhiều dấu vết

### 10.1. Dữ kiện và phạm vi báo cáo

Company code C100 phân tích ngày 01–07/12/2026, snapshot cuối 02/12. Đơn vị triệu VND; dòng thu dương, dòng chi âm. Phạm vi gồm cả hai tài khoản ngân hàng A và B thuộc cùng công ty, cùng currency. Không có thuế, tỷ giá hoặc dòng tiền khác ngoài dữ kiện.

Số dư đầu kỳ trước các dòng trong bảng là 500. Bảng dưới là hồ sơ truy nguyên gom cả lịch sử và trạng thái hiện tại để học cách loại trùng; không khẳng định tất cả các dòng lịch sử phải cùng tồn tại như dòng hiệu lực trong One Exposure.

PO nguyên vật liệu 200 có phần 120 đã invoicing, thanh toán và được sao kê xác nhận ngày 01/12; còn 80 chưa hóa đơn, dự kiến chi 06/12. Các nghĩa vụ khác độc lập.

| Mã | Nguồn/giai đoạn | Số tiền | Mục đích đúng | Tình trạng cần xét |
|---|---|---:|---|---|
| R01 | MM — phần PO 120 đã xử lý tiếp | −120 | LI_MAT | Dấu vết cũ của phần đã trả |
| R02 | FI — payable của cùng phần 120 | −120 | LI_MAT | Đã được payment thay thế theo dữ kiện |
| R03 | FI — cash in transit của phần 120 | −120 | LI_MAT | Đã được actual xác nhận, không tính thêm |
| R04 | Actual từ nghiệp vụ ngân hàng đã xác nhận | −120 | LI_MAT | Dòng hiệu lực ngày 01/12 |
| R05 | MM — phần PO còn chưa hóa đơn | −80 | LI_MAT | Forecast riêng còn hiệu lực |
| R06 | FI — hóa đơn tiện ích còn mở | −30 | LI_UTIL | PAY_N, dự kiến chi 04/12 |
| R07 | FI — khoản phải thu bán hàng | +180 | LI_CUST | REC_N, dự kiến thu 05/12 |
| R08 | General memo dự báo lương | −70 | LI_PAY | Forecast còn hiệu lực, chưa có nguồn khác |
| R09 | TRM — nhận khoản vay theo hợp đồng | +200 | LI_LOAN_IN | TRM_D, dự kiến 03/12 |
| R10 | TRM — trả lãi của hợp đồng | −8 | LI_INT | TRM_D, dự kiến 07/12 |
| R11 | Actual phí ngân hàng | −2 | LI_FEE | Dòng hiệu lực ngày 01/12 |
| R12 | Actual chuyển từ A sang B — phía A | −50 | LI_INTERNAL | Cùng phạm vi, không phí/chênh lệch |
| R13 | Actual chuyển từ A sang B — phía B | +50 | LI_INTERNAL | Cùng ngày với R12 |
| R14 | TRM — dòng tùy chọn | +60 | Khoản tài trợ tùy chọn của ca học | TRM_O, chỉ xét kịch bản riêng |
| R15 | Memo cũ của chính hóa đơn tiện ích R06 | −30 | LI_UTIL | Bị trùng với R06 theo dữ kiện |

Trong ca này, các dòng actual đã có nguồn và chứng từ được xác nhận; người thực hành trên SAP vẫn phải giữ technical source key thực tế. Không gán tất cả actual vào một technical source bank statement bất kể mô hình tích hợp.

### 10.2. Chọn tập hiệu lực cho phân tích cơ sở

Giữ R04 đến R13, tổng cộng 10 dòng. Loại R01/R02/R03 vì là ba biểu hiện cũ của phần vật liệu 120 đã được R04 xác nhận. Loại R15 vì trùng nghĩa vụ tiện ích 30. R14 không bị coi là lỗi; nó được giữ riêng cho kịch bản optional.

Quy tắc không phải “luôn chọn mã certainty cao nhất”. Cần chứng minh các dòng là cùng nghĩa vụ và phần giá trị đã được thay thế. R05 −80 vẫn được giữ vì là phần chưa xử lý của PO, khác phần 120 đã trả.

### 10.3. Tổng thu, chi và dòng ròng

| Phạm vi hiệu lực cơ sở | Tổng |
|---|---:|
| Dòng vào: 180 + 200 + 50 | 430 |
| Dòng ra theo trị tuyệt đối: 120 + 80 + 30 + 70 + 8 + 2 + 50 | 360 |
| Dòng tiền ròng | +70 |

Nếu loại chuyển nội bộ để xem gross external flows, tổng thu bên ngoài là 380 và tổng chi bên ngoài là 310; dòng ròng vẫn +70. Việc triệt tiêu nội bộ không làm mất thông tin tài khoản A/B khi cần theo dõi từng bên.

Giả định báo cáo trình bày cả actual đầu kỳ phân tích và forecast còn lại:

~~~
Số dư đầu 500
  + Actual ròng ngày 01/12 (−122)
  + Forecast còn hiệu lực (+192)
  = Số dư cuối kỳ phân tích dự tính 570
~~~

570 là kết quả theo tập giả định, không phải số dư đã được ngân hàng xác nhận cho 07/12. Sau actual, số dư nền cho dự báo còn lại là 378; dùng 378 + 192 cũng ra 570.

Không dùng số dư nền 378 rồi trừ lại R04/R11 một lần nữa.

### 10.4. Phân tích theo mức độ/giai đoạn

| Nhóm dữ liệu cơ sở | Dòng thuộc nhóm | Ròng |
|---|---|---:|
| Actual đã xác nhận | R04, R11, R12, R13 | −122 |
| MM phần còn dự báo | R05 | −80 |
| FI payable thường | R06 | −30 |
| FI receivable thường | R07 | +180 |
| General memo dự báo | R08 | −70 |
| TRM_D | R09 và R10 | +192 |
| Tổng tập cơ sở | R04–R13 | +70 |
| Optional xem riêng | R14 | +60 |

Tổng forecast là −80 −30 +180 −70 +192 = +192. Việc TRM_D ở đây cũng có ròng +192 chỉ là trùng số học, không phải hai nhóm giống nhau.

Nếu thêm optional vào kịch bản đã nêu, ròng toàn kỳ thành +130 và số dư dự tính thành 630. Không tự diễn giải +60 là doanh thu hoặc tiền đã về ngân hàng.

### 10.5. Phân tích theo liquidity item

Trong ca học, chi lãi được xếp nhóm vận hành theo chính sách giả định; đây không phải quy định áp cho mọi chuẩn mực.

| Liquidity item/nhóm | Giá trị hiệu lực |
|---|---:|
| Thu khách hàng | +180 |
| Trả vật liệu, gồm đã trả 120 và phần dự báo 80 | −200 |
| Tiện ích | −30 |
| Lương | −70 |
| Lãi | −8 |
| Phí ngân hàng | −2 |
| Ròng vận hành theo giả định | −130 |
| Nhận vay — tài trợ | +200 |
| Chuyển nội bộ | 0 |
| Ròng chung | +70 |

Tổng công ty tăng 70 nhưng vận hành ròng âm 130. Nguồn vay 200 giúp tổng dương; nếu chỉ xem tổng +70, người đọc sẽ bỏ qua mục đích tạo ra tiền.

### 10.6. Vì sao cộng toàn bộ bảng lịch sử là sai?

Tổng mọi dòng trong bảng truy nguyên là:

~~~
Tập cơ sở đúng                                      +70
Cộng ba biểu hiện cũ của phần vật liệu             −360
Cộng memo tiện ích trùng                            −30
Cộng optional ngoài kịch bản cơ sở                  +60
Tổng nếu cộng tùy tiện                              −260
~~~

Từ đầu kỳ 500 sẽ ra 240 thay vì 570. Sai lệch 330 là kết quả trộn lịch sử, dòng trùng và phạm vi kịch bản, không chứng minh thiếu 330 tiền ngân hàng.

Ca số cho thấy cần kiểm quan hệ nguồn và hiệu lực trước khi tính tổng. Chỉ lọc theo một liquidity item hoặc chỉ đổi hierarchy sẽ không chữa được lỗi đếm đôi vòng đời.

## 11. Quy trình phân loại và kiểm chứng trên SAP

### Bước 1 — Viết mục tiêu báo cáo và phạm vi thời gian

Xác định cần actual-only, forecast-only hay cầu nối actual + forecast trong một kỳ. Ghi snapshot, date basis, company code, currency và tập bank accounts liên quan.

Nếu báo cáo đã có opening balance, phải biết đó là trước hay sau các actual trong khoảng phân tích. Không cộng actual đã nằm trong nền lần nữa.

Ghi rõ có xét optional flows, overdue, internal transfer và memo không. Các lựa chọn này là phạm vi báo cáo, không được thay ngầm giữa hai bản so sánh.

### Bước 2 — Chốt định nghĩa nghiệp vụ của các item

Thống nhất các khoản mục, ranh giới giữa chúng và nhóm ngoại lệ. Với các mục có thể gây tranh luận như chi đầu tư/bảo trì hoặc gốc/lãi, cần ví dụ được phê duyệt.

Một đặc tả tối thiểu cho mỗi liquidity item gồm tên, mô tả, nguồn thường gặp, tiêu chí nhận diện, các loại trừ và cách xử lý khi thiếu dữ kiện.

Không bắt đầu bằng sao chép toàn bộ G/L chart thành liquidity hierarchy mà chưa xác định người dùng cần phân tích dòng tiền thế nào.

### Bước 3 — Chọn nguồn có đủ trường để phân loại

Xem ứng dụng nguồn, chứng từ và các trường thực tế. Một trường có trên invoice không bảo đảm có sẵn trong bank statement text hoặc trong một origin query khác.

Nếu nguồn chỉ có một dòng chuyển gộp, tìm liên kết clearing/treasury hoặc chứng từ chi tiết phù hợp. Nếu không có, nêu giới hạn và đưa vào hàng đợi xử lý.

Không dùng dữ liệu dự đoán từ tên viết tắt như bằng chứng cuối nếu nghiệp vụ cần xác nhận chắc chắn.

### Bước 4 — Kiểm certainty và trạng thái nghiệp vụ

Đọc certainty level trên cash flow item, rồi đối chiếu loại chứng từ, payment/clearing/bank status tương ứng.

Tách ba kết quả: hệ thống phân loại đúng, nghiệp vụ đang chờ xử lý hoặc dữ liệu chưa được cập nhật nhất quán. Không chữa khoản chờ thanh toán bằng cách đổi nó thành actual.

Khi có dòng optional, kiểm điều kiện phát sinh và kịch bản đang xem. Không nhân mọi TRM_O với một tỷ lệ tùy ý rồi trình bày như một con số chuẩn của hệ thống.

### Bước 5 — Kiểm liquidity item derivation và hierarchy

Theo đúng source/origin/context, kiểm rule, sequence, assignment, hiệu lực và fallback. Sau đó kiểm hierarchy đang active và có hiệu lực tại ngày báo cáo.

Nếu item trên flow đã đúng nhưng báo cáo nằm sai nhóm, ưu tiên kiểm hierarchy/filter. Nếu item trên nguồn hoặc flow sai, kiểm derivation và cơ chế cập nhật trước.

Hai lỗi có thể làm báo cáo trông giống nhau nhưng cần cách xử lý khác nhau.

### Bước 6 — Kiểm vòng đời và quan hệ thay thế

Nhóm các dòng theo nghĩa vụ và phần giá trị. Với PO hoặc hợp đồng lớn, tách phần đã xử lý và phần còn lại.

Đánh dấu: còn hiệu lực; lịch sử đã được thay thế; forecast đã được actual xác nhận; hoặc dòng độc lập. Không gộp theo amount đơn thuần.

Với memo, giữ reference/đối tượng được thay thế hoặc ngày hết hiệu lực theo quy tắc áp dụng. Nếu memo vẫn hợp lệ vì nguồn chính thức chưa bao phủ cùng khoản, tiếp tục giữ nó thay vì xóa chỉ vì đã có một payment khác cùng ngày.

### Bước 7 — Drill-down và kiểm tổng có dấu

Cash Flow Analyzer hỗ trợ tổng hợp và chi tiết từ One Exposure trong phạm vi tích hợp. SAP mô tả tại [Cash Flow Analyzer, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html).

Từ một dòng tổng, mở chi tiết và kiểm số tiền, ngày, certainty, source và liquidity item. Giữ tổng thu, tổng chi và ròng; chỉ xem ròng có thể che sai dấu hoặc hai nhóm sai triệt tiêu nhau.

Dùng [Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html) để lần đến chứng từ gốc và account assignments trong phạm vi được cấp quyền. Không coi bản xuất có vài cột tổng hợp là toàn bộ bằng chứng nguồn.

### Bước 8 — Tách chênh lệch tiền khỏi chênh lệch phân loại

Nếu tổng +100 không đổi nhưng 100 bị chuyển nhầm từ khoản vay sang thu khách hàng, đây là lỗi cơ cấu mục đích. Không cần tạo thêm một dòng tiền để chữa.

Nếu tổng bị giảm thêm 100 vì giữ cả forecast và actual của cùng nghĩa vụ, đây là lỗi phạm vi/hiệu lực/đếm đôi; đổi liquidity item của một dòng không giải quyết tổng.

Nếu tổng theo currency đúng nhưng display currency khác, kiểm quy đổi. Không sửa amount tiền nguồn để làm cột quy đổi bằng nhau.

### Bước 9 — Xử lý nguyên nhân ở đúng lớp

| Lớp sai | Cách xử lý về nguyên tắc |
|---|---|
| Chứng từ nguồn sai bản chất/giá trị | Điều chỉnh theo quy trình nghiệp vụ và quyền được cấp |
| Rule derivation sai | Sửa đặc tả/cấu hình phù hợp, kiểm ảnh hưởng |
| Dữ liệu đã tạo chưa cập nhật | Dùng cơ chế cập nhật/rebuild đúng phạm vi sau khi biết nguyên nhân |
| Hierarchy hoặc filter sai | Chọn/sửa cấu trúc và phạm vi trình bày |
| Forecast đã được thay thế nhưng còn tính | Kiểm clearing/reconciliation/expiration và cập nhật tương ứng |
| Thiếu chứng cứ về mục đích | Giữ ngoại lệ, không tự ép vào một nhóm có vẻ hợp lý |

SAP ghi nhận việc xóa một số PAY_N/REC_N khỏi One Exposure có thể không giải quyết nếu trạng thái kế toán nền chưa được xử lý, vì dữ liệu có thể được tạo lại. Xem [KBA 3639886](https://userapps.support.sap.com/sap/support/knowledge/en/3639886). Đây là lý do phải chữa nguyên nhân ở nguồn, không chỉ xóa dữ liệu phân tích.

### Bước 10 — Kiểm kết quả và ghi giới hạn

Sau thay đổi, kiểm lại tập bị ảnh hưởng: tổng tiền có dấu, ngày, số dòng, nguồn, certainty và item. Với thay đổi chỉ phân loại, tổng ròng trong cùng phạm vi phải nối được trước/sau; với thay đổi nguồn/hiệu lực, phải giải thích chênh tiền.

Lưu các ngoại lệ chưa rõ, số tiền và người phụ trách. Một mục LI_UNCLASS còn 25 là thông tin cần xử lý, không phải lỗi phải che bằng một giả định.

Kết luận nên nêu phạm vi nào đã kiểm đúng và phần nào vẫn là dự báo. Không dùng tổng ròng khớp làm bằng chứng mọi liquidity item đều chính xác.

## 12. Chẩn đoán những trường hợp thường gặp

| Hiện tượng | Khả năng cần kiểm | Bằng chứng/cách kiểm | Hướng xử lý |
|---|---|---|---|
| Một nghĩa vụ xuất hiện ở PO, AP và payment | Trộn các giai đoạn hoặc cập nhật chưa đủ | Reference theo phần giá trị và hiệu lực | Giữ phần hiện hành, kiểm nguồn thay thế |
| Khoản MM forecast quá lớn sau hóa đơn một phần | Chưa giảm đúng phần invoiced hoặc phạm vi so sai | PO item, invoice, amount/date | Kiểm phần còn lại, không xóa toàn PO |
| PAY_N vẫn xuất hiện sau người dùng nói đã trả | FI clearing, flow update hoặc ảnh chụp khác thời điểm | Payment/clearing và log xử lý | Xác định đã hoàn thành ở lớp nào |
| Bank actual có nhưng forecast vẫn bị trừ | Reconciliation/expiry hoặc filter chưa đúng | Original reference và trạng thái | Xử lý tránh đếm đôi |
| Dòng FI bị coi là actual chỉ vì đã posted | Hiểu sai certainty | Certainty thực tế và loại chứng từ | Đọc đúng giai đoạn |
| Dòng vào ngân hàng bị gán thu bán hàng | Derivation quá rộng hoặc thiếu nguồn chi tiết | Treasury/invoice/bank reference | Tách vay, hoàn trả và thu bán hàng |
| Cùng supplier bị gán hết vào vận hành | Dùng master thay bản chất chứng từ | PO/account assignment/invoice | Phân biệt vật liệu, tài sản và dịch vụ |
| Một payment gộp bị đếm toàn bộ ở hai item | Nối một-nhiều sai hoặc phân bổ sai | Tổng trước/sau split | Giữ tổng bằng payment nguồn |
| Item trên flow đúng nhưng nhánh báo cáo sai | Hierarchy/filter/validity | Item ID và hierarchy active | Sửa lớp trình bày |
| Rule mới đúng nhưng dữ liệu cũ còn sai | Chưa cập nhật dữ liệu cũ theo cơ chế phù hợp | Thời điểm tạo flow, rebuild log | Khoanh và cập nhật đúng phạm vi |
| Actual Liquidity Analysis thiếu dòng forecast | App phục vụ actual-only | Certainty và mục tiêu báo cáo | Chọn app/phạm vi thích hợp |
| Memo làm dòng tiền tăng gấp đôi | Memo chưa được thay thế/đối chiếu | Category, reference và nguồn chính thức | Xử lý hiệu lực, không xóa theo amount đơn thuần |
| Có Not Assigned hoặc item trống | Thiếu thông tin nguồn/gán ngân hàng/derivation | Source fields và trace | Đưa ngoại lệ vào điều tra |
| Tổng net đúng nhưng gross thu/chi bất thường | Internal transfer hoặc liquidity item transfer | Hai phía và loại nguồn | Tách tái phân loại/chuyển nội bộ |
| Hai báo cáo khác số | Khác certainty, nguồn, date basis hoặc snapshot | Lưu variant và tham số | Đồng bộ rồi đối chiếu |

SAP giải thích Actual Liquidity Analysis chỉ hiển thị actual cash flows trong khi Cash Flow Analyzer có thể bao gồm nhiều certainty levels tại [KBA 3806312](https://userapps.support.sap.com/sap/support/knowledge/en/3806312). Không đổi một forecast thành actual chỉ để nó xuất hiện trong app actual-only.

### Kiểm “không phân loại” theo giá trị và nội dung

Nên theo dõi số dòng, tổng trị tuyệt đối, ròng và tuổi của các ngoại lệ. Ròng LI_UNCLASS bằng 0 có thể gồm +100 và −100 chưa rõ mục đích; không được coi là không còn vấn đề.

Có thể ưu tiên xử lý theo giá trị hoặc thời hạn nghiệp vụ, nhưng ưu tiên không thay thế bằng chứng. Khoản nhỏ vẫn cần quy tắc nếu nó lặp lại thường xuyên và làm sai một nhóm báo cáo đáng kể.

## 13. Các ranh giới quan trọng khi dùng kết quả

### 13.1. Cash flow forecast không phải ngân sách, doanh thu hoặc lợi nhuận

Budget thể hiện kế hoạch/giới hạn quản lý; forecast từ nghiệp vụ là dự kiến thu/chi; actual cash là dòng tiền được biểu diễn theo nguồn thực tế. Chúng có liên quan nhưng không tự cộng chung.

Một hợp đồng vay tạo +200 tiền vào không phải doanh thu bán hàng. Một khoản chi vật liệu không nhất thiết làm chi phí kỳ tăng cùng số tiền đúng ngày trả. Vì vậy, liquidity hierarchy cần mục đích riêng, không ép thành bản sao báo cáo lãi lỗ.

### 13.2. Bank account chưa gán không đồng nghĩa không có dòng tiền

Một khoản phải thu/phải trả có thể chưa biết ngân hàng cuối cùng. Nó vẫn có thể là forecast hợp lệ ở company code/currency hoặc cấp phân tích khác, tùy quy trình.

Không gán tùy ý tất cả dòng chưa biết vào một tài khoản chỉ để tài khoản đó xuất hiện đầy đủ. Cần quy tắc dự kiến và nhãn rõ rằng đó là bank assignment phục vụ forecast, không phải bằng chứng lệnh đã dùng ngân hàng ấy.

### 13.3. Phân loại nội bộ khác tổng bên ngoài

Hai phía chuyển tiền trong cùng công ty/currency có thể tạo gross flows nhưng net 0 ở phạm vi công ty. Ở từng bank account, mỗi phía vẫn quan trọng cho cash position.

Nếu phạm vi chỉ chứa A, dòng −50 từ A không được triệt tiêu với +50 ở B nằm ngoài phạm vi. Quy tắc loại nội bộ phải gắn với ranh giới báo cáo, không dựa riêng vào nhãn LI_INTERNAL.

Với chuyển khác currency hoặc khác pháp nhân, phải kiểm thêm quy đổi, phí và phạm vi hợp nhất. Không giả định mọi hai dòng nội bộ có tổng 0 trong mọi góc nhìn.

### 13.4. Tên item không bảo đảm phù hợp chuẩn mực

Một hierarchy quản trị có thể dùng nhóm vận hành/đầu tư/tài trợ, nhưng việc lập báo cáo lưu chuyển tiền tệ chính thức còn cần chính sách, phạm vi và điều chỉnh phù hợp.

Bài chỉ hướng dẫn cách phân loại và kiểm chứng dữ liệu SAP. Không suy “đã có liquidity items” thành “báo cáo chuẩn mực đã hoàn tất”.

## 14. Bài thực hành độc lập

### 14.1. Dữ kiện

Company code C200 phân tích một kỳ gồm actual đã phát sinh và forecast còn lại. Đơn vị triệu VND; thu dương, chi âm. Số dư đầu kỳ trước các actual dưới đây là 900. Không có thuế, tỷ giá, internal transfers hoặc nghiệp vụ khác.

Một PO vật liệu 200 có phần 150 đã qua hóa đơn, payment và được ngân hàng xác nhận; còn 50 chưa hóa đơn. Bảng truy nguyên gom lịch sử và dữ liệu hiệu lực để phân loại, không phải danh sách mọi dòng đang hiệu lực trong cùng một báo cáo SAP.

| Mã | Nguồn/giai đoạn | Amount | Tình trạng | Liquidity item đang ghi trong bảng làm việc |
|---|---|---:|---|---|
| X01 | MM — phần PO 150 đã xử lý tiếp | −150 | Lịch sử đã được thay thế | LI_MAT |
| X02 | FI — AP cùng phần 150 | −150 | Lịch sử đã được thay thế | LI_MAT |
| X03 | FI — SI_CIT cùng phần 150 | −150 | Đã được actual xác nhận | LI_MAT |
| X04 | Actual thanh toán vật liệu | −150 | Hiệu lực, có chứng từ/bank reference | LI_MAT |
| X05 | MM — phần PO còn lại | −50 | Forecast hiệu lực | LI_MAT |
| X06 | FI — phải thu khách hàng | +240 | REC_N, chưa thu | LI_CUST |
| X07 | General memo dự báo lương | −60 | Hiệu lực, chưa có nguồn khác cho cùng khoản | LI_PAY |
| X08 | TRM — nhận gốc vay theo hợp đồng | +100 | TRM_D, forecast hiệu lực | LI_CUST |
| X09 | TRM — trả lãi | −4 | TRM_D, forecast hiệu lực | LI_INT |
| X10 | Actual phí ngân hàng | −1 | Hiệu lực | LI_FEE |
| X11 | Memo cũ của chính khoản lương X07 | −60 | Trùng theo hồ sơ, không còn tính thêm | LI_PAY |
| X12 | TRM — dòng nhận tùy chọn | +40 | TRM_O, chỉ xét kịch bản riêng | Khoản tài trợ tùy chọn |
| X13 | Actual ngân hàng ghi Có chưa rõ mục đích | +25 | Amount/reference đã xác nhận, mục đích chưa xác minh | LI_CUST |

Quy tắc ca học:

- X08 là gốc vay, phải thuộc LI_LOAN_IN; nó không phải thu bán hàng.
- X13 có bằng chứng là dòng tiền thực tế nhưng chưa đủ để xác định nguồn kinh tế; giữ ở LI_UNCLASS đến khi xác minh.
- Chi lãi được xếp vào vận hành theo chính sách giả định.
- Kịch bản cơ sở loại optional X12; kịch bản bổ sung mới cộng +40.
- Phần forecast chưa nằm trong số dư nền sau actual.
- X11 trùng với X07 theo hồ sơ; đây là dữ kiện đã xác nhận, không phải suy từ việc cùng amount.

### 14.2. Yêu cầu tự làm

1. Chọn tập hiệu lực cơ sở và giải thích vì sao giữ phần PO X05.
2. Tính tổng thu, tổng chi và net của tập cơ sở.
3. Tách net actual và net forecast; tính số dư sau actual và số dư cuối kỳ dự tính.
4. Sửa phân loại X08/X13 trong bảng nghiệp vụ. Tính tổng theo vận hành, tài trợ và chưa phân loại.
5. Nếu chỉ xem ròng, có phát hiện được hai lỗi liquidity item đó không?
6. Tính kết quả nếu cộng mọi dòng lịch sử cùng optional. Giải thích chênh so với kịch bản cơ sở.
7. Tính số dư cuối kỳ của kịch bản bổ sung X12.
8. Nêu bằng chứng phải kiểm trước khi thay đổi rule hoặc chạy rebuild; giải thích có cần hạch toán G/L mới chỉ để chuyển X08 từ LI_CUST sang LI_LOAN_IN không.

Tự giải trước khi xem đáp án. Không đổi X13 thành forecast chỉ vì mục đích chưa rõ; mức độ chắc chắn về dòng tiền đã ghi nhận và mức độ đầy đủ về phân loại là hai việc khác nhau.

## 15. Đáp án và giải thích

### 15.1. Tập hiệu lực

Giữ X04, X05, X06, X07, X08, X09, X10 và X13: tám dòng.

Loại X01/X02/X03 vì chúng là các biểu hiện cũ của đúng phần 150 đã được X04 xác nhận. Loại X11 vì trùng lương. Tách X12 cho kịch bản optional.

Giữ X05 −50 vì đó là phần chưa hóa đơn của PO 200; việc thanh toán 150 chưa làm mất nghĩa vụ dự báo cho phần còn lại. Không loại toàn bộ PO chỉ bằng khóa PO chung.

### 15.2. Thu, chi và net

~~~
Tổng thu = 240 + 100 + 25 = 365
Tổng chi theo trị tuyệt đối = 150 + 50 + 60 + 4 + 1 = 265
Net cơ sở = 365 − 265 = +100
~~~

+25 của X13 vẫn thuộc tổng tiền đã xác nhận dù chưa rõ mục đích. Nếu bỏ nó khỏi tổng chỉ vì item chưa rõ, số dư sẽ thiếu 25.

### 15.3. Actual và forecast

| Nhóm | Các dòng | Net |
|---|---|---:|
| Actual | X04 −150, X10 −1, X13 +25 | −126 |
| Forecast | X05 −50, X06 +240, X07 −60, X08 +100, X09 −4 | +226 |
| Tổng cơ sở | Tám dòng | +100 |

~~~
Số dư sau actual = 900 − 126 = 774
Số dư cuối kỳ dự tính = 774 + 226 = 1.000
~~~

Có thể tính 900 + 100 = 1.000 nếu dùng toàn tập actual + forecast một lần. Không dùng 774 rồi cộng net toàn kỳ +100 vì actual −126 đã nằm trong nền 774; kết quả 874 sẽ sai.

### 15.4. Sửa liquidity item và tổng theo mục đích

X08 chuyển cách phân loại từ LI_CUST sang LI_LOAN_IN theo hợp đồng vay. X13 giữ LI_UNCLASS vì chưa có căn cứ đủ để gọi là thu khách hàng, hoàn trả hay loại khác.

| Nhóm | Cấu thành | Net |
|---|---|---:|
| Vận hành theo giả định | +240 khách hàng −200 vật liệu −60 lương −4 lãi −1 phí | −25 |
| Tài trợ | +100 nhận gốc vay | +100 |
| Chưa phân loại | +25 actual chưa rõ mục đích | +25 |
| Tổng | | +100 |

Nếu cứ gán X08/X13 vào LI_CUST, nhánh “thu khách hàng” hiển thị +365 thay vì +240. Tổng ròng chung vẫn +100; lỗi là cơ cấu mục đích, không phải thiếu tiền.

Không ép X13 vào vận hành để nhánh chưa phân loại về 0. Cần điều tra chứng từ/reference hoặc thông tin nguồn trước khi quyết định.

### 15.5. Cộng mọi dòng lịch sử sẽ sai

~~~
Net cơ sở đúng                                    +100
Ba biểu hiện cũ của phần vật liệu 150              −450
Memo lương trùng                                   −60
Optional ngoài cơ sở                               +40
Net cộng toàn bảng                                 −370
~~~

Từ số dư đầu 900 sẽ ra 530. Kết quả cơ sở đúng là 1.000; chênh 470 là do trộn ba biểu hiện cũ, memo trùng và phạm vi optional.

Không gọi 470 là dòng tiền mất, cũng không tạo bút toán bù 470. Phải sửa cách chọn tập hiệu lực/kịch bản hoặc xử lý dữ liệu nguồn theo nguyên nhân thực tế.

### 15.6. Kịch bản optional

Nếu các giả định khác giữ nguyên và quyết định xét thêm X12:

~~~
Net kịch bản bổ sung = 100 + 40 = 140
Số dư cuối kỳ dự tính = 900 + 140 = 1.040
~~~

Đây là một kịch bản khác có tên và phạm vi riêng. Nó không làm số actual −126 thay đổi và không biến +40 thành tiền đã về.

### 15.7. Bằng chứng và cách xử lý

Trước khi sửa rule, kiểm technical source, chứng từ/flow, certainty, liquidity item hiện tại, origin/context được áp dụng, query/sequence và assignment. Kiểm các ca cùng supplier/tài khoản nhưng mục đích khác để tránh rule rộng quá mức.

Trước rebuild, xác định khoảng dữ liệu bị ảnh hưởng, cơ chế cập nhật được hỗ trợ, tổng trước/sau dự kiến và log cần giữ. Không rebuild để thử thay cho việc hiểu nguyên nhân.

Chỉ sửa cách phân loại X08 từ thu khách hàng sang nhận gốc vay không tự tạo nghiệp vụ nhận tiền mới. Không cần ghi tăng G/L 100 lần nữa chỉ để đổi liquidity item. Nếu phát hiện chứng từ gốc cũng sai tài khoản hoặc bản chất, đó là vấn đề nghiệp vụ riêng cần xử lý bằng quy trình kế toán phù hợp.

Kết luận mẫu:

“Tập hiệu lực cơ sở gồm tám dòng, actual ròng −126 và forecast ròng +226; số dư đầu 900 nối đến số dư cuối kỳ dự tính 1.000. Nhận vay 100 được tách khỏi thu khách hàng; actual 25 còn chờ xác minh mục đích và giữ LI_UNCLASS. Các biểu hiện cũ của phần vật liệu 150 và memo lương trùng không được cộng. Optional 40 chỉ thuộc kịch bản bổ sung.”

## 16. Hồ sơ phân loại cần bàn giao

| Thành phần | Nội dung tối thiểu |
|---|---|
| Phạm vi | Company code, ngày/kỳ, snapshot, date basis, currency và bank accounts |
| Nguồn | Source application thực tế, origin system và khóa chứng từ/item |
| Mức độ/giai đoạn | Certainty level, trạng thái clearing/payment/bank/reconciliation liên quan |
| Mục đích | Liquidity item, định nghĩa nghiệp vụ và hierarchy hiệu lực |
| Derivation | Origin/context, rule/sequence/assignment hoặc căn cứ phân loại thủ công được hỗ trợ |
| Vòng đời | Dòng hiệu lực, phần đã thay thế, memo liên quan và phần còn lại |
| Tổng kiểm soát | Thu, chi, net; actual và forecast; nền số dư và các kịch bản |
| Ngoại lệ | Amount, lý do thiếu căn cứ, người xử lý và bước xác minh tiếp |

Trước khi xác nhận, người thực hiện cần chỉ được ba mối nối: từ flow đến nguồn, từ certainty đến giai đoạn và từ liquidity item đến mục đích. Sau đó kiểm toàn tập chỉ tính đúng một lần phần nghĩa vụ còn hiệu lực trong phạm vi báo cáo.

Khi các mối nối này rõ, báo cáo không chỉ cho biết tiền tăng hay giảm bao nhiêu mà còn giải thích dòng tiền đến từ đâu, còn là kỳ vọng đến mức nào và phục vụ mục đích gì.
