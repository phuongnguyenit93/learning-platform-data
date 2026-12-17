# Phân biệt thông báo đã nhận tệp EDI với việc đối tác chấp nhận từng dòng đơn mua

## 1. Vì sao phải tách biên nhận tệp và kết quả nghiệp vụ?

Trong dự án **ERP_IMPLEMENTATION**, đơn mua có thể được gửi qua EDI từ hệ thống của đối tác tới ERP. Một tệp EDI có thể chứa thông tin đầu đơn và nhiều dòng hàng. Việc hệ thống trung gian hoặc cổng tích hợp xác nhận đã nhận được tệp chỉ chứng minh dữ liệu đã tới một điểm tiếp nhận. Nó chưa chứng minh tệp hợp lệ, từng dòng đã được ánh xạ, đối tác đã chấp nhận đơn hoặc ERP đã tạo chứng từ.

Để tránh hiểu nhầm, cần phân biệt ít nhất hai loại phản hồi:

- **Thông báo nhận tệp (transport/file acknowledgment):** xác nhận tệp hoặc thông điệp đã tới cổng tiếp nhận theo giao thức. Trong tình huống thực hành, ACK-12 lúc 10:00 chỉ xác nhận EDI-12 đã tới.
- **Phản hồi nghiệp vụ (business order response):** xác nhận kết quả kiểm tra và xử lý đơn mua, có thể ở cấp đầu đơn hoặc từng dòng. Trong tình huống thực hành, ORD-12 lúc 10:02 cho biết SO-8201 đã được tạo với dòng 10 được chấp nhận và dòng 20 bị từ chối.

Nếu người gửi coi ACK là bằng chứng đơn đã được chấp nhận, họ có thể ngừng theo dõi một dòng bị từ chối. Nếu người nhận coi việc tệp đã tới là hoàn tất, họ có thể bỏ sót lỗi mapping, thiếu hàng hoặc sai dữ liệu. Hệ thống phải biểu diễn riêng trạng thái truyền tải, trạng thái kiểm tra kỹ thuật và trạng thái nghiệp vụ.

Sau bài học, người học có thể:

1. Phân biệt biên nhận tệp, xác nhận kỹ thuật và phản hồi nghiệp vụ.
2. Xác định trạng thái ở cấp tệp, đầu đơn và từng dòng.
3. Thiết kế phản hồi chấp nhận toàn phần hoặc một phần theo hợp đồng interface.
4. Liên kết dòng bị từ chối với mã lỗi, owner và hành động khắc phục.
5. Gửi bù một dòng bị từ chối mà không tạo đơn hoặc dòng trùng.
6. Đối soát kết quả cuối cùng giữa đối tác và ERP bằng khóa nghiệp vụ và bằng chứng.

## 2. Phạm vi và thuật ngữ

### 2.1. Các cấp xử lý

| Cấp | Đối tượng | Câu hỏi cần trả lời | Ví dụ trạng thái |
|---|---|---|---|
| Truyền tải | File/message | Tệp đã tới điểm tiếp nhận chưa? | Received, Delivery failed |
| Kỹ thuật | Cấu trúc EDI/schema | Tệp có đọc được và đúng cấu trúc không? | Syntax accepted, Syntax rejected |
| Đầu đơn | PO header | Đơn có hợp lệ và có được tiếp nhận không? | Accepted, Rejected, Partially accepted |
| Dòng đơn | PO line | Dòng hàng nào được nhận, dòng nào bị từ chối? | Accepted, Rejected, Pending |
| Chứng từ ERP | Sales Order | ERP đã tạo hoặc cập nhật chứng từ nào? | Created, Updated, Not created |
| Vòng đời | Đơn hàng | Đơn còn cần bổ sung, sửa đổi hay hoàn tất? | Open, Partially fulfilled, Closed |

Một phản hồi ở cấp cao không nhất thiết chứng minh mọi cấp thấp hơn đã hoàn tất. Ví dụ, file được nhận có thể chứa một đầu đơn không hợp lệ; đầu đơn có thể được xử lý một phần; một dòng được chấp nhận có thể vẫn chưa được giao hàng.

### 2.2. Các thuật ngữ trong bài

- **EDI file:** tệp trao đổi dữ liệu điện tử theo cấu trúc và quy ước đã thỏa thuận.
- **PO:** Purchase Order, đơn mua ở phía đối tác gửi.
- **SO:** Sales Order, đơn bán được tạo ở phía SAP/ERP nhận trong tình huống này.
- **ACK:** thông báo nhận ở tầng truyền tải hoặc kỹ thuật theo định nghĩa của hợp đồng.
- **ORD response:** phản hồi nghiệp vụ về kết quả tiếp nhận đơn và từng dòng.
- **Partial acceptance:** chấp nhận một phần dòng trong đơn nếu interface và quy trình cho phép.
- **Supplement/addition:** thao tác bổ sung riêng phần dòng còn thiếu vào chứng từ đã có, theo hợp đồng được hai bên phê duyệt.

Tên ACK và ORD trong bài là tên phản hồi của tình huống mô phỏng. Dự án thật phải xác định chính xác loại thông điệp, tiêu chuẩn EDI, mã phản hồi và ý nghĩa của chúng trong hợp đồng tích hợp.

## 3. Hợp đồng trao đổi phải định nghĩa trước

Trước khi triển khai, hai bên cần thống nhất các câu hỏi sau:

1. ACK được phát khi file đã tới gateway, đã qua kiểm tra cấu trúc hay đã được đưa vào hàng đợi?
2. ACK có chứa kết quả nghiệp vụ không, hay chỉ xác nhận tiếp nhận?
3. Phản hồi ORD có được gửi riêng sau ACK không?
4. ORD trả kết quả ở cấp đầu đơn, từng dòng hay cả hai?
5. Có cho phép chấp nhận một phần không?
6. Nếu một dòng lỗi, các dòng hợp lệ có được tạo thành đơn không?
7. Nếu không hỗ trợ partial acceptance, cả đơn có bị từ chối và không tạo chứng từ không?
8. Gửi bù dòng bị từ chối dùng thao tác bổ sung, phiên bản mới hay phải gửi lại toàn đơn?
9. Khóa nào nhận diện yêu cầu tạo đơn, từng dòng và lần bổ sung?
10. Khi phản hồi bị mất hoặc đến muộn, bên gửi phải tra cứu ở đâu?

Các quy tắc này phải nằm trong data contract và tài liệu vận hành. Không để nhóm phát triển tự suy diễn rằng nhận file đồng nghĩa nhận đơn.

### 3.1. Hai chính sách xử lý cần phân biệt

| Chính sách | Khi một dòng không hợp lệ | Kết quả |
|---|---|---|
| **Partial acceptance được hỗ trợ** | Dòng hợp lệ có thể được chấp nhận, dòng lỗi bị từ chối riêng. | Đơn được tạo hoặc cập nhật với trạng thái một phần; phản hồi chỉ rõ từng dòng. |
| **All-or-nothing / nguyên đơn** | Chỉ cần một dòng không hợp lệ thì toàn bộ đơn bị từ chối. | Không tạo chứng từ đơn hàng; phản hồi nêu lỗi ở cấp đơn và/hoặc dòng. |

Không được tự chuyển từ all-or-nothing sang partial acceptance vì tiện xử lý. Thay đổi chính sách ảnh hưởng tới nghĩa vụ mua bán, đối soát và khả năng tiếp tục xử lý của hai bên; phải có phê duyệt và kiểm thử.

## 4. Định danh yêu cầu và từng dòng

### 4.1. Không dùng một trường làm khóa duy nhất

Trong tình huống thực hành, khóa yêu cầu tạo đơn gồm:

- Hệ thống nguồn: EXT.
- Đối tác gửi.
- Tổ chức bán: VN01.
- Loại thao tác: tạo.
- Số PO.

Mã thông điệp phân biệt từng lần truyền, không thay thế khóa nghiệp vụ. Số PO có thể được dùng lại giữa các đối tác; mã message thay đổi khi gửi lại; tổng tiền có thể giống nhau ở hai đơn khác nhau. Vì vậy, không dùng riêng số PO, mã thông điệp hoặc tổng tiền làm khóa.

### 4.2. Khóa nghiệp vụ của yêu cầu

Khóa tạo đơn cần xác định duy nhất ý định tạo một đơn trong phạm vi đã thỏa thuận. Có thể biểu diễn khái niệm:

~~~text
Request key = Source system + Partner + Sales organization + Operation type + PO number
~~~

Với bài tập:

- Đối tác A, tổ chức bán VN01, PO-4711 tạo một yêu cầu của A.
- Đối tác B, tổ chức bán VN01, cũng dùng PO-4711 nhưng phải tạo một yêu cầu độc lập của B.
- Vì đối tác là thành phần khóa, hai yêu cầu không được trỏ vào cùng một đơn.

### 4.3. Khóa dòng

Mỗi dòng cần một định danh ổn định trong phạm vi đơn, chẳng hạn:

~~~text
Line key = Request key + PO line number
~~~

Trong tình huống, dòng 10 là mặt hàng M1; dòng 20 là mặt hàng M2. Khi gửi bù dòng 20, hệ thống phải nhận ra đây là dòng 20 của đúng yêu cầu/đơn ban đầu, không phải một dòng mới độc lập không liên quan.

### 4.4. Khóa lần truyền và correlation

Mỗi lần truyền có message ID riêng để truy vết:

| Thuộc tính | Ý nghĩa |
|---|---|
| Request/business key | Nhận diện ý định nghiệp vụ tạo đơn. |
| Message ID | Nhận diện một lần truyền cụ thể. |
| Line key | Nhận diện dòng trong đơn. |
| Supplement ID | Nhận diện một yêu cầu bổ sung dòng bị từ chối. |
| Correlation ID | Nối log và phản hồi qua các hệ thống. |
| ERP document ID | Định danh chứng từ thực tế được tạo ở đích. |

Một request có thể có nhiều message ID do retry. Mỗi lần retry không được tạo một business key mới nếu nội dung vẫn là cùng ý định tạo đơn.

## 5. So sánh ACK và phản hồi nghiệp vụ ORD

### 5.1. Ma trận ý nghĩa

| Tiêu chí | ACK nhận tệp | ORD phản hồi nghiệp vụ |
|---|---|---|
| Thời điểm | Sau khi tệp tới điểm tiếp nhận theo hợp đồng. | Sau khi hệ thống xử lý kiểm tra nghiệp vụ. |
| Đối tượng xác nhận | File/message. | PO, SO và từng dòng. |
| Bằng chứng | File ID, message ID, thời điểm nhận, trạng thái tiếp nhận. | Số SO, kết quả header, line number, mã hàng, số lượng, giá trị và lỗi. |
| Điều ACK chứng minh | Tệp đã tới điểm tiếp nhận. | Dòng/đơn được chấp nhận, từ chối hoặc xử lý một phần. |
| Điều ACK không chứng minh | Không chứng minh mapping đúng, đơn được tạo hay dòng được chấp nhận. | Không mặc nhiên chứng minh giao hàng hoặc thanh toán đã hoàn tất. |
| Hành động của sender | Theo dõi phản hồi nghiệp vụ nếu contract yêu cầu. | Cập nhật trạng thái từng dòng và xử lý phần bị từ chối. |

### 5.2. Trạng thái phải được lưu riêng

Không dùng một trường status duy nhất cho toàn bộ quy trình. Một mô hình theo dõi có thể có:

- File receipt status.
- EDI validation status.
- Order business status.
- Line-level status.
- ERP document status.
- Reconciliation status.

Ví dụ, sau ACK-12:

| Cấp | Trạng thái |
|---|---|
| File | Received |
| Cấu trúc | Đang chờ hoặc đã qua bước kiểm tra kỹ thuật theo kết quả thực tế |
| Đầu đơn | Chưa có kết luận nghiệp vụ |
| Dòng 10 | Chưa có kết luận nghiệp vụ |
| Dòng 20 | Chưa có kết luận nghiệp vụ |
| ERP document | Chưa được xác nhận đã tạo |

Không suy ra trạng thái kỹ thuật hoặc nghiệp vụ từ ACK nếu nội dung ACK không cam kết các kết quả đó.

## 6. Tình huống thực hành EDI-12 và PO-4712

Nhánh thực hành này là một ca độc lập, dùng để kiểm tra partial acceptance. Không cộng kết quả với ca tạo đơn khác hoặc các nhánh thử độc lập khác.

### 6.1. Dữ kiện đơn hàng

Môi trường mô phỏng, giờ Việt Nam ngày 18/06/2026. Đối tác gửi đơn mua tới công ty bán VN01. Ở phía SAP, kết quả là đơn bán.

| PO line | Mã hàng | Số lượng | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
| 10 | M1 | 3 chiếc | 100.000 đồng | 300.000 đồng |
| 20 | M2 | 5 chiếc | 80.000 đồng | 400.000 đồng |
| **Tổng** | | **8 chiếc** | | **700.000 đồng** |

Không có thuế trong tình huống này. So sánh nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

### 6.2. Diễn biến và kết quả

| Giờ Việt Nam | Sự kiện | Kết quả mong đợi |
|---|---|---|
| 10:00 | Đối tác gửi EDI-12 chứa PO-4712; hệ thống trả ACK-12. | ACK chỉ xác nhận tệp đã tới. |
| 10:02 | Hệ thống trả ORD-12. | SO-8201 có dòng 10 được chấp nhận trị giá 300.000; dòng 20 bị từ chối do thiếu ánh xạ M2. |
| 10:10 | Sửa mapping M2 và gửi bù riêng dòng 20 trị giá 400.000 vào SO-8201. | Bổ sung đúng dòng 20 vào chứng từ hiện có. |
| Sau đó | Phát lại cùng mã bổ sung. | Không tạo dòng thứ ba; kết quả vẫn chỉ có một dòng 20. |

Kết quả cuối:

- Có đúng một đơn bán: SO-8201.
- Dòng 10: M1, 3 chiếc, 300.000 đồng.
- Dòng 20: M2, 5 chiếc, 400.000 đồng.
- Tổng đơn: 8 chiếc, 700.000 đồng.
- Không có dòng trùng và không có đơn thứ hai do gửi bù.

### 6.3. Ý nghĩa của hai phản hồi

ACK-12 lúc 10:00 không xác nhận SO-8201, không xác nhận dòng 10 hay dòng 20. Chỉ đến ORD-12 lúc 10:02, bên gửi mới biết:

- Đích đã tạo SO-8201.
- Dòng 10 được chấp nhận.
- Dòng 20 bị từ chối do thiếu mapping M2.

Nếu bên gửi chỉ lưu ACK-12 rồi đóng yêu cầu, dòng 20 có thể bị bỏ quên. Nếu bên nhận chỉ trả một trạng thái “Success” ở cấp file, đối tác không biết phần nào cần sửa.

## 7. Thiết kế ORD response ở cấp đầu đơn và dòng

### 7.1. Trường phản hồi tối thiểu

Phản hồi nghiệp vụ nên bao gồm:

| Nhóm | Trường cần có |
|---|---|
| Liên kết yêu cầu | Source system, partner, sales organization, PO number, request key. |
| Liên kết truyền tải | Message ID gốc, correlation ID, thời điểm nhận và xử lý. |
| Kết quả đầu đơn | Accepted, Rejected hoặc Partially accepted. |
| Chứng từ đích | ERP/SAP document number, ví dụ SO-8201, nếu đã tạo. |
| Kết quả từng dòng | PO line number, item, quantity, UOM, amount và line status. |
| Lỗi | Reason code, mô tả, trường/mapping lỗi và khả năng khắc phục. |
| Hành động tiếp theo | Resubmit whole order, supplement line, sửa dữ liệu hoặc liên hệ hỗ trợ. |
| Version | Schema version và phiên bản xử lý nếu có. |

### 7.2. Ví dụ phản hồi minh họa

~~~json
{
  "responseId": "ORD-12",
  "correlationId": "COR-12",
  "sourceSystem": "EXT",
  "partner": "A",
  "salesOrganization": "VN01",
  "purchaseOrder": "PO-4712",
  "orderStatus": "PARTIALLY_ACCEPTED",
  "erpSalesOrder": "SO-8201",
  "lines": [
    {
      "lineNumber": "10",
      "item": "M1",
      "quantity": 3,
      "uom": "EA",
      "amount": 300000,
      "status": "ACCEPTED"
    },
    {
      "lineNumber": "20",
      "item": "M2",
      "quantity": 5,
      "uom": "EA",
      "amount": 400000,
      "status": "REJECTED",
      "reasonCode": "ITEM_MAPPING_MISSING"
    }
  ]
}
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của một sản phẩm cụ thể. Hợp đồng thật phải quy định kiểu dữ liệu, độ dài, enum, encoding, quy tắc null, đơn vị và cách xác thực chữ ký/thông điệp.

### 7.3. Không làm mất ngữ cảnh dòng

Một lỗi ở dòng 20 phải được trả về đúng line number và item. Không chỉ trả “PO rejected” nếu dòng 10 đã được chấp nhận và SO-8201 đã tồn tại. Ngược lại, nếu chính sách all-or-nothing áp dụng thì phải trả rõ toàn đơn bị từ chối và không có chứng từ đích.

## 8. Workflow xử lý partial acceptance

### 8.1. Trình tự nghiệp vụ

1. Nhận file và tạo file receipt record.
2. Trả ACK theo đúng nghĩa đã định nghĩa trong contract.
3. Kiểm tra cấu trúc, sender identity, tổ chức bán và khóa yêu cầu.
4. Kiểm tra mapping và validation từng dòng.
5. Xác định policy partial acceptance hay all-or-nothing.
6. Nếu partial được hỗ trợ, tạo SO với dòng hợp lệ và lưu trạng thái dòng lỗi.
7. Trả ORD response với document number và kết quả từng dòng.
8. Bên gửi cập nhật trạng thái, mở công việc xử lý cho dòng bị từ chối.
9. Sau khi sửa mapping, gửi supplement đúng dòng và đúng SO.
10. Bên nhận kiểm tra khóa bổ sung, áp dụng đúng một lần và trả kết quả.
11. Hai bên đối soát số dòng và giá trị cuối cùng.

### 8.2. Sơ đồ luồng

~~~mermaid
sequenceDiagram
    participant P as Đối tác gửi
    participant G as EDI Gateway
    participant I as Integration
    participant E as ERP/SAP
    P->>G: Gửi EDI-12 / PO-4712
    G-->>P: ACK-12 - đã nhận tệp
    G->>I: Chuyển tệp đã nhận
    I->>I: Validate cấu trúc và khóa
    I->>E: Xử lý các dòng hợp lệ
    E-->>I: SO-8201, line 10 accepted
    I-->>P: ORD-12: line 10 accepted, line 20 rejected
    Note over P: Sửa mapping M2
    P->>G: Gửi supplement line 20
    G->>I: Chuyển supplement
    I->>E: Bổ sung line 20 vào SO-8201
    E-->>I: Xác nhận line 20 đã thêm
    I-->>P: Phản hồi supplement thành công
    P->>G: Replay cùng supplement ID
    G->>I: Phát lại
    I->>I: Tra cứu idempotency / line state
    I-->>P: Trả lại kết quả đã có
~~~

## 9. Gửi bù dòng bị từ chối

### 9.1. Điều kiện trước khi gửi bù

Trước khi gửi dòng 20, bên gửi cần:

- Đã nhận ORD-12 và xác nhận SO-8201 là chứng từ đích.
- Đã xác định chính xác lỗi là thiếu ánh xạ M2.
- Đã sửa và kiểm tra mapping M2 theo danh mục được phê duyệt.
- Đã xác minh dòng 20 chưa được chấp nhận hoặc thêm vào SO-8201.
- Đã có quyền và quy trình cho phép bổ sung dòng vào đơn hiện có.
- Đã tạo định danh supplement ổn định gắn với request key và line 20.

Không gửi lại toàn bộ PO như một đơn mới nếu dòng 10 đã được chấp nhận và đã có SO-8201. Việc gửi lại toàn đơn có thể tạo SO thứ hai hoặc nhân đôi dòng 10.

### 9.2. Nội dung gửi bù

Supplement phải chứa đủ thông tin để xác định:

1. Đơn gốc: đối tác A, VN01, PO-4712 và SO-8201.
2. Dòng cần bổ sung: line 20.
3. Mã hàng M2 và mapping đã sửa.
4. Số lượng 5 chiếc, đơn giá 80.000 đồng, giá trị 400.000 đồng.
5. Supplement ID/message ID và correlation ID.
6. Tham chiếu tới ORD-12 hoặc kết quả từ chối ban đầu.
7. Loại thao tác: bổ sung dòng đã bị từ chối, không phải tạo đơn mới.

### 9.3. Kết quả sau bổ sung

Bên nhận cần xác nhận:

- Supplement trỏ đúng SO-8201.
- Dòng 20 chưa tồn tại ở trạng thái accepted trước khi thêm.
- Mapping M2 hợp lệ.
- Số lượng, đơn giá và giá trị đúng.
- Dòng được thêm đúng một lần.
- Trạng thái đơn chuyển từ Partially accepted sang Accepted/Complete theo định nghĩa contract.
- Phản hồi gửi về đúng đối tác A và đúng đường trả kết quả đã xác minh.

Không đánh dấu đơn hoàn tất chỉ vì supplement được nhận ở gateway. Cần phản hồi nghiệp vụ cho biết dòng 20 đã được áp dụng vào SO-8201.

## 10. Idempotency và chống thêm dòng trùng

### 10.1. Khóa cho thao tác bổ sung

Một thiết kế tham khảo:

~~~text
Supplement key = Request key + ERP order reference + PO line number + supplement operation
~~~

Message ID của mỗi lần truyền có thể khác, nhưng cùng một supplement nghiệp vụ phải giữ cùng khóa idempotency. Nếu cùng supplement được phát lại, bên nhận tra cứu trạng thái đã xử lý và trả lại kết quả cũ.

### 10.2. Kiểm tra trước khi thêm dòng

Trước khi tạo dòng:

1. Tra cứu SO-8201 theo request key và ERP document reference.
2. Tra cứu line 20 theo PO line number và supplement key.
3. Nếu line 20 đã được thêm với đúng nội dung, không tạo lại; trả kết quả đã xử lý.
4. Nếu line 20 đã tồn tại nhưng nội dung khác, đưa vào xung đột và yêu cầu xử lý có thẩm quyền.
5. Nếu chưa có line 20 và mapping hợp lệ, thực hiện bổ sung trong transaction phù hợp.
6. Lưu kết quả, target line ID và trạng thái supplement.

### 10.3. Không dùng mã thông điệp thay khóa nghiệp vụ

Nếu mỗi lần retry có message ID mới và hệ thống chỉ chống trùng theo message ID, cùng một dòng có thể được thêm nhiều lần. Cần phân biệt:

- Message ID: một lần truyền.
- Supplement ID/idempotency key: một ý định bổ sung.
- PO line number: dòng nghiệp vụ.
- ERP order/line ID: đối tượng đích đã tạo.

## 11. Xử lý phản hồi đến muộn và trạng thái chưa rõ

Có thể xảy ra trường hợp bên nhận đã tạo đơn nhưng phản hồi ORD bị mất hoặc đến muộn. Khi đó:

- Bên gửi giữ trạng thái Pending business result, không tự kết luận thất bại.
- Dùng request key, correlation ID và PO number để truy vấn trạng thái.
- Bên nhận trả lại document number và kết quả line-level đã lưu.
- Nếu gửi lại cùng request, hệ thống tra cứu và liên kết với chứng từ hiện có.
- Nếu phản hồi cũ đến sau phản hồi mới, không làm lùi trạng thái đã xác nhận.

Nếu không kiểm chứng được trạng thái tại đích, giữ yêu cầu chờ đối chiếu. Không mặc định đã thất bại và tạo đơn mới.

## 12. Khi nào phải dùng chính sách nguyên đơn?

Không phải mọi interface đều hỗ trợ partial acceptance. Có thể vì quy định nghiệp vụ, ràng buộc ERP hoặc hợp đồng thương mại yêu cầu toàn bộ PO được chấp nhận cùng nhau.

Khi contract yêu cầu nguyên đơn:

1. Validate tất cả dòng trước khi tạo chứng từ.
2. Nếu bất kỳ dòng bắt buộc nào không hợp lệ, từ chối toàn đơn.
3. Không tạo SO hoặc dòng đơn một phần.
4. ORD response nêu rõ lỗi ở dòng 20 và trạng thái đầu đơn Rejected.
5. Bên gửi sửa dữ liệu/mapping và gửi lại theo quy trình tạo mới hoặc phiên bản mới được quy định.
6. Chống trùng bằng request key và version; không tạo hai đơn cho cùng ý định nghiệp vụ.

Trong trường hợp này, không được áp dụng quy trình supplement line 20 vào SO-8201 vì SO-8201 không được tạo. Quy trình all-or-nothing phải có test riêng và không được trộn kết quả với nhánh partial acceptance.

## 13. Đối soát sau khi xử lý

### 13.1. Đối soát theo dòng

| PO | SO | Dòng | Mã hàng | Số lượng | Giá trị | Trạng thái cuối |
|---|---|---:|---|---:|---:|---|
| PO-4712 | SO-8201 | 10 | M1 | 3 | 300.000 | Accepted |
| PO-4712 | SO-8201 | 20 | M2 | 5 | 400.000 | Accepted after supplement |
| **Tổng** | **Một SO** | **2 dòng** | | **8** | **700.000** | **Hoàn tất tiếp nhận** |

### 13.2. Đối soát theo lần truyền

| Message/Response | Mục đích | Trạng thái cần lưu |
|---|---|---|
| EDI-12 | Tệp đơn mua PO-4712 | Đã gửi/đã nhận |
| ACK-12 | Xác nhận tệp tới | Received at 10:00 |
| ORD-12 | Kết quả nghiệp vụ từng dòng | Line 10 accepted; line 20 rejected |
| Supplement line 20 | Gửi bù dòng bị từ chối | Đã gửi, đã xử lý hoặc đang chờ |
| Phản hồi supplement | Xác nhận dòng 20 đã được thêm | Accepted/Processed |
| Replay supplement | Phát lại cùng ý định bổ sung | Trả lại kết quả cũ, không tạo dòng mới |

### 13.3. Điều kiện đóng yêu cầu

Chỉ đóng yêu cầu khi:

- Có phản hồi nghiệp vụ cuối cùng cho cả hai dòng.
- SO-8201 có đúng hai dòng với số lượng và giá trị mong đợi.
- Không có đơn thứ hai hoặc dòng thứ ba do retry.
- Đối tác nhận được phản hồi qua đúng kênh đã xác minh.
- Trạng thái ACK, ORD, supplement và ERP document được liên kết bằng khóa/correlation.
- Hai bên xác nhận số liệu cuối và lưu bằng chứng.

## 14. Kiểm thử tích hợp

### 14.1. Bộ test chính cho nhánh partial acceptance

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| EDI-PA-01 | Gửi EDI-12 hợp lệ về cấu trúc. | ACK-12 xác nhận tệp tới; chưa kết luận đơn được chấp nhận. |
| EDI-PA-02 | Dòng 10 có mapping, dòng 20 thiếu mapping M2. | ORD-12 nêu SO-8201, line 10 accepted, line 20 rejected. |
| EDI-PA-03 | Gửi bù line 20 sau khi sửa mapping. | Line 20 được thêm đúng một lần vào SO-8201. |
| EDI-PA-04 | Phát lại cùng supplement. | Trả kết quả đã có; không tạo dòng thứ ba. |
| EDI-PA-05 | ACK đến nhưng ORD bị trễ. | Sender giữ trạng thái chờ, tra cứu theo request key; không tạo đơn mới. |
| EDI-PA-06 | ORD đến muộn sau khi trạng thái đã được xác nhận. | Lưu lịch sử nhưng không làm lùi trạng thái hiện tại. |
| EDI-PA-07 | Supplement trỏ nhầm SO hoặc đối tác. | Bị từ chối; không cập nhật đơn của đối tác khác. |
| EDI-PA-08 | Cùng supplement key nhưng số lượng/giá trị khác. | Xung đột; không ghi đè tự động. |
| EDI-PA-09 | Đối tác B dùng cùng số PO với A. | Khóa đối tác tách biệt; không trả SO-8201 của A cho B. |
| EDI-PA-10 | Contract all-or-nothing với cùng lỗi M2. | Không tạo SO một phần; toàn đơn bị từ chối theo contract. |

### 14.2. Bằng chứng cần lưu

- File ID, checksum, message ID và thời điểm nhận.
- ACK-12 và định nghĩa chính xác của ACK trong contract.
- Validation result và mapping version tại thời điểm xử lý.
- ORD-12 với document number và kết quả từng dòng.
- Log tạo SO-8201 và line ID của dòng 10.
- Log sửa mapping M2, người phê duyệt và thời điểm.
- Supplement ID, payload, correlation ID và line 20 target ID.
- Log replay chứng minh không tạo dòng thứ ba.
- Báo cáo đối soát cuối cùng theo PO/SO/line/quantity/value.

Không ghi dữ liệu nhạy cảm không cần thiết vào log. Bằng chứng phải đủ truy vết nhưng tuân thủ phân loại dữ liệu và chính sách lưu trữ.

## 15. Trách nhiệm hai phía khi một dòng bị từ chối

| Công việc | Bên gửi/đối tác | Bên nhận/ERP | Owner phối hợp |
|---|---|---|---|
| Kiểm tra ACK | Theo dõi file đã tới và lưu message ID. | Phát ACK đúng nghĩa và lưu file receipt. | Integration owner |
| Xác nhận kết quả dòng | Đọc ORD, cập nhật trạng thái từng dòng. | Trả kết quả từng dòng, reason code và SO number. | E2E interface owner |
| Sửa mapping M2 | Cung cấp mã hàng đúng và xác nhận master phía mình. | Xác nhận mã M2 có trong mapping/danh mục đích. | Master data owner hai phía |
| Gửi supplement | Gửi đúng line 20, SO reference và supplement key. | Kiểm tra và thêm đúng một lần. | Integration owner |
| Đối soát | Xác nhận PO gửi và kết quả nhận. | Xác nhận SO và line item cuối. | Process owner hai phía |
| Đóng sự cố | Xác nhận đối tác đã nhận phản hồi cuối. | Xác nhận không còn pending/reject chưa xử lý. | End-to-end owner |

Không yêu cầu bên nhận tự đoán mã hàng hoặc tự sửa dữ liệu nguồn. Cũng không để bên gửi tự coi dòng bị từ chối là đã được chấp nhận chỉ vì tệp có ACK.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi ACK là chấp nhận đơn | Dòng bị từ chối bị bỏ quên. | Tách file receipt và business response. |
| Chỉ trả trạng thái ở cấp đầu đơn | Không biết dòng nào thành công hoặc lỗi. | ORD có kết quả từng line. |
| Gửi lại toàn PO sau partial acceptance | Tạo đơn hoặc dòng trùng. | Gửi supplement gắn với SO và line key. |
| Dùng message ID làm khóa nghiệp vụ | Retry với ID mới tạo tác động lặp. | Dùng request key và idempotency key ổn định. |
| Không xác định policy partial/all-or-nothing | Hai bên xử lý cùng tệp theo hai cách khác nhau. | Ghi policy trong contract và test cả nhánh áp dụng. |
| Chỉ kiểm tra file đến gateway | Không biết ERP đã tạo chứng từ hay chưa. | Tra cứu business result và document reference. |
| Bỏ qua phản hồi đến muộn | Trạng thái bị lùi hoặc tạo lại đơn. | Lưu lịch sử và áp dụng quy tắc version/state transition. |
| Gửi supplement không có SO reference | Dòng bù có thể vào sai đơn. | Bắt buộc liên kết request key, SO và line number. |
| Replay mà không kiểm tra trạng thái dòng | Tạo dòng thứ ba. | Idempotency và kiểm tra line tồn tại trước khi thêm. |

## 17. Bài tập thực hành

Đối tác gửi EDI-12 chứa PO-4712 tới công ty bán VN01 trong môi trường mô phỏng ngày 18/06/2026, giờ Việt Nam. Đơn có hai dòng:

- Dòng 10: M1, 3 chiếc × 100.000 đồng = 300.000 đồng.
- Dòng 20: M2, 5 chiếc × 80.000 đồng = 400.000 đồng.
- Tổng: 8 chiếc, 700.000 đồng, không thuế.

Lúc 10:00, đối tác nhận ACK-12. Lúc 10:02, ORD-12 trả SO-8201, dòng 10 accepted, dòng 20 rejected do thiếu mapping M2. Lúc 10:10, sau khi sửa mapping, đối tác gửi bù riêng dòng 20 vào SO-8201. Sau đó, đối tác phát lại cùng mã bổ sung.

**Yêu cầu:**

1. Giải thích ACK-12 chứng minh điều gì và không chứng minh điều gì.
2. Lập trạng thái ở cấp file, đầu đơn, từng dòng và chứng từ sau mỗi mốc.
3. Xác định khóa yêu cầu, khóa dòng, message ID và supplement key.
4. Nêu dữ liệu bắt buộc trong ORD-12.
5. Mô tả cách gửi bù dòng 20 và ngăn tạo dòng thứ ba khi replay.
6. Tính số dòng, số lượng và giá trị cuối cùng của SO-8201.
7. Nếu contract yêu cầu all-or-nothing, kết quả ở 10:02 phải khác thế nào?

### 17.1. Hướng tự đối chiếu

| Mốc | Trạng thái đúng |
|---|---|
| 10:00 ACK-12 | File đã tới điểm tiếp nhận; chưa kết luận đơn/dòng được chấp nhận. |
| 10:02 ORD-12 | SO-8201 được tạo theo policy partial; line 10 accepted 300.000; line 20 rejected do thiếu M2 mapping. |
| 10:10 supplement | Bổ sung line 20, 5 chiếc, 400.000 vào SO-8201 sau khi mapping hợp lệ. |
| Replay | Tra cứu cùng supplement key và line state; trả lại kết quả, không thêm dòng. |
| Cuối cùng | Một SO, hai dòng, 8 chiếc, tổng 700.000 đồng. |

Nếu contract all-or-nothing, dòng 20 lỗi khiến toàn bộ PO bị từ chối và không tạo SO một phần. Khi đó không được gửi supplement vào SO-8201 vì chứng từ này không tồn tại; phải sửa và gửi lại theo quy trình tạo đơn được hợp đồng quy định.

## 18. Checklist nghiệm thu EDI acknowledgment và line response

### Hợp đồng và định danh

- [ ] Đã định nghĩa ACK xác nhận file tới, kỹ thuật hay nghiệp vụ.
- [ ] Đã định nghĩa ORD response và trạng thái ở cấp header/line.
- [ ] Đã chốt partial acceptance hay all-or-nothing.
- [ ] Request key gồm đủ nguồn, đối tác, tổ chức bán, thao tác và số PO.
- [ ] Có line key, message ID, supplement ID và correlation ID riêng.

### Xử lý và phản hồi

- [ ] ACK không bị hiểu là đơn đã được chấp nhận.
- [ ] ORD có số chứng từ đích và kết quả từng dòng.
- [ ] Dòng bị từ chối có reason code, owner và hành động tiếp theo.
- [ ] Supplement liên kết đúng SO, PO line và nội dung đã sửa.
- [ ] Replay cùng supplement không tạo thêm dòng.
- [ ] Phản hồi đến muộn không làm lùi trạng thái đã xác nhận.
- [ ] Đường trả kết quả khớp hồ sơ đối tác đã xác minh.

### Đối soát và vận hành

- [ ] Có báo cáo số dòng, số lượng và giá trị ở nguồn/đích.
- [ ] Có log file receipt, ACK, ORD, supplement và replay.
- [ ] Có test timeout, mapping lỗi, partial, duplicate và all-or-nothing.
- [ ] Có quy trình tra cứu khi không xác định được trạng thái tại đích.
- [ ] Hai owner xác nhận kết quả cuối trước khi đóng yêu cầu.

**Đầu ra cần đạt:** hợp đồng interface phân biệt rõ ACK nhận tệp và ORD phản hồi nghiệp vụ, trạng thái được theo dõi ở cấp đầu đơn và từng dòng, quy trình partial acceptance/supplement được phê duyệt, khóa chống trùng ổn định và báo cáo đối soát chứng minh một đơn có đúng các dòng được chấp nhận. Khi đó, việc gửi lại một dòng lỗi có thể hoàn tất đơn mà không tạo chứng từ hoặc dòng trùng.
