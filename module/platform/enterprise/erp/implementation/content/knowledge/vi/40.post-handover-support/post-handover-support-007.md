# Kiểm tra chứng từ đích trước khi gửi lại thông điệp đã mất phản hồi

## 1. Mục tiêu và bối cảnh

Sau khi ERP được bàn giao cho đội vận hành, các sự cố tích hợp thường gặp không chỉ là thông điệp bị từ chối rõ ràng. Một tình huống khó hơn xảy ra khi hệ thống đích đã ghi nhận giao dịch nhưng phản hồi không quay về bên gửi. Client hoặc middleware chỉ nhìn thấy timeout; họ không biết giao dịch đã commit hay chưa. Nếu tự động gửi lại như thể lần đầu thất bại, ERP có thể tạo chứng từ trùng, phát sinh cam kết hoặc tác động downstream hai lần.

Bài học này hướng dẫn đội hỗ trợ ERP xử lý **thông điệp đã mất phản hồi bằng cách kiểm tra chứng từ tại hệ thống đích trước khi gửi lại**. Trọng tâm là phân biệt lỗi truyền thông với kết quả nghiệp vụ, xác định khóa nghiệp vụ đầy đủ, tra cứu tại SAP hoặc hệ thống đích có thẩm quyền, liên kết lần gửi mới với chứng từ đã tồn tại và giữ bằng chứng xuyên suốt.

Tình huống chính là đối tác A gửi PO-4711. SAP đã lưu Sales Order SO-8101 nhưng phản hồi bị mất. Đối tác gửi lại cùng nội dung bằng message ID mới. Đội hỗ trợ phải tra cứu chứng từ đích, xác nhận đúng đối tác và nội dung, rồi trả lại SO-8101 thay vì tạo đơn thứ hai.

Sau bài học, người học có thể:

- Phân biệt transport acknowledgement, technical response và business result.
- Nhận diện trạng thái unknown outcome sau timeout.
- Xây dựng business key gồm source system, partner, sales organization, operation và PO number.
- Chuẩn hóa payload để so sánh nội dung retry.
- Tra cứu chứng từ đích trước khi gửi lại.
- Phân biệt duplicate retry với PO trùng số của đối tác khác.
- Xử lý payload thay đổi bằng conflict/change process.
- Quản lý phản hồi đến muộn và nhiều lần truyền cho cùng yêu cầu.
- Phối hợp Support, Integration, ERP Application và Business Owner.
- Lưu audit evidence và khôi phục trạng thái xử lý một cách an toàn.

## 2. Phân biệt timeout, lỗi truyền và kết quả nghiệp vụ

Timeout chỉ cho biết bên gửi không nhận được phản hồi trong thời gian chờ. Nó không chứng minh hệ thống đích chưa xử lý yêu cầu.

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| Not sent | Yêu cầu chưa rời khỏi client/outbox | Kiểm tra hàng đợi gửi; chỉ gửi khi xác nhận chưa phát |
| Sent, no acknowledgement | Đã gửi nhưng chưa có biên nhận kỹ thuật | Kiểm tra gateway/broker và trạng thái tiếp nhận |
| Technical ACK received | Đầu nhận đã nhận thông điệp | Theo dõi xử lý; ACK không nhất thiết là chứng từ đã tạo |
| Processing | Đang xử lý ở middleware hoặc ERP | Chờ hoặc truy vấn trạng thái theo contract |
| Business committed, response lost | Chứng từ đã lưu nhưng phản hồi mất | Tra cứu chứng từ đích và liên kết lại kết quả |
| Rejected | Có kết quả từ chối rõ ràng | Sửa nguyên nhân theo reason code; không retry nguyên trạng vô điều kiện |
| Unknown outcome | Chưa xác minh được commit hay chưa | Giữ pending, tra cứu đích và điều tra trước khi resend |

### 2.1. Vì sao ACK không đủ

Một file EDI có thể được nhận lúc 10:00 và trả ACK, nhưng việc tạo đơn bán chỉ hoàn tất sau đó. ACK xác nhận tầng truyền/tiếp nhận theo hợp đồng giao diện. Business response mới cho biết số đơn, dòng được chấp nhận, dòng bị từ chối hoặc kết quả nghiệp vụ cuối cùng.

Đội hỗ trợ phải hiểu từng loại phản hồi trong interface contract. Không được đánh dấu giao dịch hoàn tất chỉ vì HTTP 200, broker ACK hoặc file receipt nếu chứng từ chưa được xác nhận.

### 2.2. Unknown outcome cần được quản lý như trạng thái riêng

Không chuyển timeout thành FAILED ngay lập tức. Ghi trạng thái UNKNOWN/PENDING_RECONCILIATION, gắn người phụ trách và ngăn các tác vụ nền hoặc nhân viên khác tự gửi lại song song. Trạng thái này chỉ kết thúc khi có bằng chứng tại hệ thống đích hoặc kết quả từ quy trình xác minh có thẩm quyền.

## 3. Hợp đồng nghiệp vụ và dữ liệu PO-4711

Tình huống mô phỏng diễn ra trong môi trường thử, giờ Việt Nam ngày 18/06/2026. Đối tác A gửi đơn mua tới công ty bán VN01; ở phía SAP, kết quả là Sales Order.

### 3.1. Khóa nghiệp vụ

Khóa yêu cầu gồm đủ các thành phần:

- Source system: EXT.
- Partner identity: đối tác gửi yêu cầu.
- Sales organization: VN01.
- Operation type: CREATE.
- Purchase Order number: PO-4711.

Mã thông điệp phân biệt từng lần truyền. COR-A là correlation ID dùng để theo dõi yêu cầu của A qua các lần gửi. Không dùng một mình PO number, message ID hoặc tổng tiền làm khóa nghiệp vụ.

Đối tác A mua cho customer/đối tượng A-01; đối tác B mua cho B-01. Phải phân biệt danh tính đối tác gửi thông điệp với customer/sold-to/ship-to được tham chiếu trong payload.

### 3.2. Nội dung đơn mẫu

| Dòng | Item | Số lượng | Đơn giá | Thành tiền |
| --- | --- | ---: | ---: | ---: |
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** | | **8 chiếc** | | **700.000 VND** |

Không có thuế trong ví dụ. Khi so sánh payload, chuẩn hóa số lượng, đơn vị tính và thứ tự dòng trước khi xác định hai nội dung có tương đương hay không.

### 3.3. Kênh trả kết quả

Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh. Không lấy địa chỉ nhận phản hồi tùy ý từ payload chưa tin cậy. Khi trả lại số đơn SO-8101, phải bảo đảm kết quả thuộc đúng partner A và COR-A, không để đối tác B nhận nhầm chứng từ của A.

## 4. Business key, message ID và correlation ID

Ba định danh có mục đích khác nhau:

| Định danh | Mục đích | Có thay đổi khi retry? |
| --- | --- | --- |
| Business key | Nhận diện một yêu cầu nghiệp vụ logic | Giữ nguyên với retry cùng yêu cầu |
| Message ID | Nhận diện một lần truyền cụ thể | Thường là mới cho lần gửi lại |
| Correlation ID | Liên kết các sự kiện/lần truyền thuộc cùng luồng xử lý | Giữ nguyên cho cùng yêu cầu logic |

Ví dụ:

- MSG-A1: lần gửi đầu của A.
- MSG-A2: lần gửi lại cùng PO-4711 và cùng nội dung.
- COR-A: liên kết A1, A2, phản hồi đến muộn và SO-8101.
- SO-8101: chứng từ nghiệp vụ đã được tạo tại SAP.

Message ID mới không có nghĩa là yêu cầu nghiệp vụ mới. Ngược lại, cùng PO number không bảo đảm cùng business key nếu partner hoặc source system khác nhau.

### 4.1. Khóa cần đủ phạm vi

Nếu chỉ dùng PO-4711 làm khóa, hệ thống có thể nhầm đơn của hai đối tác. Nếu chỉ dùng message ID, lần gửi lại sẽ bị coi là một yêu cầu mới. Nếu chỉ dùng tổng tiền, hai đơn khác nhau có thể vô tình trùng giá trị.

Khóa phải theo đúng hợp đồng nghiệp vụ và phạm vi uniqueness đã thống nhất giữa đối tác, middleware và ERP.

## 5. Dấu hiệu cần tra cứu chứng từ đích

Khởi tạo quy trình kiểm tra khi có một trong các dấu hiệu:

- Client timeout sau khi gửi request.
- Middleware không nhận business response.
- ERP log cho thấy đã commit nhưng response publisher lỗi.
- Broker đã ACK nhưng không thấy kết quả nghiệp vụ.
- Một message ID mới xuất hiện với business key đã từng nhận.
- Đối tác hỏi lại trạng thái của một PO đã gửi.
- Có hai trạng thái mâu thuẫn giữa middleware và SAP.
- Nhân viên hỗ trợ không xác định được lần gửi trước đã tạo chứng từ hay chưa.

Không yêu cầu đối tác gửi lại nhiều lần trong lúc đang điều tra. Hãy thông báo đã tiếp nhận yêu cầu xác minh và cung cấp correlation/reference phù hợp.

## 6. Quy trình xử lý sau timeout

Thực hiện theo thứ tự để tránh tạo tác động trùng:

1. Ghi nhận timeout, message ID, correlation ID, business key và thời điểm.
2. Đánh dấu yêu cầu là UNKNOWN/PENDING_RECONCILIATION.
3. Kiểm tra outbox, gateway, middleware, broker và lịch sử retry.
4. Xác định request đã được chuyển tới ERP hay chưa.
5. Tra cứu chứng từ đích bằng business key đầy đủ.
6. So sánh partner, sales organization, customer reference, trạng thái và nội dung dòng.
7. Nếu tìm thấy đúng chứng từ đã commit, liên kết kết quả và trả lại số chứng từ đó.
8. Nếu tìm thấy chứng từ nhưng payload khác, xử lý conflict; không tạo đơn mới.
9. Nếu chưa tìm thấy, kiểm tra độ trễ đồng bộ, hàng đợi và log đích theo consistency window.
10. Chỉ retry khi có căn cứ rằng chưa commit hoặc cơ chế idempotency/unique constraint bảo vệ được thao tác.
11. Lưu kết quả tra cứu, quyết định và người phê duyệt nếu cần.
12. Đối chiếu trạng thái cuối ở cả bên gửi, middleware và ERP.

### 6.1. Tra cứu không có kết quả chưa luôn đồng nghĩa chưa commit

Có thể có độ trễ giữa commit và khả năng tra cứu qua read replica, index hoặc API trạng thái. Nếu query chạy trên bản sao chưa đồng bộ, chứng từ mới tạo có thể chưa xuất hiện. Phải biết nguồn truy vấn nào là authoritative và thời gian đồng bộ tối đa.

Nếu không thể xác định trạng thái, tiếp tục giữ UNKNOWN và chuyển cấp. Không suy luận “không tìm thấy” từ một truy vấn không đầy đủ.

## 7. Tình huống chính: MSG-A1 đã tạo SO-8101 nhưng mất phản hồi

### 7.1. Diễn biến

| Giờ Việt Nam | Sự kiện | Trạng thái |
| --- | --- | --- |
| 09:00:00 | Đối tác A gửi MSG-A1 cho PO-4711 | Yêu cầu được gửi |
| 09:00:02 | SAP lưu SO-8101, sau đó mất phản hồi | ERP đã có một đơn; middleware chưa xác định kết quả |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Lần truyền mới, cùng business key |
| 09:00:12 | Phản hồi của A1 về muộn | Một yêu cầu logic có hai lần truyền và một kết quả cuối |

### 7.2. Cách xử lý đúng

Khi nhận MSG-A2:

1. Tính business key từ EXT, partner A, VN01, CREATE và PO-4711.
2. Tra cứu tại SAP bằng khóa/field mapping đã được thiết kế.
3. Tìm thấy SO-8101 đã commit.
4. Kiểm tra SO-8101 thuộc đúng partner A và customer reference A-01.
5. So sánh hai dòng M1/M2, số lượng, đơn giá, UoM và tổng giá trị sau chuẩn hóa.
6. Kiểm tra trạng thái đơn và xác nhận không bị hủy/đảo theo cách làm thay đổi kết quả.
7. Ghi MSG-A2 là retry/duplicate transmission của yêu cầu đã có.
8. Liên kết MSG-A2 và COR-A với SO-8101.
9. Trả đúng số SO-8101 cho A theo kênh đã xác minh.
10. Không gọi thao tác tạo Sales Order lần nữa.

Kết quả sau A2: một đơn của A, hai dòng, 8 chiếc, tổng 700.000 VND.

### 7.3. Xử lý phản hồi A1 đến muộn

Khi response A1 tới lúc 09:00:12:

- Không tạo kết quả nghiệp vụ thứ hai.
- Không thay đổi SO-8101.
- Ghi nhận response A1 và A2 cùng trỏ tới một kết quả cuối.
- Duy trì lịch sử hai lần truyền.
- Đóng yêu cầu logic COR-A với một business outcome.
- Nếu response có trạng thái mâu thuẫn, chuyển điều tra thay vì ghi đè kết quả đã xác minh.

Một yêu cầu logic có thể có nhiều lần truyền và nhiều event kỹ thuật nhưng chỉ một kết quả nghiệp vụ cuối trong ca tạo đơn nguyên đơn.

## 8. So sánh payload trước khi liên kết kết quả

Tra cứu được SO-8101 chưa đủ; phải xác nhận đó là đúng đơn của đúng yêu cầu.

### 8.1. Trường cần so sánh

- Source system và partner.
- Sales organization.
- Customer/sold-to/ship-to reference.
- Operation type và PO number.
- Currency và điều kiện thuế.
- Item/material.
- Line number sau chuẩn hóa.
- Quantity và UoM.
- Unit price và net amount.
- Delivery date/plant hoặc các trường bắt buộc khác theo hợp đồng.
- Trạng thái chứng từ và version nếu có.

### 8.2. Chuẩn hóa có kiểm soát

Có thể chuẩn hóa thứ tự dòng, format số, UoM tương đương và khoảng trắng theo quy tắc hợp đồng. Không loại bỏ khác biệt có ý nghĩa như quantity, price, currency, customer hoặc item để làm cho hai payload trông giống nhau.

Lưu hash hoặc fingerprint của payload chuẩn hóa nếu hệ thống hỗ trợ, nhưng hash không thay thế kiểm tra các trường nghiệp vụ trọng yếu khi xử lý conflict.

## 9. Đối tác B dùng cùng số PO-4711

Đây là yêu cầu nghiệp vụ độc lập, không phải retry của A.

### 9.1. Diễn biến

Lúc 09:01:00, đối tác B gửi MSG-B1 với PO-4711 và cùng hai dòng mẫu. Business key khác A vì partner identity khác; B mua cho B-01.

### 9.2. Kết quả đúng

- Tạo Sales Order SO-8102 cho B.
- Theo dõi bằng COR-B.
- SO-8102 gắn đúng partner B và customer reference B-01.
- B nhận SO-8102.
- B không được nhận SO-8101 của A.
- A không bị coi là có đơn thứ hai.

Sau B1 có hai đơn độc lập, tổng 16 chiếc và 1.400.000 VND. Không được dùng số PO đơn lẻ để chặn B hoặc trả nhầm số đơn của A.

## 10. Cùng business key nhưng payload thay đổi

Lúc 09:02:00, A gửi MSG-A3 với cùng khóa tạo nhưng đổi M2 từ 5 thành 6 chiếc.

Đây không còn là retry giống hệt vì nội dung nghiệp vụ đã thay đổi.

### 10.1. Kết quả mong đợi

- Nhận diện business key đã tồn tại.
- So sánh payload chuẩn hóa và phát hiện khác biệt quantity.
- Trả conflict theo hợp đồng giao diện.
- Không tạo Sales Order thứ hai.
- Không tự sửa SO-8101.
- Không âm thầm cập nhật dòng 20 từ 5 lên 6.
- Hướng dẫn bên gửi dùng quy trình change order có thẩm quyền.

### 10.2. Phân biệt ba hành động

| Hành động | Business key | Payload | Xử lý |
| --- | --- | --- | --- |
| Retry | Giữ nguyên | Giống nội dung đã nhận | Tra cứu và liên kết kết quả cũ |
| New order | Khác key, ví dụ partner khác | Có thể giống | Tạo chứng từ độc lập |
| Change request | Tham chiếu chứng từ hiện hữu và operation sửa | Có thay đổi được yêu cầu | Xử lý theo quy trình thay đổi/approval |

Không dùng cùng operation CREATE để gửi một payload khác rồi kỳ vọng hệ thống tự đoán đó là sửa đơn.

## 11. Idempotency và bảo vệ khỏi tạo trùng

Idempotency bảo đảm nhiều lần gửi cùng một yêu cầu logic không tạo nhiều tác động nghiệp vụ ngoài ý muốn.

### 11.1. Các lớp bảo vệ

- Unique business key ở tầng tiếp nhận hoặc ERP theo thiết kế.
- Idempotency record liên kết key, payload fingerprint và result reference.
- Kiểm tra chứng từ đích trước khi gọi thao tác create.
- Database uniqueness/locking phù hợp.
- Lưu trạng thái processing/committed/rejected.
- Correlation giữa lần truyền và kết quả nghiệp vụ.
- Reconciliation job cho trạng thái chưa rõ.
- Cơ chế chống hai worker cùng xử lý một key.

Không chỉ dựa vào cache hoặc khóa tạm trong middleware. Nếu middleware mất trạng thái sau khi SAP commit, lần gửi lại vẫn phải tra cứu được SO-8101 tại hệ thống đích.

### 11.2. Cùng key, cùng payload

Hành vi mong đợi là trả lại kết quả đã có hoặc trạng thái đang xử lý, không tạo chứng từ mới.

### 11.3. Cùng key, khác payload

Hành vi mong đợi là conflict hoặc chuyển quy trình change, không ghi đè dữ liệu hiện hữu. Cần lưu fingerprint cũ/mới và trường khác biệt theo policy.

### 11.4. Khác key, cùng PO number

Hành vi mong đợi là tách biệt theo partner/source/sales organization và các thành phần khóa khác. Không được gộp hai đối tác thành một đơn.

## 12. Kiểm tra đồng thời và tranh chấp xử lý

Nếu hai worker cùng nhận một business key gần như đồng thời, cả hai có thể cùng tra cứu “chưa có đơn” trước khi một worker commit. Vì vậy, quy trình cần bảo vệ cả bước tra cứu lẫn bước tạo.

### 12.1. Kịch bản gửi đồng thời

- Gửi hai yêu cầu của A cho cùng PO-4711 khi chưa có đơn.
- Tạo tranh chấp có kiểm soát.
- Một lượt được phép tạo đơn.
- Lượt còn lại chờ, tra cứu lại hoặc nhận cùng kết quả.
- Dừng sau khi SAP đã lưu nhưng trước khi middleware ghi kết quả.
- Gửi lại bằng message ID mới và xác minh đích.

Kết quả mong đợi: chỉ một đơn, đủ hai dòng, một business outcome; lịch sử các lần truyền được giữ.

### 12.2. Không chỉ khóa ở iFlow

Bộ nhớ khóa hoặc cache của riêng integration flow không chứng minh SAP chưa tạo chứng từ. Kiểm tra cuối cùng phải dựa trên trạng thái tại hệ thống đích hoặc một cơ chế idempotency bền vững được cả hai bên tin cậy.

## 13. Các nhánh thử độc lập cần biết

Những nhánh dưới đây có mục tiêu riêng. Reset trạng thái trước mỗi nhánh và không cộng kết quả của chúng vào ca chính A1/A2/B1/A3.

### 13.1. Tạm ngừng và truy vấn lại

Thử truy vấn kết quả sau 5, 15 và 30 giây kể từ lúc mất phản hồi. Sau lần thứ ba vẫn chưa xác định, đưa yêu cầu vào danh sách cần xác minh, bàn giao ca với business key và người phụ trách. Không để job nền và nhân viên cùng xử lý. Thử hết hạn trạng thái khóa tạm trong bộ mô phỏng để xác nhận vẫn tra cứu được chứng từ đích.

### 13.2. Chấp nhận một phần

Chỉ áp dụng nếu interface hỗ trợ bổ sung dòng vào đơn đã có. Với EDI-12/PO-4712, ACK-12 lúc 10:00 chỉ xác nhận file tới. Business response ORD-12 lúc 10:02 cho biết SO-8201 nhận dòng 10 trị giá 300.000 và từ chối dòng 20 do thiếu mapping M2. Lúc 10:10, sau khi sửa mapping, gửi bù riêng dòng 20 trị giá 400.000 vào SO-8201. Phát lại cùng mã bổ sung không tạo dòng thứ ba. Kết quả cuối là một đơn đủ hai dòng, tổng 700.000. Nếu hợp đồng yêu cầu nguyên đơn, lần đầu không tạo chứng từ.

### 13.3. Sự kiện đến sai thứ tự

Bản sửa hợp lệ version 2 với 6 chiếc M2 đến trước bản tạo version 1 với 5 chiếc. Version 2 phải được duyệt theo quy trình sửa đơn và tách khỏi MSG-A3. Đọc trạng thái gốc hoặc giữ chờ theo contract. Phát lại version 2 và gửi version 1 muộn không được làm lùi trạng thái hoặc lặp tác động.

### 13.4. Hóa đơn mua vào độc lập

Nhà cung cấp C gửi INV-C trước GR-C của PO-C. Theo bài thử, chờ nhận đủ 4 chiếc × 50.000 đồng rồi mới xét ghi nhận. Khi GR-C đến, kiểm tra PO, số lượng, giá và tham chiếu. Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 đồng. Không liên kết hóa đơn này với SO-8101.

## 14. Bàn giao ca và quản lý yêu cầu chưa rõ kết quả

Một yêu cầu UNKNOWN phải có đủ thông tin để ca sau tiếp tục mà không gửi lại tùy tiện.

### 14.1. Trường bàn giao tối thiểu

- Business key đầy đủ.
- Source system và partner.
- Message ID của từng lần truyền.
- Correlation ID.
- PO number và customer reference.
- Thời điểm gửi/timeout/tra cứu.
- Target document nếu đã tìm thấy.
- Query source và kết quả tra cứu.
- Middleware/broker status.
- Payload fingerprint và khác biệt nếu có.
- Người đang phụ trách.
- Bước tiếp theo và thời hạn cập nhật.
- Quyết định retry/hold/escalate và người phê duyệt.

### 14.2. Trạng thái quản lý

- RECEIVED: đã tiếp nhận.
- SENT: đã gửi tới đích.
- ACKNOWLEDGED: nhận biên nhận kỹ thuật.
- PROCESSING: đang xử lý.
- UNKNOWN: chưa rõ commit hay chưa.
- RECONCILING: đang tra cứu và đối chiếu.
- COMMITTED: có chứng từ đích đã xác minh.
- REJECTED: có kết quả từ chối rõ ràng.
- CONFLICT: cùng business key nhưng payload khác.
- CLOSED: kết quả đã phản hồi và audit hoàn chỉnh.

Tên trạng thái thực tế có thể khác, nhưng ý nghĩa và chuyển trạng thái phải được định nghĩa rõ.

## 15. Runbook hỗ trợ sau bàn giao

### 15.1. Khi nhận ticket timeout

1. Xác minh người gửi, partner và kênh nhận yêu cầu.
2. Thu message ID, correlation ID, business key và timestamp.
3. Kiểm tra trạng thái tại source/outbox.
4. Kiểm tra gateway, middleware, broker và retry history.
5. Tra cứu chứng từ đích qua nguồn có thẩm quyền.
6. So sánh payload và trạng thái chứng từ.
7. Ghi quyết định: link existing, wait/reconcile, reject, conflict hoặc retry.
8. Phản hồi đối tác qua endpoint/profile đã xác minh.
9. Theo dõi đến khi source, middleware và ERP cùng phản ánh một kết quả.
10. Đóng ticket với evidence và nguyên nhân.

### 15.2. Khi nào được retry

Chỉ retry khi một trong các điều kiện sau được chứng minh theo contract:

- Yêu cầu chưa được gửi/đẩy tới đích.
- Hệ thống đích xác nhận không có commit và consistency window đã qua.
- Có cơ chế idempotency bền vững bảo vệ thao tác tạo.
- Một kết quả reject cho biết có thể sửa dữ liệu và gửi lại theo quy tắc được định nghĩa.

Không retry nếu:

- Đã tìm thấy chứng từ đúng.
- Payload khác với chứng từ hiện hữu nhưng chưa có change request.
- Trạng thái vẫn UNKNOWN và chưa tra cứu đủ.
- Có một worker/người khác đang xử lý cùng business key.
- Không xác định được partner hoặc hệ thống đích có thẩm quyền.

### 15.3. Khi cần chuyển cấp

Chuyển Integration Lead/ERP Application khi trạng thái middleware và SAP mâu thuẫn; chuyển Business Owner khi payload conflict hoặc cần quyết định thay đổi; chuyển Security khi response route hoặc partner identity không xác minh được; chuyển Incident Manager khi có nguy cơ duplicate diện rộng hoặc tác động tài chính.

## 16. Monitoring và cảnh báo

Theo dõi cả trạng thái kỹ thuật lẫn kết quả nghiệp vụ.

| Chỉ số | Mục đích |
| --- | --- |
| Timeout count/rate | Phát hiện lỗi phản hồi |
| Unknown outcome age | Theo dõi yêu cầu chưa xác định quá lâu |
| Retry count by business key | Phát hiện gửi lặp bất thường |
| Duplicate linked rate | Đo số lần retry được liên kết về chứng từ có sẵn |
| Duplicate document count | Phát hiện chứng từ trùng thực tế |
| Business response latency | Đo thời gian tới kết quả nghiệp vụ |
| ACK-to-business-result delay | Phân biệt tiếp nhận kỹ thuật và hoàn tất |
| Conflict count | Phát hiện cùng key nhưng payload khác |
| Queue depth/oldest age | Theo dõi backlog |
| Orphan message/document | Phát hiện message hoặc chứng từ thiếu liên kết |

Cảnh báo nên dựa trên tuổi UNKNOWN, số retry cùng key, duplicate document, response lag và queue age. Không chỉ cảnh báo khi HTTP 5xx; lỗi nghiệp vụ hoặc mất liên kết correlation cũng cần được phát hiện.

## 17. Bảo toàn audit và dữ liệu

Lưu bằng chứng theo business key, message ID, correlation ID, partner và target document:

- Payload đã chuẩn hóa hoặc fingerprint phù hợp chính sách.
- Timestamp nhận, gửi, commit, timeout và phản hồi.
- Lịch sử từng lần truyền.
- Kết quả query chứng từ đích.
- SAP document number và trạng thái.
- Partner/sales organization/customer reference.
- Retry decision và người thực hiện.
- Business response đã gửi và endpoint/profile nhận.
- Error/reason code.
- Incident/ticket và người đóng.

Không ghi credential, token hoặc dữ liệu nhạy cảm không cần thiết vào log. Khi chia sẻ bằng chứng cho đối tác, chỉ cung cấp thông tin thuộc phạm vi của họ; không tiết lộ chứng từ hoặc dữ liệu của partner khác.

## 18. Bộ test SIT/UAT tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| PHS-01 | MSG-A1 tạo SO-8101 nhưng mất response | Middleware ghi UNKNOWN; ERP có một đơn |
| PHS-02 | A gửi MSG-A2 cùng business key/payload | Tra cứu SO-8101, link retry và trả cùng số đơn |
| PHS-03 | Response A1 đến muộn sau A2 | Một business outcome; lưu hai transmission |
| PHS-04 | B gửi PO-4711 với partner B | Tạo SO-8102 riêng; không trả SO-8101 |
| PHS-05 | A gửi A3 cùng key nhưng M2 tăng lên 6 | Conflict; không tạo đơn thứ hai hoặc sửa SO-8101 |
| PHS-06 | Query đích chưa thấy do read lag | Giữ UNKNOWN, đợi consistency window và truy vấn authoritative |
| PHS-07 | Hai request cùng business key đến đồng thời | Chỉ một đơn được tạo |
| PHS-08 | Middleware mất state sau khi SAP commit | Tra cứu SAP và liên kết kết quả cũ |
| PHS-09 | Retry sau khi khóa tạm hết hạn | Không tạo duplicate; kiểm tra business key tại đích |
| PHS-10 | Cùng PO number nhưng khác source/partner | Hai yêu cầu được tách theo business key |
| PHS-11 | ACK kỹ thuật có nhưng chưa có business response | Không đánh dấu đơn đã hoàn tất |
| PHS-12 | Response trả về sai partner route | Chặn gửi, chuyển Security/Integration xác minh |
| PHS-13 | Chấp nhận một phần EDI-12 nếu interface hỗ trợ | ORD-12 phản ánh dòng 10 nhận, dòng 20 reject; bổ sung đúng một dòng |
| PHS-14 | Sự kiện version 2 đến trước version 1 | Không làm lùi trạng thái hoặc lặp tác động |
| PHS-15 | Đối soát cuối ca | Một SO-8101 của A, một SO-8102 của B, A3 conflict; lịch sử đầy đủ |

PHS-13 và PHS-14 là nhánh độc lập, không cộng vào kết quả ca chính.

## 19. Bài tập thực hành PO-4711

### Đề bài

Trong môi trường mô phỏng ngày 18/06/2026, đối tác A gửi PO-4711 tới công ty bán VN01. Khóa nghiệp vụ gồm EXT, partner A, VN01, CREATE và PO-4711. Mã thông điệp phân biệt từng lần truyền; COR-A liên kết yêu cầu của A.

Đơn có hai dòng:

- Dòng 10: M1, 3 chiếc × 100.000 VND = 300.000 VND.
- Dòng 20: M2, 5 chiếc × 80.000 VND = 400.000 VND.
- Tổng: 8 chiếc, 700.000 VND, không thuế.

Diễn biến:

- 09:00:00 A gửi MSG-A1.
- 09:00:02 SAP lưu SO-8101 nhưng phản hồi bị mất.
- 09:00:10 A gửi MSG-A2 cùng nội dung.
- 09:00:12 phản hồi A1 đến muộn.
- 09:01:00 B gửi MSG-B1 cũng dùng PO-4711 và hai dòng giống hệt; B mua cho B-01, A mua cho A-01.
- 09:02:00 A gửi MSG-A3 cùng khóa tạo nhưng M2 đổi thành 6 chiếc.

**Yêu cầu:**

1. Xác định business key, message ID và correlation ID cho từng lần gửi.
2. Nêu các bước phải làm trước khi xử lý MSG-A2.
3. Liệt kê trường cần kiểm tra để xác nhận SO-8101 thuộc đúng A và đúng payload.
4. Giải thích vì sao MSG-A2 không được tạo Sales Order mới.
5. Nêu cách xử lý response A1 đến muộn.
6. Giải thích vì sao MSG-B1 phải tạo SO-8102 riêng.
7. Xác định kết quả đúng cho MSG-A3.
8. Nêu cách xử lý nếu query chưa tìm thấy SO-8101 do độ trễ đồng bộ.
9. Liệt kê audit evidence cần lưu.
10. Xây dựng phản hồi và bàn giao ca cho yêu cầu UNKNOWN.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- A1 và A2 có cùng business key và payload; message ID khác nhau; cùng COR-A.
- SAP đã lưu SO-8101 lúc 09:00:02 nên A2 phải tra cứu, xác minh và liên kết về SO-8101.
- A1 response đến muộn không tạo business outcome thứ hai.
- B1 khác partner identity và customer reference nên business key khác; tạo SO-8102 cho B.
- A3 có cùng key nhưng payload khác; trả conflict theo contract và dùng change order nếu cần sửa.
- Nếu query chưa có kết quả, kiểm tra nguồn authoritative, read lag và consistency window; giữ UNKNOWN, không retry mù.
- Sau A2: một đơn A, hai dòng, 8 chiếc, 700.000 VND.
- Sau B1: hai đơn độc lập, 16 chiếc, 1.400.000 VND.
- A3 không làm tăng đơn hoặc thay đổi số lượng hiện hữu.

</details>

## 20. Tiêu chí nghiệm thu hỗ trợ sau bàn giao

Quy trình hỗ trợ đạt khi:

- Có interface contract mô tả business key, message ID, correlation ID và response semantics.
- Timeout được phân loại UNKNOWN thay vì tự động FAILED.
- Có nguồn tra cứu đích authoritative và consistency window rõ.
- Retry cùng key/payload được liên kết với kết quả cũ.
- Khác partner/source được tách thành business key độc lập.
- Cùng key nhưng payload khác được xử lý conflict/change.
- Late response không tạo kết quả hoặc tác động trùng.
- Có kiểm soát concurrency/idempotency ở cả middleware và hệ thống đích.
- Có monitoring cho UNKNOWN age, retry, conflict và duplicate.
- Có runbook, escalation, audit evidence và bàn giao ca.
- Đối tác nhận kết quả qua kênh đã xác minh.
- Đội vận hành thực hành được tình huống timeout sau commit và reverse shadow đạt.

## 21. Checklist xử lý thông điệp mất phản hồi

- [ ] Xác nhận partner và source system.
- [ ] Thu message ID, correlation ID và business key đầy đủ.
- [ ] Phân biệt ACK kỹ thuật với business result.
- [ ] Đặt trạng thái UNKNOWN khi chưa rõ commit.
- [ ] Ngăn retry song song từ job và người dùng.
- [ ] Tra cứu chứng từ đích bằng nguồn authoritative.
- [ ] So sánh partner, sales organization, customer và payload.
- [ ] Chuẩn hóa dòng, số lượng, UoM và thứ tự trước khi so sánh.
- [ ] Nếu chứng từ đúng đã tồn tại, liên kết và trả lại số chứng từ cũ.
- [ ] Nếu query chưa có kết quả, kiểm tra read lag và consistency window.
- [ ] Không dùng PO number, message ID hoặc tổng tiền đơn lẻ làm khóa.
- [ ] Khác partner phải được xử lý như yêu cầu độc lập.
- [ ] Cùng key nhưng payload khác phải conflict/change, không create.
- [ ] Late response được lưu nhưng không tạo business outcome thứ hai.
- [ ] Lưu đầy đủ audit, retry decision và người thực hiện.
- [ ] Trả kết quả đúng partner qua endpoint đã xác minh.
- [ ] Bàn giao ca mọi yêu cầu UNKNOWN còn mở.

**Điểm cần ghi nhớ:** timeout là mất phản hồi, không phải bằng chứng giao dịch chưa được ghi nhận. Trước khi gửi lại, hãy tra cứu chứng từ tại hệ thống đích bằng business key đầy đủ, xác minh đúng đối tác và nội dung, rồi liên kết lần truyền mới với kết quả đã có. Retry cùng yêu cầu phải giữ một kết quả nghiệp vụ; đối tác khác phải được tách riêng; payload thay đổi phải đi qua quy trình conflict/change. Khi chưa xác minh được trạng thái, giữ UNKNOWN và tiếp tục điều tra thay vì gửi lại mù.

