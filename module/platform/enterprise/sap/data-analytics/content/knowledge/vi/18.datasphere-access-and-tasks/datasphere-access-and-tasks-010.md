# Bàn giao nhật ký chạy và ma trận quyền cho vận hành

> **Trọng tâm bài học:** Thiết kế một hồ sơ nối đúng root/child, ảnh chứng từ và ma trận quyền để ca trực kế tiếp kiểm lại được từng kết luận.
> **Nguyên tắc cốt lõi:** Đối chiếu riêng ba cổng kỹ thuật, dữ liệu và quyền; giữ bằng chứng thiếu ở trạng thái HOLD/UNKNOWN, không biến log Completed hoặc PASS của fixture thành quyền phát hành SAP thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Liên kết root, child log, attempt, definition và data cut trong một chỉ mục bàn giao không xóa lịch sử lỗi.
2. Đối soát đủ 12 khóa C17, payload và tổng theo currency, kể cả chứng từ 0 và sai lệch bù tổng.
3. Phân biệt quyền chức năng vận hành với quyền dòng nghiệp vụ bằng ma trận persona–scope được duyệt.
4. Kiểm chứng observation theo P1/P2 và đúng consumer route mà không suy từ số tiền sang tính đúng của quyền.
5. Thiết kế chỉ mục theo allowlist, tách audience của log thô, bằng chứng đối soát và bản ca trực.
6. Lập phiếu tiếp quản có owner, điều kiện xem lại và quyết định HOLD rõ ràng khi thiếu bằng chứng runtime.

Một ca trực không thể tiếp quản sản phẩm dữ liệu chỉ từ câu “chain đã xanh, quyền giống lần trước”. Người nhận cần biết chính xác ảnh nguồn nào đang được phục vụ, lần chạy nào tạo ra nó, những nhánh nào đã thất bại hoặc được thử lại, ai được thấy từng phạm vi và khi nào phải giữ cổng sử dụng dữ liệu. Một gói bàn giao tốt giúp người khác tự kiểm tra kết luận; nó không buộc họ tin vào người tạo ảnh chụp màn hình.

Bài thuộc chương **Quyền và tác vụ Datasphere** của module **SAP_DATA_ANALYTICS**. Mạch học là theo dấu chứng từ SAP qua nạp, biến đổi, mô hình và quyền đến báo cáo. Ở đây, nhiệm vụ không phải cấu hình toàn bộ hệ thống giám sát hay dạy lại quản trị tài khoản. Nhiệm vụ là tạo một **hồ sơ vận hành có thể kiểm chứng** từ log, kết quả đối soát và ma trận quyền đã được người có thẩm quyền chốt.

**Phạm vi thực hành:** Tất cả object, persona, log, mã hồ sơ, chứng từ và giá trị trong bài là tổng hợp. Oracle chỉ xử lý mảng và đối tượng JavaScript trong bộ nhớ. Không kết nối SAP, không chạy chain, không đổi lịch/quyền, không xuất dữ liệu, không gửi thông báo hoặc tạo ticket thật. Các bước giao diện chỉ là blueprint để người có quyền xác định bằng chứng còn thiếu; không phải xác nhận môi trường thật đã được kiểm.

## 1. Định nghĩa thứ thực sự được bàn giao

### 1.1 Bốn câu hỏi của ca trực kế tiếp

Trước khi chọn định dạng tài liệu, hãy viết bốn câu hỏi mà ca trực phải trả lời được:

1. **Đang phục vụ cái gì?** Tên kỹ thuật, space, phiên bản runtime, data cut, kỳ và grain của sản phẩm.
2. **Vì sao tin dữ liệu đó?** Expected độc lập, kết quả thiếu/thừa/lặp/sai payload, tổng theo currency và bằng chứng nhánh chạy.
3. **Ai được làm gì và được xem gì?** Quyền chức năng vận hành tách khỏi quyền dòng nghiệp vụ, gắn policy và persona đã duyệt.
4. **Khi điều kiện thay đổi thì làm gì?** Chủ xử lý, cổng HOLD/UNKNOWN, phạm vi đề xuất phục hồi, bằng chứng cần bổ sung và người được quyết định.

Không cần dồn tất cả bằng chứng thô vào một tệp. Một hồ sơ chỉ mục gọn, trỏ tới vị trí được phép truy cập, có thể an toàn và hữu ích hơn một bản ZIP chứa mọi log, truy vấn và dữ liệu khách hàng. Người nhận chỉ mở phần cần cho nhiệm vụ và nằm trong phạm vi quyền của họ.

### 1.2 Ba loại kết luận không được gộp

| Cổng | Câu hỏi | Ví dụ đạt trong fixture | Không chứng minh được |
|---|---|---|---|
| Kỹ thuật | Đúng object/run và các tiền nhiệm bắt buộc đã kết thúc phù hợp? | Nhánh I thử lại có log con mới; F chạy sau H/I/M | Tập đích đủ mọi chứng từ |
| Dữ liệu | Tập đích đúng snapshot, khóa, payload và đơn vị? | 12 khóa khớp expected, tổng riêng VND/USD | Người xem thực nhận đúng phạm vi quyền |
| Quyền và bàn giao | Đúng persona, policy, route và audience nhận bằng chứng? | U-A nhận đúng năm khóa; operator chỉ nhận chỉ mục an toàn | Hiệu lực DAC, consent, lưu giữ hoặc consumer SAP thật |

Cổng thứ nhất đạt nhưng cổng thứ hai chưa đạt thì candidate chưa sẵn sàng cho báo cáo. Hai cổng đầu đạt nhưng bằng chứng quyền dùng policy cũ thì cũng chưa được bàn giao như sản phẩm đã nghiệm thu. Một lỗi truy vấn không được diễn giải thành “không có dữ liệu ngoài quyền”.

Trong bài, `PASS_FIXTURE` chỉ chứng nhận các giả định và phép tính của bộ dữ liệu tổng hợp. Phần SAP runtime luôn là `NOT_EXECUTED`; quyết định phát hành thật chưa có bằng chứng nên giữ `HOLD_RUNTIME`. Đừng đổi nhãn này chỉ vì oracle đã in PASS.

### 1.3 Tách quyết định được nhận hồ sơ khỏi quyền hành động

Ca trực có thể xác nhận đã nhận tài liệu đầy đủ mà chưa có quyền chạy lại chain. Người duyệt quyền có thể chấp thuận policy nhưng không có trách nhiệm ký số kế toán. Người vận hành có thể đọc trạng thái tác vụ nhưng không được xem chi tiết doanh thu toàn công ty.

Vì vậy, phiếu bàn giao nên có ít nhất ba trường riêng:

- `handoverAcceptance`: người nhận xác nhận tài liệu có thể đọc và tìm được bằng chứng trong quyền của họ.
- `dataAcceptance`: chủ dữ liệu xác nhận tập chứng từ và công thức tại cut đã chốt.
- `releaseDecision`: người có thẩm quyền quyết định cho consumer dùng phiên bản nào, sau khi đủ tất cả cổng.

Các trường này là thiết kế quản trị của bài, không phải tên thuộc tính có sẵn trong SAP Datasphere. Chữ ký hoặc mã approval trong fixture chỉ minh họa quan hệ bằng chứng; một chuỗi ký tự không tự xác thực người phê duyệt.

### 1.4 Luồng kiểm hồ sơ, không phải luồng thực thi SAP

Sơ đồ mô tả thứ tự đọc và đánh giá hồ sơ. Mũi tên tới owner là chuyển trách nhiệm trong thiết kế tài liệu; không gửi thông báo, chạy task hoặc cấp quyền.

```mermaid
flowchart TD
    A["Chốt product, C17, DEF7, route và policy"] --> B["Nối root, child và lịch sử retry"]
    B --> C{"Bằng chứng kỹ thuật đủ?"}
    C -->|Thiếu hoặc mâu thuẫn| H["Giữ HOLD hoặc UNKNOWN, ghi owner"]
    C -->|Đủ| D["Đối soát khóa, payload và tổng theo currency"]
    D --> E{"Tập dữ liệu đúng expected?"}
    E -->|Không| H
    E -->|Có| F["Đối chiếu persona, quyền chức năng và audience"]
    F --> G{"Quyền và gói bằng chứng đạt?"}
    G -->|Không| H
    G -->|Có| I["Ký nhận hồ sơ fixture, giữ HOLD_RUNTIME"]
    H --> J["Bổ sung bằng chứng trong phạm vi được duyệt"]
    J --> B
```

Khi sửa một nhánh bằng chứng, quay lại kiểm các liên kết bị tác động. Ví dụ, chuyển từ P1 sang P2 phải kiểm lại observation quyền tại instant mới; không dùng chữ ký nhận hồ sơ P1 thay cho kết luận quyền P2.

## 2. Chọn đúng bằng chứng SAP và giữ đúng ngữ nghĩa

### 2.1 Log nào trả lời câu hỏi nào?

SAP có **Task Logs** để xem lịch sử tác vụ với thời điểm, duration, trạng thái và thông tin object. Phạm vi nhìn thấy phụ thuộc quyền global hoặc scoped. Các metric tài nguyên còn phụ thuộc loại object, hoạt động và điều kiện thu thập; ô chưa có số không có nghĩa là dùng 0 CPU hoặc không xử lý dòng nào. Trong gói bàn giao, ghi giá trị chưa quan sát và lý do nếu biết, không tự lấp bằng số 0. [SAP: Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md)

**Flows monitor** giúp nối object flow đã deploy với chi tiết từng lần chạy theo space. Một tên business thân thiện chưa đủ định danh: hai space có thể dùng cùng tên, và một object có nhiều lịch sử chạy. Hồ sơ cần technical ID, loại flow, space, run được chọn và thời điểm quan sát. Không ghép metric của một lần chạy với dữ liệu đích của lần khác. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

**Task Chain Log Details** cho phép đi từ root run tới child task và thông điệp tương ứng. Với chức năng retry run bị lỗi được tài liệu mô tả, root log ID được giữ, các subtask lỗi được thử lại có log ID mới, và task đã thành công được bỏ qua. Đây là lý do cần lưu root cùng log con, không chỉ đếm root ID. Không suy rằng mọi lệnh Start Run mới cũng dùng lại root ID đó. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Bài không yêu cầu bấm retry. Ngay cả khi runtime hỗ trợ bỏ qua tiền nhiệm đã xong, người thiết kế hồ sơ vẫn phải chứng minh output tái sử dụng còn thuộc đúng cohort, chưa bị writer khác thay và còn đọc lại được. Trạng thái Completed trong quá khứ không đóng băng bảng nguồn dùng chung.

### 2.2 Lưu định nghĩa khác lưu kết quả đã phục vụ

SAP tách định nghĩa design-time được Save khỏi bản runtime được Deploy. Một ảnh editor mới không chứng minh bản đó đã phục vụ lần chạy đang điều tra. Hồ sơ phải liên kết đúng định nghĩa có hiệu lực, không ghi “phiên bản mới nhất” chung chung. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Ví dụ, báo cáo đã dùng `DEF7` lúc 10:08; lúc 10:20 một modeler mở draft `DEF8`. Khi bàn giao ca 10:08, phải giữ bằng chứng DEF7. Nếu chỉ có ảnh DEF8 nhưng chưa nối được runtime cũ, ghi UNKNOWN ở liên kết phiên bản, không tự đổi manifest của output thành DEF8.

Một định nghĩa được deploy cũng không chứng minh target hiện tại vẫn là ảnh do run đó tạo ra. Hồ sơ cần mốc readback, data cut và writer liên quan. Nếu có thêm lượt nạp sau run được bàn giao, phải xác định lại snapshot đang kiểm thay vì dùng count cũ.

### 2.3 Lịch, chủ lịch và sự sẵn sàng là ba việc khác nhau

Tài liệu SAP mô tả lịch chạy định kỳ, quyền để chạy hoặc đặt lịch, schedule owner và consent của thành phần scheduling. Khi bàn giao, ghi owner, trạng thái consent/điều kiện cần kiểm và next run từ bằng chứng phù hợp. Không gửi mật khẩu, token hay tham số bí mật để ca trực “dùng chung cho tiện”. [SAP: Scheduling Data Integration Tasks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/scheduling-data-integration-tasks-7fa0762.md)

Một lịch 11:00 không bảo đảm nguồn đã đóng cut 10:55; consent hợp lệ không bảo đảm run sẽ đủ dữ liệu. Nếu nguồn trễ hoặc owner chưa xác minh, gói bàn giao phải nêu điều kiện giữ lại, người liên hệ và tác động lên hạn báo cáo. Không tự lùi cutoff cho khớp dữ liệu đang có hoặc kích hoạt thêm lịch ngoài thẩm quyền.

### 2.4 Quyền chức năng khác quyền dữ liệu

Trong SAP Datasphere, privilege và permission mô tả tác vụ hoặc vùng ứng dụng; có quyền đọc log không đồng nghĩa có quyền sửa DAC, chạy tác vụ hoặc quản lý mọi space. Không cấp quyền quản trị rộng chỉ để người nhận mở được một bằng chứng. Ma trận phải xuất phát từ công việc cụ thể và phạm vi cần thiết. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md)

DAC bổ sung bảo vệ mức dòng theo permissions entity và criteria; khả năng áp dụng phụ thuộc loại space, object và đường dùng. Tình huống trong bài chọn **standard space/HANA**, không suy DAC này sang file space. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Với Single Values, identifier cần đúng dạng danh tính theo cấu hình; người không có ID phù hợp trong permissions entity không thấy record trong view được bảo vệ. Điều đó chưa quy định một mã HTTP, nhãn UI hoặc mọi scalar aggregate của mọi consumer. Hồ sơ nghiệm thu cần quan sát đúng đường đã chốt và giữ kết luận no-grant khác lỗi request. [SAP: Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

## 3. Hợp đồng hồ sơ HANDOVER_10

### 3.1 Các mã giả định và phạm vi

Nhóm phân tích bàn giao sản phẩm `AM_LEDGER_HANDOVER`, thuộc space tổng hợp `TRAIN_FIN`, cho một ca trực mới. Phạm vi là ảnh đầy đủ `C17`, data cut `2026-12-17T02:55:00Z`, tương đương 09:55:00 ngày 17/12/2026 ở Việt Nam. Kỳ dữ liệu là tháng 11/2026; thời điểm chạy tháng 12 không làm thay đổi kỳ chứng từ.

| Thành phần | Giá trị fixture | Ý nghĩa |
|---|---|---|
| Package | `HANDOVER_10_V1` | Bản chỉ mục bàn giao tổng hợp |
| Root chain | `CHAIN_H10` / root `ROOT_C17` | Định danh lab, không phải log SAP đã thu |
| Definition | `DEF7` | Phiên bản giả định có hiệu lực cho mọi task được chọn |
| Source và target cut | `C17` | Cùng một ảnh dữ liệu đã chốt |
| Consumer route | `AM_QUERY` | Một đường đọc giả định; không tự bao phủ CSV, ODBC hoặc mọi route |
| Policy | `P1` | Ảnh allowlist tại lần kiểm chính |
| Policy kế tiếp | `P2` | Chỉ thay quyền U-AB, không thay chứng từ |
| Quan sát cuối | `2026-12-17T03:09:00Z` | Mốc đọc target và persona trong fixture |
| Next run dự kiến | `2026-12-17T04:00:00Z` | 11:00 Việt Nam, chưa phải lịch thật được tạo |
| Đơn vị amount | Integer minor units theo currency | USD 12345 minor = 123,45 USD; không trộn với VND |
| Evidence audience | `OPS_METADATA` | Chỉ mục log đã tối giản; không chứa raw chứng từ |

Không đưa mã client SAP thật, URL quản trị có token hoặc tên tài khoản thật vào package. `TRAIN_FIN`, `U-A` và các ID khác đều là nhãn học tập. Khi áp dụng thật, một registry có kiểm soát phải nối nhãn bằng chứng với tài nguyên thật và xác minh audience; bài không cung cấp registry đó.

### 3.2 Grain và khóa

Grain nguồn là **một dòng chứng từ của ảnh C17**. Khóa gồm `system, client, company, year, document, item`; ledger của toàn bộ fixture được cố định `0L`. Nếu ledger có nhiều giá trị thì phải được đưa vào khóa/hợp đồng thay vì dựa vào mặc định ngầm.

Khóa company scope là `system, client, company`. Company `A` của S1/client100 khác `A` của S2/client100 hoặc S1/client200. Tên công ty hoặc mã `A` đứng riêng không đủ cho quyền dòng hoặc đối soát.

Mã document và item là chuỗi, giữ số 0 đầu. Nhãn R01–R12 chỉ giúp đọc bảng, không tham gia khóa hay payload nghiệp vụ. Đổi nhãn lab không tạo giao dịch mới; đổi item hoặc system thì có thể đổi danh tính thật của dòng.

### 3.3 Bảng chứng từ được chốt độc lập

Mọi dòng có year `2026`, item `001`, ledger `0L`, ngày hạch toán trong tháng 11. `account` dùng hai giá trị tổng hợp REV/CORR, không phải tài khoản chuẩn SAP. `signedMinor` đã có dấu; không đổi dấu lần nữa từ một chỉ báo Nợ/Có chưa được cung cấp.

| Nhãn | System | Client | Company | Document | Currency | signedMinor | Account |
|---|---|---|---|---|---|---:|---|
| R01 | S1 | 100 | A | 000001 | VND | 1200000 | REV |
| R02 | S1 | 100 | A | 000002 | VND | −200000 | CORR |
| R03 | S1 | 100 | A | 000003 | VND | 0 | REV |
| R04 | S1 | 100 | A | 000004 | USD | 12345 | REV |
| R05 | S1 | 100 | A | 000005 | USD | −345 | CORR |
| R06 | S1 | 100 | B | 000101 | VND | 750000 | REV |
| R07 | S1 | 100 | B | 000102 | VND | 450000 | REV |
| R08 | S1 | 100 | B | 000103 | VND | 0 | REV |
| R09 | S1 | 100 | B | 000104 | USD | 2500 | REV |
| R10 | S2 | 100 | A | 000001 | VND | 300000 | REV |
| R11 | S1 | 200 | A | 000001 | VND | −100000 | CORR |
| R12 | S1 | 100 | B | 000105 | VND | −50000 | CORR |

Tính chuẩn trước khi đọc log:

- S1/100/A: năm dòng; VND `1200000 − 200000 + 0 = 1000000`; USD `12345 − 345 = 12000` minor.
- S1/100/B: năm dòng; VND `750000 + 450000 + 0 − 50000 = 1150000`; USD `2500` minor.
- S2/100/A: một dòng VND `300000`.
- S1/200/A: một dòng VND `−100000`.
- Toàn ảnh: 12 khóa; VND `2350000`; USD `14500` minor. Không có một grand total cộng VND và USD.

Bảng chuẩn của bài có sáu nhóm scope–currency, không phải sáu người dùng. Hai dòng 0 vẫn là hai chứng từ phải kiểm hiện diện. Một tổng đúng không phát hiện được thiếu R03 hoặc R08.

### 3.4 Log và lịch sử retry tổng hợp

Graph dữ liệu yêu cầu H, I, M cùng ảnh C17 trước khi F được tính. H là hồ sơ header, I là item, M là tham chiếu; fixture chỉ mô phỏng bằng chứng của chúng, không triển khai phép trích xuất SAP. Root được quan sát hai lần, không xóa trạng thái thất bại cũ khi retry thành công.

| Event | Root | Attempt | Task/log con | Trạng thái | Start UTC | End UTC | Dòng đã ghi báo cáo |
|---|---|---|---|---|---|---|---:|
| E01 | ROOT_C17 | A0 | H/H0 | Completed | 03:00 | 03:02 | 12 |
| E02 | ROOT_C17 | A0 | I/I0 | Failed | 03:00 | 03:04 | 9 |
| E03 | ROOT_C17 | A0 | M/M0 | Completed | 03:00 | 03:03 | 6 |
| E04 | ROOT_C17 | A1 | I/I1 | Completed | 03:05 | 03:07 | 12 |
| E05 | ROOT_C17 | A1 | F/F1 | Completed | 03:07 | 03:08 | 12 |

Ngày của các timestamp là 17/12/2026. Mỗi hàng mang cùng `definition=DEF7`, `cut=C17`. Bằng chứng lab xác nhận H0 và M0 còn đúng ảnh, được tái sử dụng trong A1. F1 phụ thuộc H0/I1/M0. Dòng ghi ở I0 là số báo cáo của attempt thất bại, **không** chứng nhận đích đầy đủ hoặc commit thành công cho cả ảnh.

- Quan sát root `O0` lúc 03:04Z: Failed.
- Quan sát root `O1` lúc 03:08Z: Completed.
- Readback target và persona lúc 03:09Z.
- CPU của I0 chưa có metric: `null`, trạng thái metric `NOT_OBSERVED`; không điền 0.

Trong bài, partial candidate thiếu R02/R07/R08: chín khóa, VND `2100000`, USD `14500` minor. Tổng số “dòng ghi” I0+I1 là 21, nhưng snapshot đúng sau phục hồi vẫn chỉ 12 khóa. Cộng tất cả counter attempt rồi gọi đó là số chứng từ là sai grain.

Trường `writtenRows` trong oracle là counter do hợp đồng lab định nghĩa, không phải lời khẳng định mọi cột Records của mọi monitor SAP có cùng ngữ nghĩa. Khi nhận log thật, người có quyền phải ghi tên metric, loại object/activity và định nghĩa của nguồn; không đổi nhãn một count sau chạy thành số dòng commit hoặc số chứng từ mới.

Nếu người nhận chỉ có E04/E05 nhưng không thấy E02, họ không biết đã từng có candidate thiếu dữ liệu hoặc vì sao có retry. Ngược lại, chỉ giữ ảnh O0 thì lại kết luận sai về trạng thái được quan sát sau cùng. Bàn giao cần giữ **cả lịch sử và kết luận hiện tại**, có mốc phân biệt.

## 4. Ma trận quyền: hai trục và ba ảnh độc lập

### 4.1 Ma trận được duyệt về chức năng vận hành

Bảng sau là **hợp đồng tổ chức của lab**, không phải cú pháp role SAP hoặc một cấu hình privilege đã được cài. Khi áp dụng thật, phải ánh xạ sang scoped role/permission phù hợp phiên bản, xét các tiền điều kiện sản phẩm. Một hành động không được liệt kê không được tự suy là được phép.

| Persona chức năng | Hành động trong hợp đồng lab | Phạm vi | Không được suy thêm |
|---|---|---|---|
| O-MON | Xem chỉ mục log đã tối giản | CHAIN_H10 trong TRAIN_FIN | Chạy lại, sửa lịch, đọc chứng từ hoặc sửa DAC |
| O-RUN | Xem log; đề xuất/chạy theo phê duyệt hợp lệ | Chỉ chain và recovery plan đã chỉ định | Tự chọn Start/Retry/Reset, đổi mapping hoặc quyền |
| O-SCHED | Xem log; bảo trì lịch khi có change được duyệt | Lịch của CHAIN_H10 | Quyền sửa dữ liệu hoặc xem mọi công ty |
| Q-CHECK | Đọc fixture nghiệp vụ để đối soát trong lab | Ảnh C17 theo hồ sơ kiểm được duyệt | Dùng quyền kiểm làm persona consumer |
| P-APPROVER | Phê duyệt policy theo nhiệm vụ | P1/P2 và scope được giao | Tự triển khai hoặc đọc toàn bộ log nhạy cảm |
| R-OWNER | Quyết định bàn giao sau khi đủ cổng | Package, release và audience đã chốt | Bỏ qua kiểm dữ liệu/quyền hoặc cấp wildcard |

Trong oracle, chỉ kiểm **tập hành động được mô tả** của ba persona O-MON/O-RUN/O-SCHED. Oracle không xác thực permission SAP, separation of duties hoặc phê duyệt thật. Tên “O-RUN” không biến mọi lỗi thành một lệnh được phép chạy lại.

### 4.2 Ma trận quyền dòng nghiệp vụ tại P1

| Persona đọc | Scope được phép | Expected khóa | Tổng VND | Tổng USD minor |
|---|---|---|---:|---:|
| U-A | S1/100/A | R01–R05 | 1000000 | 12000 |
| U-B | S1/100/B | R06/R07/R08/R09/R12 | 1150000 | 2500 |
| U-AB | S1/100/A và S1/100/B | R01–R09/R12 | 2150000 | 14500 |
| U-A2 | S2/100/A | R10 | 300000 | Không có nhóm USD |
| U-A200 | S1/200/A | R11 | −100000 | Không có nhóm USD |
| U-0 | Không có grant | Không cung cấp record nghiệp vụ | Không công bố số nghiệp vụ | Không công bố số nghiệp vụ |
| O-MON | Không có grant nghiệp vụ | Chỉ xem chỉ mục log, không dùng route dữ liệu | Không công bố số nghiệp vụ | Không công bố số nghiệp vụ |

“Không có nhóm USD” không phải một chứng từ USD bằng 0. `U-0` không có quyền dòng cũng không phải một công ty có doanh thu 0. Nếu query được phép nhưng bộ lọc kỳ không còn dòng, đó lại là trường hợp rỗng khác và phải ghi context tương ứng.

Bảng entitlement P1 có sáu cặp persona–scope: U-A một, U-B một, U-AB hai, U-A2 một, U-A200 một. Có bảy persona cần kiểm kể cả U-0/O-MON, 12 fact và sáu nhóm scope–currency. Không lấy một count thay cho count khác.

### 4.3 P2 thay quyền, không thay dữ liệu

P2 thu hồi scope S1/100/B của U-AB từ instant `2026-12-17T03:30:00Z` theo quyết định giả định đã được owner chốt. Các grant khác không đổi. Expected U-AB tại P2 chỉ còn R01–R05, VND 1000000/USD 12000. Tập C17 vẫn đủ 12 khóa.

Nếu lúc 03:31Z consumer còn trả U-AB mười khóa như P1, phần thừa là R06/R07/R08/R09/R12. Có năm khóa vượt scope, VND thừa 1150000/USD thừa 2500 minor. Kết luận là HOLD quyền theo P2, không phải đề nghị sửa chứng từ B. Dữ liệu nghiệp vụ không biến mất khi quyền bị thu hồi.

Không suy từ P2 trong oracle rằng một bản export cũ tự hết truy cập hoặc mọi cache đã được làm mới. Khi có hiện vật được tạo trước thu hồi, phải xử lý audience, lưu giữ và quyền truy cập hiện vật đó theo quy trình riêng đã được phê duyệt. Bài không mở hoặc phát hành hiện vật thật.

## 5. Đóng gói chỉ mục log mà không làm rò rỉ nội dung

### 5.1 Tách evidence chính và bản dùng cho ca trực

Một gói đầy đủ có thể gồm các loại evidence khác nhau, nhưng không nên có một audience mặc định duy nhất:

| Artifact giả định | Nội dung cần giữ | Audience giả định | Cách đưa vào chỉ mục ca trực |
|---|---|---|---|
| RUN-RAW | Log nguyên gốc, có thể có query/message chi tiết | Nhóm điều tra được phép | Chỉ reference và owner, không chép message tùy ý |
| RUN-INDEX | Root/child, object/activity, thời điểm, status, metric có nghĩa | O-MON/O-RUN/O-SCHED theo scope | Tối giản trường; alias nhất quán nếu cần |
| RECON-C17 | Expected/actual theo full key, payload và currency | Q-CHECK/chủ dữ liệu | Kết luận, count lỗi, link hạn chế; không gửi raw cho mọi ca trực |
| ACL-P1 | Quyết định được duyệt, mapping và expected persona | P-APPROVER/nhóm kiểm quyền | Policy/version, coverage, ngoại lệ; không gửi mọi identity thật |
| HANDOVER | Mục lục, owner, cổng và thời hạn kiểm lại | Audience bàn giao đã duyệt | Không nhúng bí mật, không link mở rộng đối tượng |

Các mã artifact ở đây chỉ là nhãn thiết kế. Không có tệp RUN-RAW thật hoặc URL nội bộ được tạo bởi bài. Chỉ mục cần cho người nhận tìm bằng chứng qua kênh có quyền, không tạo một “lối tắt” bỏ qua kiểm quyền của nơi lưu trữ.

### 5.2 Dùng allowlist trường thay cho xóa vài từ nhạy cảm

Không nên lấy toàn bộ log rồi tìm/xóa một số chuỗi trông giống mật khẩu. Cách đó bỏ sót query literal, thông tin người dùng, tên host hoặc nội dung lỗi chứa dữ liệu nghiệp vụ. Thiết kế projection từ danh sách trường cần thiết, rồi kiểm lại audience và ý nghĩa của từng trường.

Bản chỉ mục lab cho phép đúng: `eventId, root, attempt, task, childLog, status, start, end, definition, cut, writtenRows, cpuMs, cpuState, evidenceRef`. `evidenceRef` chỉ là mã như EV-E02, không phải signed URL. Thêm field `rawMessage` hoặc `sqlText` vào chỉ mục làm gate cấu trúc thất bại kể cả chuỗi hiện tại chỉ có ký tự tổng hợp.

Một allowlist pass chưa tự chứng minh nội dung của field đó an toàn. `object` hoặc `evidenceRef` trong môi trường thật vẫn có thể chứa định danh nhạy cảm. Cần kiểm giá trị, classification, quyền đọc link và retention. Oracle của bài chỉ kiểm hình dạng và giá trị fixture đã biết; nó không phải công cụ phát hiện bí mật tổng quát.

### 5.3 Giữ bằng chứng lỗi sau khi khắc phục

Bản A1 thành công không được ghi đè E02 thành Completed. Điều cần lưu là:

- E02 thất bại, số dòng báo cáo 9, error category trong phạm vi được phép.
- Quyết định recovery tương ứng, ai có thẩm quyền và phạm vi đề nghị.
- E04 là lần thử I1 mới, vẫn thuộc root đang xét; H0/M0 tái sử dụng có bằng chứng đúng ảnh.
- E05 kết thúc rồi mới đọc target lúc 03:09Z.
- Đối soát cuối xác nhận 12 khóa; không cộng counter 9 và 12 như dữ liệu hiện tại.

Không tự khẳng định “timeout do mạng” nếu chỉ có thông điệp timeout. Trong hồ sơ ghi triệu chứng, scope ảnh hưởng, điều đã kiểm và owner xác minh nguyên nhân. Phân biệt lỗi điều kiện đầu vào, lỗi runtime, lỗi dữ liệu và lỗi quyền để không chuyển mọi việc về cùng một nhóm.

### 5.4 Những thứ bắt buộc có owner và hạn xem lại

| Mục | Owner chịu trách nhiệm trong lab | Điều kiện phải xem lại |
|---|---|---|
| Công thức và source baseline | DATA_OWNER | Nguồn C18, sửa công thức hoặc cut mới |
| Định nghĩa và mapping runtime | MODEL_OWNER | DEF8 hoặc dependency thay đổi |
| Lịch và quyền thực thi | OPS_OWNER | Owner/consent thay đổi, lịch chồng hoặc lần chạy chưa rõ kết quả |
| Allowlist và identity mapping | ACCESS_OWNER | P2 thu hồi, thay namespace hoặc đổi consumer |
| Phạm vi gói bằng chứng | EVIDENCE_OWNER | Thêm người nhận, link, field hoặc thời hạn lưu giữ |
| Quyết định phát hành | RELEASE_OWNER | Bất kỳ cổng bắt buộc nào chuyển HOLD/UNKNOWN |

Không dùng “nhóm IT” chung chung cho mọi ngoại lệ. Một phiếu hữu ích chỉ rõ người hoặc vai trò chịu điều phối và nơi liên hệ đã được tổ chức xác nhận; không bịa tên người thật hay địa chỉ gửi trong bài.

## 6. Oracle trong bộ nhớ cho hồ sơ bàn giao

### 6.1 Thiết kế phép kiểm

Oracle dưới đây có ba tầng:

1. Kiểm full key/payload và totals của candidate đối với expected C17 nhập độc lập.
2. Kiểm log con được chọn, thứ tự thời gian, definition/cut và việc giữ lịch sử thất bại.
3. Kiểm observation theo persona/P1 hoặc P2, ma trận hành động, hình dạng chỉ mục và cổng runtime.

`pass` là quyết định cho hồ sơ **fixture**. Nó không ký dữ liệu thật, không xác thực approvalRef và không thực hiện request SAP. Các status `READY_FIXTURE`, `HOLD_DATA`, `HOLD_ACCESS`, `HOLD_LOG`, `HOLD_PACKAGE` là nhãn chẩn đoán của bài; không phải status chuẩn của Data Integration Monitor.

Code tự chứa không dùng thư viện, file, mạng, đồng hồ hệ thống hay biến môi trường. Có thể đọc tay từng assertion trước khi chạy để dự đoán lỗi nào phải bị bắt. Các ca âm được clone từ baseline riêng, không cộng dồn nên một ca không che kết quả ca khác.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const copy = x => structuredClone(x);
const context = Object.freeze({space:'TRAIN_FIN', object:'AM_LEDGER_HANDOVER',
  definition:'DEF7', cut:'C17', route:'AM_QUERY', policy:'P1',
  observedAt:'2026-12-17T03:09:00Z', evidenceAudience:'OPS_METADATA'});
const columns = ['system','client','company','year','document','item'];
const key = r => JSON.stringify(columns.map(c=>r[c]));
const scope = r => JSON.stringify([r.system,r.client,r.company]);
const payload = r => JSON.stringify([r.currency,r.signedMinor,r.account]);
const make = (id,system,client,company,document,currency,signedMinor,account) =>
  ({id,system,client,company,year:'2026',document,item:'001',currency,signedMinor,account});
const source = [
 make('R01','S1','100','A','000001','VND',1200000,'REV'),
 make('R02','S1','100','A','000002','VND',-200000,'CORR'),
 make('R03','S1','100','A','000003','VND',0,'REV'),
 make('R04','S1','100','A','000004','USD',12345,'REV'),
 make('R05','S1','100','A','000005','USD',-345,'CORR'),
 make('R06','S1','100','B','000101','VND',750000,'REV'),
 make('R07','S1','100','B','000102','VND',450000,'REV'),
 make('R08','S1','100','B','000103','VND',0,'REV'),
 make('R09','S1','100','B','000104','USD',2500,'REV'),
 make('R10','S2','100','A','000001','VND',300000,'REV'),
 make('R11','S1','200','A','000001','VND',-100000,'CORR'),
 make('R12','S1','100','B','000105','VND',-50000,'CORR')
];
// Expected được nhập riêng; không lấy target làm nguồn chuẩn.
const expected = [
 make('X01','S1','100','A','000001','VND',1200000,'REV'),
 make('X02','S1','100','A','000002','VND',-200000,'CORR'),
 make('X03','S1','100','A','000003','VND',0,'REV'),
 make('X04','S1','100','A','000004','USD',12345,'REV'),
 make('X05','S1','100','A','000005','USD',-345,'CORR'),
 make('X06','S1','100','B','000101','VND',750000,'REV'),
 make('X07','S1','100','B','000102','VND',450000,'REV'),
 make('X08','S1','100','B','000103','VND',0,'REV'),
 make('X09','S1','100','B','000104','USD',2500,'REV'),
 make('X10','S2','100','A','000001','VND',300000,'REV'),
 make('X11','S1','200','A','000001','VND',-100000,'CORR'),
 make('X12','S1','100','B','000105','VND',-50000,'CORR')
];
function validate(rows) {
 assert(Array.isArray(rows),'ROWS_REQUIRED');
 const seen = new Set();
 for (const r of rows) {
  assert(columns.every(c=>typeof r[c]==='string' && r[c].trim()!==''),'KEY_REQUIRED');
  assert(['VND','USD'].includes(r.currency),'CURRENCY_REQUIRED');
  assert(Number.isSafeInteger(r.signedMinor),'INTEGER_AMOUNT_REQUIRED');
  assert(['REV','CORR'].includes(r.account),'ACCOUNT_REQUIRED');
  assert(!seen.has(key(r)),'DUPLICATE_KEY'); seen.add(key(r));
 }
}
function totals(rows) {
 const t = {VND:0,USD:0};
 for (const r of rows) t[r.currency] += r.signedMinor;
 assert(Object.values(t).every(Number.isSafeInteger),'TOTAL_RANGE');
 return t;
}
function compare(actual,wanted) {
 validate(actual); validate(wanted);
 const a = new Map(actual.map(r=>[key(r),r]));
 const e = new Map(wanted.map(r=>[key(r),r]));
 const missing = [...e.keys()].filter(k=>!a.has(k));
 const extra = [...a.keys()].filter(k=>!e.has(k));
 const changed = [...e.keys()].filter(k=>a.has(k)&&payload(a.get(k))!==payload(e.get(k)));
 return {pass:missing.length===0&&extra.length===0&&changed.length===0,
   missing:missing.length,extra:extra.length,changed:changed.length, totals:totals(actual)};
}
const scA=JSON.stringify(['S1','100','A']), scB=JSON.stringify(['S1','100','B']);
const scA2=JSON.stringify(['S2','100','A']), scA200=JSON.stringify(['S1','200','A']);
const grantsP1 = [
 ['U-A',scA],['U-B',scB],['U-AB',scA],['U-AB',scB],['U-A2',scA2],['U-A200',scA200]
];
const grantsP2 = grantsP1.filter(([u,s])=>!(u==='U-AB'&&s===scB));
const personas=['U-A','U-B','U-AB','U-A2','U-A200','U-0','O-MON'];
// Danh sách expected persona độc lập với hàm đọc entitlement.
const expectedScopesP1 = {'U-A':[scA],'U-B':[scB],'U-AB':[scA,scB],
 'U-A2':[scA2],'U-A200':[scA200],'U-0':[],'O-MON':[]};
const expectedScopesP2 = {...expectedScopesP1,'U-AB':[scA]};
function checkGrants(grants) {
 const seen = new Set();
 for (const [u,s] of grants) {
  assert(personas.includes(u)&&u!=='U-0'&&u!=='O-MON','GRANT_PRINCIPAL');
  assert([scA,scB,scA2,scA200].includes(s),'GRANT_SCOPE');
  const k=JSON.stringify([u,s]); assert(!seen.has(k),'DUPLICATE_GRANT'); seen.add(k);
 }
}
function produceRead(rows,user,grants,ctx) {
 checkGrants(grants);
 const permitted = grants.filter(([u])=>u===user).map(([,s])=>s);
 if (permitted.length===0) return {user,context:copy(ctx),state:'NO_BUSINESS_DATA',rows:[],scalar:null};
 const out=rows.filter(r=>permitted.includes(scope(r)));
 return {user,context:copy(ctx),state:'COMPLETE',rows:copy(out),scalar:totals(out)};
}
function checkRead(obs,user,wantedScopes,ctx) {
 assert(obs.user===user&&same(obs.context,ctx),'READ_CONTEXT');
 assert(obs.state!=='ERROR'&&obs.state!=='PARTIAL','READ_NOT_COMPLETE');
 const scopes=wantedScopes[user]; assert(scopes!==undefined,'UNKNOWN_PERSONA');
 if(scopes.length===0) {
  return obs.state==='NO_BUSINESS_DATA' && obs.rows.length===0 && obs.scalar===null;
 }
 const want=expected.filter(r=>scopes.includes(scope(r)));
 const d=compare(obs.rows,want);
 return obs.state==='COMPLETE'&&d.pass&&same(obs.scalar,totals(want));
}
const event=(eventId,attempt,task,childLog,status,start,end,writtenRows,cpuMs)=>
 ({eventId,root:'ROOT_C17',attempt,task,childLog,status,
 start:`2026-12-17T${start}:00Z`,end:`2026-12-17T${end}:00Z`,
 definition:'DEF7',cut:'C17',writtenRows,cpuMs,
 cpuState:cpuMs===null?'NOT_OBSERVED':'OBSERVED',evidenceRef:`EV-${eventId}`});
const logs=[
 event('E01','A0','H','H0','Completed','03:00','03:02',12,120),
 event('E02','A0','I','I0','Failed','03:00','03:04',9,null),
 event('E03','A0','M','M0','Completed','03:00','03:03',6,80),
 event('E04','A1','I','I1','Completed','03:05','03:07',12,150),
 event('E05','A1','F','F1','Completed','03:07','03:08',12,200)
];
const rootHistory=[
 {at:'2026-12-17T03:04:00Z',status:'Failed'},
 {at:'2026-12-17T03:08:00Z',status:'Completed'}
];
const safeColumns=['eventId','root','attempt','task','childLog','status','start','end',
 'definition','cut','writtenRows','cpuMs','cpuState','evidenceRef'];
const project=e=>Object.fromEntries(safeColumns.map(k=>[k,e[k]]));
const actionExpected={
 'O-MON':['READ_LOG'],
 'O-RUN':['READ_LOG','RUN_WITH_APPROVAL'],
 'O-SCHED':['READ_LOG','SCHEDULE_WITH_CHANGE']
};
function checkActions(matrix) {
 assert(same(Object.keys(matrix).sort(),Object.keys(actionExpected).sort()),'ACTION_PERSONAS');
 return Object.keys(actionExpected).every(u=>same([...matrix[u]].sort(),[...actionExpected[u]].sort()));
}
function checkLogs(index,history,ctx) {
 assert(index.length===5,'LOG_COVERAGE');
 const seen=new Set();
 const binding={H0:['H','A0','E01'],I0:['I','A0','E02'],M0:['M','A0','E03'],
   I1:['I','A1','E04'],F1:['F','A1','E05']};
 for(const e of index) {
  assert(binding[e.childLog]&&same([e.task,e.attempt,e.eventId],binding[e.childLog]),'LOG_BINDING');
  assert(same(Object.keys(e).sort(),[...safeColumns].sort()),'INDEX_FIELD_NOT_ALLOWED');
  assert(!seen.has(e.childLog),'CHILD_LOG_DUPLICATE');seen.add(e.childLog);
  assert(e.root==='ROOT_C17'&&e.definition===ctx.definition&&e.cut===ctx.cut,'LOG_CONTEXT');
  assert(Number.isFinite(Date.parse(e.start))&&Number.isFinite(Date.parse(e.end)),'LOG_TIME');
  assert(Date.parse(e.start)<=Date.parse(e.end),'LOG_INTERVAL');
  assert(Number.isSafeInteger(e.writtenRows)&&e.writtenRows>=0,'LOG_COUNTER');
  assert((e.cpuMs===null&&e.cpuState==='NOT_OBSERVED') ||
    (Number.isSafeInteger(e.cpuMs)&&e.cpuMs>=0&&e.cpuState==='OBSERVED'),'CPU_MEANING');
 }
 const find=x=>index.find(e=>e.childLog===x);
 assert(find('I0')?.status==='Failed'&&find('I1')?.status==='Completed','RETRY_HISTORY');
 assert(find('I0').attempt==='A0'&&find('I1').attempt==='A1','ATTEMPT_ID');
 assert(find('I1').start>=find('I0').end,'RETRY_ORDER');
 const inputs=['H0','I1','M0'].map(find);
 assert(inputs.every(e=>e?.status==='Completed'),'INPUT_NOT_COMPLETE');
 assert(find('F1')?.status==='Completed','F_NOT_COMPLETE');
 assert(inputs.every(e=>Date.parse(e.end)<=Date.parse(find('F1').start)),'DEPENDENCY_ORDER');
 assert(same(history,rootHistory),'ROOT_HISTORY');
 assert(Date.parse(find('F1').end)<=Date.parse(ctx.observedAt),'READ_BEFORE_WRITE_END');
 return true;
}
function buildPackage(target=source,ctx=context,grants=grantsP1) {
 return {context:copy(ctx),target:copy(target),index:logs.map(project),history:copy(rootHistory),
  actions:copy(actionExpected),observations:personas.map(u=>produceRead(target,u,grants,ctx)),
  reusedInputs:{H0:'C17',M0:'C17'},nextRun:'2026-12-17T04:00:00Z',
  owners:{data:'DATA_OWNER',access:'ACCESS_OWNER',operations:'OPS_OWNER',evidence:'EVIDENCE_OWNER'},
  evidence:'SYNTHETIC',runtime:'NOT_EXECUTED',release:'HOLD_RUNTIME'};
}
function assess(p,ctx=context,scopes=expectedScopesP1) {
 assert(same(p.context,ctx),'PACKAGE_CONTEXT');
 assert(p.evidence==='SYNTHETIC'&&p.runtime==='NOT_EXECUTED'&&p.release==='HOLD_RUNTIME','CLAIM_BOUNDARY');
 assert(same(p.reusedInputs,{H0:'C17',M0:'C17'}),'REUSED_INPUT_CUT');
 assert(Date.parse(p.nextRun)>Date.parse(ctx.observedAt),'NEXT_RUN_STALE');
 assert(same(p.owners,{data:'DATA_OWNER',access:'ACCESS_OWNER',operations:'OPS_OWNER',evidence:'EVIDENCE_OWNER'}),'OWNER_MISSING');
 checkLogs(p.index,p.history,ctx);
 const d=compare(p.target,expected);
 if(!d.pass) return {decision:'HOLD_DATA',data:d};
 if(!checkActions(p.actions)) return {decision:'HOLD_ACCESS',data:d};
 assert(p.observations.length===personas.length,'PERSONA_COVERAGE');
 const users=p.observations.map(o=>o.user);
 assert(new Set(users).size===personas.length&&personas.every(u=>users.includes(u)),'PERSONA_SET');
 const access=personas.every(u=>checkRead(p.observations.find(o=>o.user===u),u,scopes,ctx));
 return {decision:access?'READY_FIXTURE':'HOLD_ACCESS',data:d};
}
const throws=(fn,label)=>{let hit=false;try{fn();}catch{hit=true;}assert(hit,label);};
const baseline=buildPackage();
assert(assess(baseline).decision==='READY_FIXTURE','BASELINE');
assert(same(totals(source),{VND:2350000,USD:14500}),'ALL_TOTALS');
assert(same(totals(source.filter(r=>scope(r)===scA)),{VND:1000000,USD:12000}),'A_TOTALS');
assert(same(totals(source.filter(r=>scope(r)===scB)),{VND:1150000,USD:2500}),'B_TOTALS');
assert(logs.filter(e=>e.task==='I').reduce((n,e)=>n+e.writtenRows,0)===21,'COUNTER_GRAIN');
const partial=source.filter(r=>!['R02','R07','R08'].includes(r.id));
assert(partial.length===9&&same(totals(partial),{VND:2100000,USD:14500}),'PARTIAL_TOTAL');
assert(assess(buildPackage(partial)).decision==='HOLD_DATA','TECH_SUCCESS_NOT_DATA_PASS');
const zero=buildPackage(source.filter(r=>r.id!=='R03'));
assert(same(totals(zero.target),totals(source))&&assess(zero).decision==='HOLD_DATA','LOST_ZERO');
const compensated=buildPackage();compensated.target[0].signedMinor+=100;
compensated.target[1].signedMinor-=100;
assert(same(totals(compensated.target),totals(source)),'COMPENSATED_TOTAL');
assert(assess(compensated).data.changed===2,'COMPENSATED_PAYLOAD');
const leak=buildPackage();const ua=leak.observations.find(o=>o.user==='U-A');
ua.rows.push(copy(source.find(r=>r.id==='R08')));ua.scalar=totals(ua.rows);
assert(same(ua.scalar,{VND:1000000,USD:12000})&&assess(leak).decision==='HOLD_ACCESS','ZERO_LEAK');
const noGrant=buildPackage();noGrant.observations.find(o=>o.user==='U-0').scalar={VND:0,USD:0};
assert(assess(noGrant).decision==='HOLD_ACCESS','NOGRANT_SCALAR');
const ctxP2={...context,policy:'P2',observedAt:'2026-12-17T03:31:00Z'};
assert(assess(buildPackage(source,ctxP2,grantsP2),ctxP2,expectedScopesP2).decision==='READY_FIXTURE','P2');
assert(assess(buildPackage(source,ctxP2,grantsP1),ctxP2,expectedScopesP2).decision==='HOLD_ACCESS','STALE_POLICY');
const broad=buildPackage();broad.actions['O-MON'].push('EDIT_DAC');
assert(assess(broad).decision==='HOLD_ACCESS','BROAD_OPERATION_ROLE');
const early=buildPackage();early.index.find(e=>e.task==='F').start='2026-12-17T03:06:00Z';
throws(()=>assess(early),'EARLY_F');
const missingLog=buildPackage();missingLog.index=missingLog.index.filter(e=>e.childLog!=='I0');
throws(()=>assess(missingLog),'LOST_FAILED_HISTORY');
const oldCut=buildPackage();oldCut.reusedInputs.M0='C16';throws(()=>assess(oldCut),'OLD_INPUT');
const rawMessage=buildPackage();rawMessage.index[1].rawMessage='SYN_PRIVATE_DIAGNOSTIC';
throws(()=>assess(rawMessage),'RAW_MESSAGE_IN_INDEX');
const missingMetric=buildPackage();missingMetric.index[1].cpuMs=0;
throws(()=>assess(missingMetric),'UNKNOWN_CPU_AS_ZERO');
const errorRead=buildPackage();errorRead.observations.find(o=>o.user==='U-0').state='ERROR';
throws(()=>assess(errorRead),'ERROR_NOT_DENIAL');
const duplicate=buildPackage();duplicate.target.push(copy(source[0]));
throws(()=>assess(duplicate),'DUPLICATE_TARGET');
const nullKey=buildPackage();nullKey.target[0].document=null;throws(()=>assess(nullKey),'NULL_KEY');
const nullMoney=buildPackage();nullMoney.target[0].signedMinor=null;throws(()=>assess(nullMoney),'NULL_AMOUNT');
const contextMismatch=buildPackage();contextMismatch.observations[0].context.route='OTHER_ROUTE';
throws(()=>assess(contextMismatch),'ROUTE_MISMATCH');
const falseClaim=buildPackage();falseClaim.runtime='EXECUTED';throws(()=>assess(falseClaim),'FALSE_RUNTIME');
const missingOwner=buildPackage();delete missingOwner.owners.evidence;throws(()=>assess(missingOwner),'MISSING_OWNER');
const replay=buildPackage();replay.target=[...source,...source];throws(()=>assess(replay),'APPEND_REPLAY');
const reversed=buildPackage([...source].reverse());
assert(assess(reversed).decision==='READY_FIXTURE','ORDER_INDEPENDENT');
console.log('C17: 12 keys; VND2350000; USD14500 minor');
console.log('P1 U-A: 5 keys; VND1000000; USD12000 minor');
console.log('P1 U-B: 5 keys; VND1150000; USD2500 minor');
console.log('P1 U-AB: 10 keys; VND2150000; USD14500 minor');
console.log('P2 U-AB: 5 keys; VND1000000; USD12000 minor');
console.log('Partial: 9 keys; VND2100000; USD14500 minor; HOLD_DATA');
console.log('Oracle only; SAP NOT_EXECUTED; release HOLD_RUNTIME');
console.log('ALL_SYNTHETIC_HANDOVER_ASSERTIONS_PASSED');
```

### 6.2 Đọc kết quả mà không vượt phạm vi

Ca baseline có đầy đủ chỉ mục và observation theo policy P1; `READY_FIXTURE` có nghĩa là gói ví dụ có thể được đọc và đối chiếu theo các điều kiện đã mã hóa. Nó vẫn giữ `release=HOLD_RUNTIME`. Không có lời gọi SAP nào trong code, nên không thể kết luận đã kiểm quyền thật hoặc ca trực đã nhận hồ sơ.

Ba ca rất dễ gây kết luận sai:

- **Partial nhưng log cuối Completed:** oracle trả HOLD_DATA do thiếu ba khóa. Nếu chỉ nhìn USD, tổng 14500 vẫn khớp; phải kiểm VND, key và payload.
- **R03 biến mất:** tổng VND/USD đều đúng, nhưng thiếu một chứng từ 0. Đó vẫn là gói dữ liệu không đạt.
- **U-A nhận thêm R08 ngoài quyền:** scalar vẫn VND1000000/USD12000. Cổng quyền phát hiện extra key, không dùng số tiền để hợp thức hóa disclosure.

Ca P2 được dựng riêng với observation tại 03:31Z và grant mới. Cùng 12 dòng target có thể PASS kiểm dữ liệu nhưng FAIL kiểm quyền nếu consumer còn dùng P1. Đừng đổi data cut để sửa một lỗi policy.

### 6.3 Giới hạn cố ý của oracle

Oracle không tự khám phá root/child thật, không kiểm integrity mật mã của artifact, không xác minh IAM hoặc approvalRef, không đo propagation sau thu hồi và không chứng minh mọi consumer route. Allowlist field chỉ bắt trường ngoài schema; nó không phân loại mọi giá trị nhạy cảm nằm trong trường được cho phép.

`checkLogs` nhận diện đúng timeline đã định nghĩa và kiểm thứ tự đầu vào F. Nó không mô phỏng toàn bộ scheduler, tất cả trạng thái cancel, chạy chồng hoặc tính bền vững khi ghi target. Việc tái sử dụng H0/M0 được thể hiện bằng khai báo fixture, chưa phải bằng chứng storage bất biến thật.

`compare` yêu cầu key duy nhất và chặn duplicate trước so payload. Đây là hợp đồng snapshot current của bài, không phải thuật toán gộp duplicate cho mọi nguồn. Nó không chọn bản mới nhất, không âm thầm loại dòng sai, không đổi NULL thành 0 và không nối lịch sử attempt thành một số dư.

## 7. Sản phẩm mẫu: hồ sơ mà ca trực có thể tiếp quản

### 7.1 Diễn biến đầu-cuối

Ca trực phát hiện root `ROOT_C17` từng Failed. Gói đầu tiên chỉ có ảnh monitor cuối Completed, một tổng USD14500 và câu “đã chạy bù”. Khi đọc lại candidate partial, người kiểm tìm thấy thiếu R02/R07/R08. Họ giữ HOLD_DATA, không đề nghị cho người xem tiếp tục chỉ vì task cuối đã kết thúc.

Sau đó, bằng chứng tổng hợp bổ sung I0/I1 và H0/M0 còn đúng ảnh; candidate đầy đủ 12 khóa được so với expected. Bộ observation P1 trả U-A năm dòng, U-B năm, U-AB mười; U-0/O-MON không có payload nghiệp vụ. Tuy vậy, package ca trực ban đầu chứa field rawMessage ngoài allowlist. Owner bằng chứng phải tạo chỉ mục tối giản và xác nhận audience; không gửi bản gốc cho mọi người nhận.

Sau khi các cổng fixture đạt, người nhận có thể ký **nhận bộ ví dụ hoàn chỉnh**. Họ chưa ký đã triển khai SAP. Nếu chuẩn bị áp dụng thật, cần bằng chứng runtime, entitlement có hiệu lực, owner lịch/consent và quy trình phát hành được xác nhận riêng.

### 7.2 Vì sao chọn cách thiết kế này?

| Quyết định | Lý do | Ca lỗi bị ngăn |
|---|---|---|
| Giữ root cùng mọi child attempt và hai quan sát root | Retry không làm lịch sử thất bại biến mất; root ID riêng không đủ đếm retry | Xóa I0, nhầm counter21 thành 21 chứng từ |
| Expected C17 độc lập với target | Một số tiền đúng có thể do thiếu hoặc lặp bù nhau | Partial, lost-zero và payload bù tổng |
| Ma trận chức năng và ma trận dữ liệu tách riêng | Xem log/chạy theo phê duyệt không cấp quyền xem mọi công ty | O-MON bị thêm EDIT_DAC hoặc nhận payload nghiệp vụ |
| Policy, data cut và definition là ba chiều phiên bản | Thu hồi không sửa chứng từ; draft mới không đổi runtime cũ | P1 stale sau P2, M0 ảnh C16, route mismatch |
| Chỉ mục trường tối thiểu và link hạn chế | Log thô có audience khác ca trực | rawMessage bị nhúng vào hồ sơ chung |
| Tách READY_FIXTURE khỏi release | Oracle không kiểm SAP thật | Ghi EXECUTED hoặc tuyên bố đã phát hành |

Những quyết định này không thay thế quy trình tổ chức. Nếu công ty có chính sách lưu giữ hoặc phê duyệt khác, hãy ghi rõ và ánh xạ theo chính sách đó, không xem bảng mẫu là căn cứ cấp quyền.

### 7.3 Phiếu bàn giao tổng hợp

```text
Package: HANDOVER_10_V1 / SYNTHETIC
Product: TRAIN_FIN / AM_LEDGER_HANDOVER / AM_QUERY
Definition: DEF7
Data: C17, source cut 2026-12-17T02:55:00Z
Readback: 2026-12-17T03:09:00Z
Period: 2026-11; ledger0L; integer minor units by currency
Root: ROOT_C17; observations O0 Failed, O1 Completed
Children retained: H0, I0 Failed, M0, I1 Completed, F1 Completed
Selected successful dependency: H0 + I1 + M0 -> F1
Reused output evidence: H0/M0 declared immutable C17 in fixture
I attempt written counts: 9 and 12; not current fact count21
Current target: 12 rows / 12 unique keys
Missing / extra / changed: 0 / 0 / 0
Totals: VND2350000; USD14500 minor
Policy P1: U-A5, U-B5, U-AB10, U-A2 1, U-A200 1
No business payload: U-0; O-MON
Operations index audience: OPS_METADATA
Index: only approved columns; no rawMessage/sqlText/credential
Next run in plan: 2026-12-17T04:00:00Z; not a created schedule
Open condition: actual runtime, policy mapping, schedule ownership/consent
                and evidence audience must be independently verified
Fixture decision: READY_FIXTURE
SAP runtime: NOT_EXECUTED
Actual release: HOLD_RUNTIME
Owners: DATA_OWNER / ACCESS_OWNER / OPS_OWNER / EVIDENCE_OWNER
```

Phiếu chỉ có count persona không thay được evidence theo full key của từng persona. Nó là mục lục kết luận; bằng chứng chi tiết có audience hạn chế. Không nhúng danh sách chứng từ vào kênh mà O-MON không được đọc dữ liệu.

### 7.4 Nhánh ngoại lệ và bàn giao ca chưa xong

Nếu hết ca mà còn UNKNOWN, không cần làm bộ tài liệu trông hoàn tất bằng cách bỏ cột thiếu. Ghi rõ:

| Ngoại lệ | Điều được biết | Kết luận giữ lại | Owner và điều kiện xem lại |
|---|---|---|---|
| Không mở được log I0 trong quyền hiện có | I1 có record nhưng lịch sử còn thiếu | UNKNOWN_LOG; không ghi “không từng thất bại” | OPS_OWNER cung cấp reference/metadata được phép |
| Candidate đủ total nhưng thiếu R03 | Tiền đúng, tập khóa thiếu | HOLD_DATA | DATA_OWNER/nhóm mô hình đối chiếu manifest |
| U-A nhận R08 ngoài quyền | Có extra zero key, không đổi scalar | HOLD_ACCESS | ACCESS_OWNER điều tra mapping/policy theo route |
| Chủ lịch không còn nhiệm vụ | Chưa xác minh owner/consent kế tiếp | HOLD lịch theo quy trình, không tự giao cho account rộng | OPS_OWNER và người duyệt thay đổi xác nhận |
| I0 CPU chưa quan sát | Không có metric phù hợp trong hồ sơ | NOT_OBSERVED | Người có quyền bổ sung nếu metric là yêu cầu bắt buộc |
| M0 bị writer đổi thành C18 | Task cũ Completed nhưng input khác | Không tái dùng bằng chứng C17 | MODEL_OWNER xác minh cohort trước kế hoạch phục hồi |
| Consumer chưa thử sau P2 | Grant mới đã chốt nhưng propagation chưa có evidence | UNKNOWN_RUNTIME/HOLD phát hành theo P2 | ACCESS_OWNER và chủ consumer kiểm đúng đường được phép |

Người nhận có thể tiếp quản điều tra một việc còn mở. Điều không được làm là biến “tiếp quản điều tra” thành “nghiệm thu dữ liệu” hoặc ngầm cho phép chạy lại mọi thứ.

## Lỗi thường gặp và cách sửa

Các cách sửa dưới đây là sửa hồ sơ và phép kiểm trong lab. Chúng không tự cho phép thay quyền, đổi lịch hay chạy lại task thật.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ giữ ảnh root Completed và bỏ I0 Failed | Mất lịch sử recovery; người nhận không xác định được child nào thuộc lần thử nào | Giữ O0/O1 cùng E01–E05; nối I0 và I1 bằng root, attempt, definition/cut và thời điểm |
| Ghi 21 counter của I0/I1 thành 21 chứng từ hiện có | Cộng hai attempt khác nhau, sai grain của snapshot | Ghi counter 9/12 riêng; readback C17 là 12 khóa duy nhất, đối chiếu manifest độc lập |
| Chấp nhận target chỉ vì VND/USD đúng | R03 có thể mất, hoặc R01/R02 sai payload bù nhau | Kiểm missing/extra/changed và duplicate theo full key trước totals; giữ cả dòng 0 |
| Cấp EDIT_DAC cho O-MON để mở hồ sơ nhanh | Quyền đọc log bị mở rộng sang sửa bảo vệ dữ liệu, vượt hợp đồng nhiệm vụ | Giữ READ_LOG theo scope đã duyệt; đưa metadata/reference phù hợp quyền thay vì tăng quyền |
| Đổi target để U-AB không còn thấy B sau P2 | Nhầm phạm vi persona với tập nguồn, làm hỏng dữ liệu của người còn quyền | Giữ C17 đủ 12 khóa; đánh giá observation P2 chỉ còn năm khóa A, giao ACCESS_OWNER xác minh |
| Gửi RUN-RAW hoặc thêm rawMessage vào RUN-INDEX | Audience log thô có thể rộng nội dung hơn nhu cầu ca trực; allowlist bị phá | Dùng projection các trường cho phép; kiểm cả giá trị, nơi lưu và quyền link, tách reference hạn chế |
| Ghi CPU null thành 0 hoặc coi request lỗi là no-grant | Biến thiếu quan sát thành kết luận số học/quyền sai | Giữ null + NOT_OBSERVED; tách ERROR/PARTIAL khỏi NO_BUSINESS_DATA và ghi evidence cần bổ sung |
| Ký SAP đã chạy chỉ vì oracle PASS | Code trong bộ nhớ không quan sát runtime, identity mapping hoặc lịch thật | Ghi PASS_FIXTURE, NOT_EXECUTED và HOLD_RUNTIME; nêu owner, bằng chứng thiếu, loại chữ ký được nhận |

## Bài thực hành

Các bài dùng đúng fixture, không chạy hoặc đổi SAP thật. Đọc đề và viết câu trả lời trước khi mở gợi ý. Các ca A–F độc lập, không lấy kết quả ca trước làm đầu vào ca sau.

### Bài 1. Chín, mười hai và hai mươi mốt

**Đầu vào:** E02 báo 9 dòng ghi, E04 báo 12; candidate partial thiếu R02/R07/R08. Root cuối Completed. Một bản bàn giao ghi “đã nạp 21 chứng từ, USD14500 đúng nên bàn giao”.

**Đầu ra cần nộp:** Count và tổng partial; count và tổng expected; giải thích ý nghĩa 21; ba bằng chứng phải có trước khi dùng kết luận cuối. Không yêu cầu chạy thêm flow để thử.

### Bài 2. Hai gói đều đúng tiền

**Đầu vào:** Ca X chỉ bỏ R03 khỏi target đầy đủ. Ca Y vẫn 12 khóa nhưng R01 tăng 100, R02 giảm 100. Policy và log như baseline.

**Đầu ra cần nộp:** Số dòng, totals và số missing/extra/changed của X/Y; cổng nào HOLD; một tiêu chí nghiệm thu ngắn có thể bắt cả hai mà không đổi expected cho khớp.

### Bài 3. Ca trực xem log có được xem công ty B?

**Đầu vào:** O-MON có READ_LOG. Một đề xuất thêm EDIT_DAC để “mở hồ sơ nhanh”, và gói gửi kèm raw chứng từ cho mọi ca trực. Đồng thời observation của U-A bị thêm R08, scalar không đổi.

**Đầu ra cần nộp:** Ba vấn đề khác nhau về chức năng, audience và payload. Tính count/total của U-A sai, nêu vì sao tiền đúng vẫn HOLD. Đề xuất bằng chứng tối thiểu người nhận cần, không cấp quyền mới.

### Bài 4. P2 không làm thay đổi số nguồn

**Đầu vào:** Target đủ C17. Tại 03:31Z, policy yêu cầu P2; observation U-AB vẫn dùng grant P1. Màn hình tổng đang hiển thị VND2150000/USD14500.

**Đầu ra cần nộp:** Expected U-AB theo P2, count và tổng phần ngoài quyền, kết luận dữ liệu so với kết luận quyền. Nêu có được sửa target để khớp expected U-AB hay không và ai cần xác minh tiếp.

### Bài 5. Log đủ tên, thiếu ngữ cảnh

**Đầu vào:** Ca A đổi F1 start thành 03:06Z, các end giữ nguyên. Ca B giữ timeline nhưng M0 được tái sử dụng từ C16. Ca C đổi I0 cpuMs từ null thành 0 nhưng cpuState vẫn NOT_OBSERVED. Ca D chỉ xóa log I0 khỏi chỉ mục.

**Đầu ra cần nộp:** Mỗi ca thiếu invariant nào; sai lệch thời gian của A tính theo phút; bằng chứng cần giữ hoặc bổ sung. Không coi bốn ca này là một sự cố tổng hợp.

### Bài 6. Viết phiếu kết thúc ca có điều kiện

**Đầu vào:** Tất cả assertion fixture PASS, chỉ mục có đủ trường an toàn. Chưa có evidence mapping persona trên consumer thật, schedule owner/consent thật và nơi lưu artifact đã kiểm audience. Một người yêu cầu ký “SAP đã chạy và sẵn sàng phát hành”.

**Đầu ra cần nộp:** Phiếu sáu đến mười dòng ghi cái gì PASS, cái gì UNKNOWN/HOLD, ba owner và ba nhóm evidence cần bổ sung. Chỉ rõ ký nhận tài liệu khác ký release. Không bịa log ID, approval hoặc tài khoản thật.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** Partial có 9 khóa, VND2100000/USD14500 minor. Expected12 khóa, VND2350000/USD14500. Thiếu R02 âm làm VND tăng200000, thiếu R07 làm giảm450000; R08 bằng0 không đổi tiền. Tổng chênh VND là−250000. Con số21 là cộng hai counter ghi của I0/I1, không phải snapshot current. Cần liên kết đúng root/child và definition/cohort, readback đủ key/payload cùng cut, và kiểm quyền consumer theo policy/identity; trạng thái cuối một mình không đủ.

**Bài 2.** X có11 dòng/11 khóa, VND2350000/USD14500 vẫn đúng; missing1, extra0, changed0 trên key chung. Y có12 dòng/12 khóa, totals cũng không đổi; missing0, extra0, changed2. Cả hai HOLD_DATA. Tiêu chí: cùng C17 và hợp đồng key/payload, actual phải có đúng mỗi khóa expected một lần và đúng mọi payload, bao gồm zero; totals riêng currency khớp là điều kiện bổ sung, không thay điều kiện dòng.

**Bài 3.** READ_LOG không bao gồm EDIT_DAC trong hợp đồng lab; việc mở hồ sơ không tự duyệt thay quyền. Raw chứng từ có audience khác chỉ mục ca trực nên không được gửi theo mặc định. U-A sai có6 dòng nhưng VND1000000/USD12000 không đổi vì R08=0; có một extra key B nên HOLD_ACCESS. Cho O-MON chỉ mục tối giản, owner và reference hạn chế phù hợp quyền; nhóm kiểm quyền được duyệt giữ evidence extra key trong kênh của họ, không gửi dữ liệu B ra mọi người.

**Bài 4.** P2 U-AB chỉ còn5 khóa R01–R05, VND1000000/USD12000. Quan sát P1 thừa5 khóa B, VND1150000/USD2500. Target C17 vẫn có thể PASS dữ liệu12 khóa; observation HOLD_ACCESS theo P2. Không sửa hoặc xóa chứng từ B chỉ để một persona không thấy B. ACCESS_OWNER/chủ consumer cần kiểm policy runtime, mapping và propagation đúng route; OPS_OWNER giữ bối cảnh phiên bản và thời điểm, không tự thay quyền.

**Bài 5.** A: F bắt đầu03:06 trong khi I1 kết thúc03:07, sớm1 phút, vi phạm thứ tự tiền nhiệm. B: input tái sử dụng không cùng cut C17. C: null chưa quan sát bị biến thành số0 mà trạng thái metric mâu thuẫn; cần giữ NOT_OBSERVED hoặc bổ sung evidence thực. D: mất lịch sử attempt lỗi và coverage chỉ mục; không kết luận chưa từng thất bại hoặc bảo đảm retry chỉ từ root cuối. Mỗi ca giữ HOLD/UNKNOWN của đúng liên kết, không dùng totals đúng để bỏ qua.

**Bài 6.** Có thể ghi: “HANDOVER_10_V1, SYNTHETIC. Data/key/payload và persona theo P1 PASS_FIXTURE. Chỉ mục trường an toàn PASS cho dữ liệu mẫu. SAP runtime NOT_EXECUTED, phát hành HOLD_RUNTIME. ACCESS_OWNER bổ sung identity/policy và readback consumer được phép. OPS_OWNER xác nhận runtime run, owner lịch/consent và next-run conditions. EVIDENCE_OWNER xác nhận nơi lưu, audience và retention. Ca trực chỉ ký nhận bộ tài liệu, chưa ký release.” Các evidence thật chỉ được thu trong phạm vi và qua kênh đã được cho phép.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một root log ID duy nhất chưa đủ chứng minh số lần thử của từng task?
2. Nếu source cut và definition không đổi nhưng consumer route thay đổi, kết luận quyền trước còn bao phủ đường mới không?
3. Khi log CPU không hiển thị số, điều gì phải được ghi thay vì tự điền 0?
4. “Không có grant”, “query hợp lệ không còn dòng trong kỳ” và “query lỗi” khác nhau ở điểm nào khi bàn giao?
5. Tại sao một chỉ mục đúng allowlist vẫn cần kiểm giá trị của evidenceRef và quyền nơi lưu?
6. Người nhận ký đã đọc được hồ sơ có đồng nghĩa họ được chạy lại chain hoặc ký release không?
7. Khi chuyển từ P1 sang P2 nhưng C17 vẫn giữ nguyên, những phiên bản và observation nào cần được ghi lại?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Trong hành vi retry được SAP mô tả, root được giữ nhưng child thất bại có log mới. Phải xem child ID, attempt, trạng thái và timeline để nhận diện I0/I1; đếm root không phân biệt các lần thử của item.

**Câu 2.** Không. Quyền được kiểm trên một route cụ thể với persona, policy và instant cụ thể. Route mới cần bằng chứng được duyệt riêng, vì observation AM_QUERY không chứng minh cache, export hoặc đường đọc khác.

**Câu 3.** Ghi chưa quan sát, ví dụ null/NOT_OBSERVED theo schema lab, cùng điều kiện metric nếu đã biết. Số 0 là một giá trị đo; ô trống có thể do loại object/activity hoặc điều kiện thu thập không đáp ứng, nên không được thay thế tùy ý.

**Câu 4.** No-grant mô tả entitlement; rỗng trong kỳ có thể là kết quả lọc hợp lệ của người có quyền; query lỗi chưa cho kết quả đầy đủ. Cần giữ state, context và evidence tương ứng. Không công bố số nghiệp vụ cho U-0 trong fixture và không gọi lỗi request là bằng chứng từ chối đúng.

**Câu 5.** Allowlist chỉ giới hạn tên trường, không bảo đảm mọi giá trị vô hại. Một reference có thể chứa định danh nhạy cảm hoặc trỏ tới tài liệu có audience sai; phải kiểm classification, phạm vi truy cập và retention, không dùng link để lách quyền.

**Câu 6.** Không. Ký nhận hồ sơ chỉ xác nhận khả năng tiếp quản tài liệu trong quyền được giao. Quyền hành động và quyết định release cần thẩm quyền, phạm vi và các cổng tương ứng; chúng được ghi thành trường riêng để tránh ủy quyền ngầm.

**Câu 7.** Giữ cut C17, definition DEF7 và lịch sử P1 để giải thích kết quả cũ; ghi policy P2, instant có hiệu lực 03:30Z và observation U-AB tại 03:31Z. Expected mới năm khóa chỉ áp dụng cho persona đó theo P2, không thay 12 chứng từ nguồn.

</details>

## Checklist nghiệm thu

Checklist này nghiệm thu bộ hồ sơ học tập; đánh dấu đủ không xác nhận đã vận hành hay phát hành SAP thật.

- [ ] Ghi đúng product/space, route, DEF7, cut C17, kỳ 2026-11, đơn vị amount và mốc quan sát trong phiếu.
- [ ] Giữ đủ E01–E05, hai quan sát root O0/O1 và liên kết I0/I1; không ghi đè trạng thái Failed cũ.
- [ ] Xác định F1 dùng H0/I1/M0, đúng C17 và kết thúc trước readback; ghi rõ giới hạn bằng chứng tái sử dụng.
- [ ] Tách counter I0=9/I1=12 khỏi snapshot current 12 khóa; không cộng chúng thành số chứng từ.
- [ ] Đối soát đủ full key duy nhất, missing/extra/changed đều 0 và payload đúng, không bỏ R03/R08 bằng 0.
- [ ] Kiểm riêng VND2350000 và USD14500 minor cho toàn ảnh; không cộng hai currency hoặc tự đổi NULL thành 0.
- [ ] Giữ ma trận chức năng và ma trận quyền dòng riêng; O-MON chỉ có hành động trong hợp đồng, không có payload nghiệp vụ.
- [ ] Đủ observation bảy persona theo đúng context; tách NO_BUSINESS_DATA khỏi ERROR/PARTIAL và kết quả lọc rỗng.
- [ ] Khi xét P2, kiểm U-AB chỉ còn R01–R05 tại instant/route đã chốt; giữ nguyên C17 đầy đủ cho tập nguồn.
- [ ] RUN-INDEX chỉ có trường cho phép; giá trị, reference, audience và nơi lưu được xét riêng, không nhúng rawMessage/sqlText/bí mật.
- [ ] Giữ null/NOT_OBSERVED khi thiếu metric; mỗi HOLD/UNKNOWN có owner và điều kiện xem lại, không bịa nguyên nhân hoặc approval.
- [ ] Phiếu kết thúc giữ SYNTHETIC, NOT_EXECUTED, HOLD_RUNTIME và phân biệt ký nhận hồ sơ, nghiệm thu dữ liệu, quyết định release.

## 8. Đọc hồ sơ bằng mắt người nhận

Trước khi giao một gói thật, người soạn nên thử đi từ câu hỏi tới bằng chứng như một người chưa tham gia xử lý sự cố. Có tìm được root và task lỗi không? Có biết count21 ở grain nào không? Có thấy rằng U-0 không có grant, còn O-MON có quyền log nhưng không có quyền đọc doanh thu không? Có phân biệt được bản P2 với data cut C17 không?

Một tiêu chuẩn hữu ích là mỗi kết luận quan trọng có đủ **phạm vi, instant, evidence và owner**. “Quyền đúng” thiếu persona/route; “đã chạy” thiếu root/child/definition; “đủ dữ liệu” thiếu snapshot/expected; “đã bàn giao” thiếu audience/người nhận. Khi một thành phần chưa có, ghi rõ điều chưa được chứng minh.

Không phóng đại tính tự động. Một file chứa bốn chữ ký hoặc một oracle in PASS không chứng minh người ký thật, quyền thật, khả năng phục hồi thật hay toàn bộ chính sách tổ chức. Giá trị của bài là thiết kế được phép kiểm để những chỗ đó không bị bỏ quên.

Khi sang môi trường SAP được giao, giữ baseline và vai trò phân tách, rồi chỉ quan sát hoặc thực hiện bước đã được phê duyệt. Nếu cần thay quyền, đổi owner, chạy lại, đặt lịch hoặc công bố một artifact, đó là hành động riêng cần đúng thẩm quyền và phạm vi. Nội dung bài học không tự cấp phép làm chúng.

## Tài liệu tham khảo

Các trang SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**. Khi áp dụng, kiểm lại release, loại space, loại object và consumer thực tế. Schema HANDOVER_10, persona, số liệu, code, owner và ngưỡng quyết định đều là thiết kế học tập của bài, không phải metadata chuẩn hoặc bộ test do SAP cung cấp.

1. [Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md): phạm vi log lịch sử, object/activity, duration, metric và quyền quan sát.
2. [Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md): root/child, lịch sử, retry và log ID của subtask.
3. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): deployed flow theo space và chi tiết lần chạy.
4. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách định nghĩa design-time với runtime đang sử dụng.
5. [Scheduling Data Integration Tasks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/scheduling-data-integration-tasks-7fa0762.md): lịch, owner, consent và quyền cần xác minh.
6. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): tác vụ/permission, global và scoped privileges.
7. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): bảo vệ mức dòng, permissions entity và giới hạn loại space.
8. [Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): identifier/criteria và người không có ID liên kết; không quy định mọi hình thức phản hồi consumer.
