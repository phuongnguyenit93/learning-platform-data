# Kết hợp lịch sử Git với mức độ thường xuyên thay đổi của mã

## Mục tiêu bài học

Một file được sửa nhiều lần chưa chắc có thiết kế xấu. Nó có thể nằm ở trung tâm của sản phẩm, nhận yêu cầu mới thường xuyên hoặc là một điểm tích hợp có chủ đích. Ngược lại, một class ít được sửa vẫn có thể chứa trách nhiệm chồng lấn, phụ thuộc khó hiểu hoặc lỗi nghiêm trọng. Vì vậy, **lịch sử Git là bằng chứng về cách mã đã thay đổi**, không phải phán quyết tự động về chất lượng thiết kế.

Bài học **“Kết hợp lịch sử Git với mức độ thường xuyên thay đổi của mã”** hướng dẫn cách dùng commit history, change frequency, code churn và co-change để tìm những vùng mã cần điều tra. Ta sẽ kết hợp các tín hiệu này với cấu trúc hiện tại, ngữ cảnh nghiệp vụ, test, issue và code review để kiểm chứng giả thuyết về code smell.

Nội dung thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó chọn kỹ thuật refactoring phù hợp dựa trên bằng chứng. Lịch sử Git giúp trả lời những câu hỏi quan trọng: vùng mã nào thường xuyên bị chạm tới, những file nào hay thay đổi cùng nhau, thay đổi có tập trung vào một trách nhiệm hay lan qua nhiều boundary, và một lần thêm tính năng thường phải sửa bao nhiêu nơi?

Sau bài học, bạn có thể:

- Phân biệt **change frequency**, **code churn**, **recency** và **co-change**.
- Dùng `git log`, `git blame`, `git show`, `git diff` và `--numstat` để thu thập bằng chứng thay đổi.
- Chọn cửa sổ thời gian, phạm vi branch và loại commit phù hợp với câu hỏi điều tra.
- Tìm hotspot bằng tần suất thay đổi và churn, đồng thời hiểu giới hạn của từng chỉ số.
- Đọc co-change để phát hiện nhóm file thường được sửa trong cùng một thay đổi.
- Liên hệ tín hiệu lịch sử với Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery.
- Tính các chỉ số co-change như support, conditional probability và Jaccard similarity.
- Loại nhiễu do merge, rename, formatting, generated code, vendor code và commit quá lớn.
- Xác minh giả thuyết bằng code hiện tại, test, issue, review và kiến thức domain.
- Viết một kết luận review có bằng chứng, giới hạn và hành động refactoring phù hợp.

## 1. Lịch sử Git cho biết điều gì?

Git lưu các snapshot và quan hệ giữa commit. Khi xem lịch sử một file hoặc thư mục, ta có thể quan sát:

- File được sửa trong bao nhiêu commit.
- Những thay đổi xảy ra gần đây hay đã lâu.
- Số dòng thêm và xóa theo thời gian.
- Những file khác thường xuất hiện trong cùng commit.
- Ai tham gia thay đổi và thay đổi có tập trung vào một nhóm hay không.
- Một thay đổi nghiệp vụ thường kéo theo những khu vực nào.
- Một vùng mã có lịch sử sửa lỗi, rollback hoặc refactor lặp lại hay không.

Các quan sát này giúp **định vị vùng cần đọc sâu**. Chúng không trực tiếp cho biết code có đúng, dễ hiểu, an toàn hay có một smell cụ thể.

Ví dụ:

- Một `PricingEngine` có nhiều commit vì chính sách giá thường xuyên đổi. Đây có thể là trách nhiệm hợp lý của nó.
- Một `EnrollmentController` bị sửa trong hầu hết tính năng ghi danh, thanh toán, chứng nhận và thông báo. Điều này có thể gợi ý controller đang biết quá nhiều hoặc đóng vai trò điều phối quá rộng.
- Hai file `InvoiceCalculator` và `InvoiceSummary` thường xuyên được sửa cùng nhau. Có thể chúng chia sẻ một quy tắc, hoặc chỉ thường được cập nhật trong cùng một feature.
- Một hàm dài có nhiều lần sửa vì các yêu cầu độc lập liên tục thêm nhánh. Lịch sử làm giả thuyết Long Method đáng kiểm tra hơn, nhưng cần đọc logic và test để xác nhận.

**Lịch sử cho thấy hành vi thay đổi đã xảy ra; code và ngữ cảnh giải thích vì sao.**

## 2. Bốn khái niệm không nên đánh đồng

### 2.1. Change frequency — tần suất thay đổi

Đếm số commit có chạm tới file hoặc vùng mã trong một cửa sổ thời gian.

Ví dụ: `EnrollmentService.ts` xuất hiện trong 18 commit trong 90 ngày.

Tần suất cao có thể phản ánh:

- Nghiệp vụ biến động.
- File là điểm tích hợp trung tâm.
- API của file được nhiều feature sử dụng.
- File có trách nhiệm quá rộng.
- Thay đổi nhỏ phải chạm vào cùng một file vì coupling.

Tần suất không nói mỗi commit thay đổi bao nhiêu dòng hoặc có rủi ro lớn hay nhỏ.

### 2.2. Code churn — lượng mã thay đổi

Code churn thường được ước lượng bằng tổng số dòng thêm và xóa:

\[
Churn = LinesAdded + LinesDeleted
\]

Ví dụ, một commit thêm 80 dòng và xóa 50 dòng có churn là 130 dòng theo cách tính này. Đây là phép đo khối lượng diff, không phải số dòng code mới còn tồn tại.

Churn cao có thể đến từ:

- Tái cấu trúc lớn.
- Đổi tên hoặc di chuyển file.
- Sinh lại code.
- Format toàn bộ file.
- Thay đổi logic phức tạp.
- Một tính năng mới có nhiều yêu cầu.

Không thể kết luận churn cao là chất lượng thấp. Cần xem loại thay đổi và mục đích commit.

### 2.3. Recency — độ gần của lần thay đổi gần nhất

Recency cho biết một file vừa được sửa gần đây hay đã ổn định lâu.

Một file có 20 commit trong 3 năm nhưng không đổi trong 10 tháng khác với file có 8 commit trong 2 tuần gần đây. Hai file có cùng tổng commit nhưng nhịp thay đổi khác nhau.

Recency giúp xác định vùng mã đang hoạt động trong giai đoạn hiện tại, nhưng không chứng minh có smell.

### 2.4. Co-change — thay đổi đồng thời

Co-change đo mức độ hai hoặc nhiều file cùng xuất hiện trong một commit hoặc một nhóm thay đổi có cùng mục đích.

Ví dụ:

- `EnrollmentService.ts` và `EnrollmentPolicy.ts` cùng thay đổi trong 12 commit.
- `InvoicePdfRenderer.ts` và `InvoiceCsvRenderer.ts` cùng thay đổi trong 9 commit.
- `CourseController.ts`, `CourseRepository.ts`, `NotificationService.ts` cùng thay đổi trong các commit thêm tính năng.

Co-change có thể gợi ý quan hệ thay đổi giữa các file. Nhưng nó không chứng minh một file phụ thuộc trực tiếp vào file kia; hai file có thể cùng được sửa vì cùng phục vụ một feature.

### So sánh nhanh

| Chỉ số | Câu hỏi | Không trả lời được |
| --- | --- | --- |
| Change frequency | File xuất hiện trong bao nhiêu commit? | Mỗi lần thay đổi lớn hay nhỏ? |
| Churn | Bao nhiêu dòng được thêm/xóa? | Mã mới có tốt hơn không? |
| Recency | File vừa được sửa khi nào? | Vì sao file được sửa? |
| Co-change | File nào thường được sửa cùng nhau? | Quan hệ đó là coupling hay cùng feature? |

## 3. Chọn đúng phạm vi lịch sử trước khi đếm

Kết quả phụ thuộc vào cách chọn phạm vi. Trước khi chạy lệnh, hãy ghi rõ:

- Repository và branch đang phân tích.
- Thời điểm bắt đầu/kết thúc.
- Có tính merge commit không?
- Có tính commit revert không?
- Phạm vi file, package hay toàn repo?
- Có loại trừ generated/vendor/build output không?
- Rename có được theo dõi không?
- Commit history có bị squash hoặc rewrite không?

Một báo cáo “file có 30 commit” thiếu ý nghĩa nếu không biết đó là 30 commit trên main, 30 commit trên mọi branch hay 30 commit trong 30 ngày.

### Cửa sổ thời gian

Chọn cửa sổ theo nhịp phát triển:

- 30 ngày: xem vùng thay đổi gần đây trong sản phẩm phát hành thường xuyên.
- 90 ngày: cân bằng giữa hoạt động gần đây và số mẫu quan sát.
- 6–12 tháng: nhìn xu hướng dài hơn, phù hợp hệ thống có chu kỳ nghiệp vụ theo quý/năm.
- Từ ngày phát hành lớn: so sánh trước và sau một thay đổi kiến trúc.

Đây là gợi ý để bắt đầu, không phải ngưỡng bắt buộc. Nếu hệ thống có mùa vụ, cửa sổ 30 ngày có thể bỏ lỡ một đợt nghiệp vụ chỉ xảy ra mỗi học kỳ.

## 4. Thu thập lịch sử bằng Git

### 4.1. Xem lịch sử commit của một file

```bash
git log --oneline --follow -- path/to/EnrollmentService.ts
```

- `--oneline` hiển thị commit ngắn gọn.
- `--follow` cố gắng theo lịch sử rename của một file.
- `-- path` giới hạn kết quả vào file đó.

`--follow` có giới hạn, đặc biệt khi file bị copy, chia tách hoặc lịch sử rewrite. Với thay đổi package rộng, hãy kiểm tra cả thư mục và lịch sử commit liên quan.

### 4.2. Giới hạn thời gian

```bash
git log --since="90 days ago" --oneline -- path/to/module
```

Có thể thay cửa sổ bằng ngày rõ ràng:

```bash
git log --since="2026-01-01" --until="2026-03-31" --oneline -- path/to/module
```

Ngày trong ví dụ chỉ minh họa cú pháp. Khi so sánh các báo cáo, dùng cùng một timezone, mốc thời gian và branch.

### 4.3. Xem file nào thay đổi trong từng commit

```bash
git log --since="90 days ago" --name-only --format="COMMIT %h %ad %s" --date=short -- path/to/module
```

Lệnh giúp quan sát các file thường đi cùng nhau. Để phân tích tự động, cần parse ranh giới commit rõ ràng; đừng chỉ đếm số lần tên file xuất hiện trong output mà quên một commit có thể liệt kê file nhiều lần qua rename/copy.

### 4.4. Đếm dòng thêm và xóa

```bash
git log --since="90 days ago" --no-merges --format= --numstat -- path/to/module
```

`--numstat` trả về số dòng thêm, số dòng xóa và đường dẫn. File binary thường có dấu gạch ngang thay cho số dòng. Rename có thể xuất hiện dưới dạng đường dẫn mới hoặc cặp đường dẫn tùy cách Git phát hiện.

### 4.5. Xem thay đổi của một commit

```bash
git show --stat --oneline <commit>
git show --format=fuller --find-renames <commit> -- path/to/module
```

Dùng `--stat` để xem phạm vi; dùng diff để đọc nội dung và xác định commit đó là feature, bug fix, formatting hay refactor.

### 4.6. Xem ai sửa dòng hiện tại

```bash
git blame -w -- path/to/EnrollmentService.ts
```

`git blame` gắn dòng hiện tại với commit cuối cùng làm thay đổi dòng đó. Nó không phải công cụ đánh giá trách nhiệm cá nhân. Một người có thể chỉ áp dụng patch, merge hoặc format; tác giả ban đầu có thể đã thay đổi vai trò. Dùng blame để tìm commit và ngữ cảnh, không dùng để xếp hạng con người.

## 5. Đếm tần suất thay đổi một cách nhất quán

Một cách đơn giản để đếm commit chạm tới một file:

```bash
git log --since="90 days ago" --no-merges --format="%H" -- path/to/EnrollmentService.ts
```

Số dòng kết quả là số commit được tính trong phạm vi đó. Nếu muốn xem cả merge commit, bỏ `--no-merges`, nhưng phải dùng cùng quy tắc khi so sánh các file.

Đếm theo thư mục:

```bash
git log --since="90 days ago" --no-merges --format="%H" -- path/to/enrollment/
```

Lệnh trên đếm commit có thay đổi ít nhất một path trong thư mục; một commit sửa 10 file trong thư mục vẫn chỉ là một commit cho phép đếm này. Đừng cộng số lần xuất hiện của từng file rồi gọi đó là số commit của package.

### Hai cách tính khác nhau

- **Commit frequency per file:** số commit duy nhất có chạm file.
- **File touch count:** số lần file xuất hiện trong các bản ghi thay đổi.

Nếu một commit có rename hoặc copy, file touch count có thể khác số commit duy nhất. Báo cáo cần ghi rõ đang dùng cách nào.

### Không đếm nhầm merge

Merge commit có thể chứa nhiều file do tích hợp branch, nhưng không nhất thiết đại diện cho một lần phát triển độc lập của từng file. Nhiều phân tích chọn `--no-merges` để đo thay đổi từ commit thường. Tuy nhiên, nếu nhóm chủ yếu squash merge hoặc chỉ có merge commit được lưu, loại bỏ merge có thể làm mất phần lớn dữ liệu.

Hãy kiểm tra workflow Git trước khi chọn bộ lọc.

## 6. Tính churn và đọc nó đúng cách

Với mỗi file trong một cửa sổ:

\[
Churn(file) = \sum Added(file) + \sum Deleted(file)
\]

Ví dụ:

| File | Commit chạm tới | Dòng thêm | Dòng xóa | Churn |
| --- | ---: | ---: | ---: | ---: |
| `EnrollmentService.ts` | 18 | 420 | 310 | 730 |
| `EnrollmentPolicy.ts` | 7 | 95 | 40 | 135 |
| `CourseMapper.ts` | 3 | 240 | 220 | 460 |
| `GeneratedClient.ts` | 2 | 2,500 | 2,300 | 4,800 |

`GeneratedClient.ts` có churn cao nhất, nhưng có thể chỉ được sinh lại từ schema. Nếu không phân loại generated code, báo cáo hotspot sẽ bị sai lệch.

### Churn tuyệt đối và churn tương đối

- Churn tuyệt đối giúp thấy khối lượng diff.
- Churn tương đối có thể so với kích thước file hoặc module, nhưng mẫu số cần được định nghĩa cẩn thận.

Một file 100 dòng có churn 300 khác file 20.000 dòng có churn 300. Tuy nhiên, chia churn cho LOC hiện tại cũng có giới hạn: LOC thay đổi theo thời gian, file bị split/merge và generated code làm mẫu số không ổn định.

Nếu dùng tỷ lệ, ghi rõ công thức và snapshot LOC được lấy ở thời điểm nào. Không so các tỷ lệ được tính bằng cách khác nhau.

## 7. Hotspot: kết hợp tần suất và churn

Một **change hotspot** là vùng mã vừa thay đổi thường xuyên vừa có lượng thay đổi đáng kể trong một cửa sổ. Có thể bắt đầu bằng ma trận:

| | Churn thấp | Churn cao |
| --- | --- | --- |
| Frequency thấp | Tương đối ổn định trong cửa sổ | Ít lần nhưng mỗi lần thay đổi lớn |
| Frequency cao | Sửa nhỏ, lặp lại thường xuyên | Hotspot cần ưu tiên đọc sâu |

Hotspot có thể đáng xem trước vì nó tiêu tốn nhiều hoạt động phát triển. Nhưng hotspot không đồng nghĩa code smell.

Ví dụ:

- File schema được sinh lại thường xuyên: churn cao nhưng không phải hotspot thiết kế cần refactor.
- File cấu hình feature flag thay đổi nhiều: frequency cao có thể là chủ đích.
- Một class xử lý nhiều loại chính sách và liên tục đổi theo yêu cầu khác nhau: frequency và churn cao có thể củng cố giả thuyết Large Class.
- Một module có bug lặp lại ở cùng vùng: history có thể cho thấy hotspot rủi ro cần test và điều tra sâu.

### Một điểm số sàng lọc đơn giản

Có thể xếp hạng bằng hai tín hiệu đã chuẩn hóa:

\[
HotspotScore = NormalizedFrequency \times NormalizedChurn
\]

Công thức chỉ là cách sắp xếp để ưu tiên đọc, không phải chỉ số chất lượng chuẩn. Nếu một biến bằng 0, score có thể bằng 0 dù file vừa có một thay đổi cực lớn; do đó vẫn nên giữ các danh sách top frequency và top churn riêng.

Không đặt ngưỡng phổ quát. Dùng phân vị trong cùng repository và cùng cửa sổ thời gian, sau đó xác minh bằng nội dung diff.

## 8. Co-change: tìm file thường thay đổi cùng nhau

Giả sử trong 40 commit liên quan đến enrollment:

- `EnrollmentService.ts` xuất hiện trong 20 commit.
- `EnrollmentPolicy.ts` xuất hiện trong 15 commit.
- Cả hai cùng xuất hiện trong 12 commit.

Ta có thể tính:

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

Trong ví dụ:

\[
P(Policy|Service) = \frac{12}{20} = 0.60
\]

Nghĩa là 60% commit chạm `EnrollmentService.ts` cũng chạm `EnrollmentPolicy.ts`, trong phạm vi dữ liệu đã chọn.

Đây là tín hiệu liên kết thay đổi. Nó chưa chứng minh một file gọi file kia hoặc hai file phải được hợp nhất.

### 8.1. Support

\[
Support(A,B) = \frac{CoChange(A,B)}{TotalCommits}
\]

Support cho biết cặp file xuất hiện cùng nhau trong bao nhiêu phần của toàn bộ commit đang xét. Nếu support rất thấp, cặp có thể chỉ cùng thay đổi một lần trong một đợt migration.

### 8.2. Conditional probability

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

Đo tỷ lệ commit chạm A cũng chạm B. Chiều ngược lại có thể khác:

\[
P(A|B) = \frac{CoChange(A,B)}{Changes(B)}
\]

Nếu A xuất hiện trong 20 commit, B trong 4 commit và cùng nhau 4 lần:

- `P(B|A)=4/20=0.20`
- `P(A|B)=4/4=1.00`

Điều đó có nghĩa mọi thay đổi của B đều đi cùng A, nhưng phần lớn thay đổi của A không cần B. Có thể B phụ thuộc về thay đổi vào A nhiều hơn chiều ngược lại.

### 8.3. Jaccard similarity

\[
J(A,B) =
\frac{CoChange(A,B)}
{Changes(A)+Changes(B)-CoChange(A,B)}
\]

Jaccard đo tỷ lệ giao giữa hai tập commit so với hợp của chúng.

Với A có 20 commit, B có 4 commit, cùng nhau 4 lần:

\[
J(A,B)=\frac{4}{20+4-4}=0.20
\]

Jaccard hữu ích khi so cặp file có tần suất khác nhau, nhưng vẫn chịu ảnh hưởng bởi cửa sổ thời gian và cách phân nhóm commit.

## 9. Ví dụ đọc co-change mà không kết luận vội

Giả sử lịch sử cho thấy:

| File A | File B | Commit A | Commit B | Co-change | P(B\|A) |
| --- | --- | ---: | ---: | ---: | ---: |
| `EnrollmentService` | `EnrollmentPolicy` | 20 | 15 | 12 | 0.60 |
| `CourseController` | `NotificationService` | 18 | 9 | 7 | 0.39 |
| `InvoicePdfRenderer` | `InvoiceCsvRenderer` | 10 | 8 | 6 | 0.60 |
| `UserProfile` | `BuildConfig` | 12 | 3 | 2 | 0.17 |

Các giả thuyết có thể đặt ra:

- Service và policy cùng thay đổi vì chính sách ghi danh được điều phối tại service. Có thể hợp lý, hoặc service đang chứa logic policy.
- Controller và Notification cùng thay đổi khi thêm tính năng course. Có thể là workflow cần phối hợp, hoặc controller biết quá nhiều.
- Hai renderer cùng thay đổi có thể là do format output dùng chung quy tắc, hoặc do mỗi lần thêm field phải sửa cả hai bản sao.
- UserProfile và BuildConfig cùng xuất hiện có thể do commit release lớn; không nên suy ra coupling.

Co-change giúp đặt câu hỏi tốt hơn. **Chỉ đọc diff và ngữ cảnh mới giúp trả lời câu hỏi đó.**

## 10. Từ co-change đến Shotgun Surgery

Shotgun Surgery xảy ra khi một thay đổi nghiệp vụ đơn lẻ buộc phải sửa nhiều nơi nhỏ, phân tán. Lịch sử Git có thể giúp phát hiện mẫu này:

- Các commit có cùng mục đích thường chạm nhiều package.
- Một feature nhỏ lặp lại cùng nhóm file qua nhiều release.
- Một quy tắc nghiệp vụ được sửa trong nhiều implementation.
- Thay đổi một enum hoặc trạng thái kéo theo nhiều switch ở caller.
- Một API thay đổi làm nhiều adapter, mapper và controller cùng sửa.

Ví dụ, mỗi lần thêm trạng thái ghi danh, nhóm phải sửa:

```text
EnrollmentStatus.ts
EnrollmentService.ts
EnrollmentController.ts
PaymentAdapter.ts
NotificationHandler.ts
CertificateService.ts
EnrollmentReport.ts
```

Nếu đây là một lần thay đổi vì nhiều boundary thật sự cần biết status, không nhất thiết là smell. Nhưng nếu cùng một logic mapping hoặc validation bị lặp ở nhiều nơi, lịch sử co-change củng cố giả thuyết Shotgun Surgery hoặc Duplicate Code.

### Cách xác minh

1. Chọn các commit có cùng loại yêu cầu, không gom tất cả commit bất kỳ.
2. Ghi file và package được sửa trong từng commit.
3. Nhóm các commit theo feature/issue.
4. Xem có một cụm file lặp lại qua nhiều yêu cầu tương tự không.
5. Đọc diff để xác định cùng một rule có bị sao chép không.
6. Xem API boundary và quyền sở hữu từng file.
7. Đề xuất một abstraction hoặc nơi sở hữu chung chỉ khi semantics thực sự chung.

## 11. Liên hệ với Long Method

Lịch sử Git có thể làm lộ một hàm thường xuyên được mở rộng:

- Cùng một method xuất hiện trong nhiều commit feature.
- Mỗi lần thay đổi thêm một nhánh điều kiện.
- Nhiều issue không liên quan cùng sửa một method.
- Một bug fix trong method kéo theo sửa nhiều test case khác nhau.
- Diff cho thấy logic validation, pricing, formatting và persistence cùng nằm trong một method.

Đây là tín hiệu để kiểm tra **Long Method**.

### Quy trình xác minh

- Đọc method hiện tại và xác định các đoạn có mục đích riêng.
- Xem các commit gần đây đã thêm loại logic nào.
- Nhóm thay đổi theo lý do nghiệp vụ: validation, policy, mapping, I/O, formatting.
- Xác định method có nhiều lý do thay đổi độc lập không.
- Xem test có thể kiểm từng phần logic mà không cần dựng toàn bộ workflow không.

Nếu các đoạn có cohesion thấp, có thể cân nhắc Extract Method, Extract Class hoặc tách domain policy. Nếu method dài nhưng thực hiện một thuật toán tuyến tính, ổn định và dễ kiểm tra, độ dài đơn thuần không đủ để refactor.

## 12. Liên hệ với Large Class

Một class có thể là hotspot vì nó là nơi tập trung nhiều thay đổi từ các nhóm nghiệp vụ khác nhau.

Dấu hiệu lịch sử:

- Nhiều commit có issue/feature khác loại cùng sửa một class.
- Số contributor thay đổi class cao hơn các class cùng package.
- Churn lặp lại ở các vùng method/field khác nhau.
- Một lần release phải sửa nhiều phần không liên quan trong cùng file.
- Class thường được chạm khi thay đổi pricing, enrollment, notification và reporting.

### Kiểm chứng trong code

- Nhóm method theo lý do thay đổi.
- Kiểm tra field nào được dùng bởi nhóm method nào.
- Tìm collaborator và dependency có xu hướng thuộc các capability khác nhau.
- Xem class có nhiều public API phục vụ consumer không liên quan không.
- Dùng test coverage và call site để xác định boundary thực.

Nếu nhiều nhóm method có dữ liệu và invariant riêng, cân nhắc Extract Class hoặc tách service theo capability. Nếu class là facade có chủ đích, thay đổi thường xuyên có thể là trách nhiệm hợp lý của facade.

## 13. Liên hệ với Duplicate Code

Co-change là tín hiệu hữu ích để tìm bản sao logic:

- Hai file có tên hoặc cấu trúc tương tự cùng được sửa qua nhiều commit.
- Một bug fix được áp dụng gần như giống nhau ở nhiều nơi.
- Một field mới phải được thêm vào nhiều mapper hoặc formatter.
- Các test thay đổi cùng lúc vì cùng một quy tắc được triển khai ở nhiều implementation.

Nhưng co-change cao không chứng minh code bị duplicate. Hai module có thể cùng cần thay đổi vì một contract chung.

### Cách kiểm chứng

1. Dùng diff để xác định đoạn logic tương tự.
2. So sánh điều kiện, thứ tự thao tác và edge case.
3. Xác nhận chúng có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp.
4. Tìm lịch sử bug fix: lỗi ở bản A có được sửa tương ứng ở B không?
5. Xem test có cùng expectation hay khác nhau có chủ đích.
6. Nếu semantics chung, cân nhắc Extract Function/Module hoặc dùng policy chung.
7. Nếu semantics đã tách biệt, giữ riêng và ghi rõ lý do.

Không tạo abstraction chỉ vì hai đoạn code trông giống nhau. Một abstraction sai có thể buộc hai quy tắc khác nhau thay đổi cùng nhau.

## 14. Liên hệ với Feature Envy

Feature Envy xuất hiện khi một method ở class A thường xuyên đọc dữ liệu hoặc gọi hành vi của class B để thực hiện công việc chủ yếu thuộc về B.

Lịch sử Git không đo trực tiếp số field được truy cập, nhưng có thể gợi ý:

- Method ở A thay đổi mỗi lần cấu trúc dữ liệu B thay đổi.
- Commit sửa B thường kéo theo sửa A ở cùng khu vực logic.
- Một nhóm method trong A có co-change cao với model hoặc policy B.
- Bug fix về rule của B thường được thực hiện trong A.

### Xác minh

- Đếm/đọc các field và method của B mà method A dùng.
- Xác định nơi sở hữu invariant và dữ liệu.
- Kiểm tra method có đang chỉ chuyển tiếp lời gọi hay thật sự chứa policy.
- Xem các consumer khác có cần logic đó không.
- Cân nhắc Move Method hoặc đưa behavior vào domain service/policy thích hợp.

Co-change giữa A và B có thể chỉ phản ánh một feature thay đổi cả hai. Chỉ chuyển method nếu ownership và cohesion ủng hộ quyết định đó.

## 15. Liên hệ với Inappropriate Intimacy và dependency

Nếu hai class thường xuyên thay đổi cùng nhau, hãy xem chúng có đang biết quá nhiều chi tiết nội bộ của nhau không:

- A đọc private state của B qua nhiều getter.
- B nhận toàn bộ object A trong khi chỉ cần một ID hoặc value.
- Hai module dùng chung nhiều kiểu nội bộ.
- Một thay đổi field của B làm nhiều caller phải sửa.
- Public API lộ implementation detail.

Lịch sử co-change có thể gợi ý boundary bị rò, nhưng cần đọc import, API, call site và ownership. Một aggregate có nhiều class cùng thay đổi theo invariant có thể là thiết kế đúng.

## 16. Phân biệt co-change do coupling với co-change do cùng feature

Đây là một trong những lỗi diễn giải thường gặp.

### Co-change do coupling

- Hai file cùng thay đổi qua nhiều feature khác nhau.
- Một thay đổi ở file A thường buộc chỉnh logic trong B.
- Diff cho thấy B lặp lại hoặc bù trừ implementation của A.
- Hai file có nhiều dependency trực tiếp hoặc chia sẻ state.
- Commit nhỏ cũng thường phải chạm cả hai.

### Co-change do cùng feature

- Hai file cùng được sửa vì một use case xuyên tầng.
- Một commit feature thêm API ở A và consumer ở B.
- Hai file có boundary rõ và giao tiếp qua contract ổn định.
- Chúng không nhất thiết thay đổi cùng nhau khi feature khác đổi.
- Commit chỉ lớn vì nhóm gộp nhiều task liên quan.

Hãy dùng issue, pull request, commit message và diff để phân biệt. Một commit gộp 20 file vì feature lớn không tương đương 20 file bị coupling chặt.

## 17. Phân tích lịch sử theo nhóm commit có cùng mục đích

Thay vì tính co-change trên mọi commit, có thể tạo nhóm theo:

- Issue/ticket ID trong commit message.
- Pull request hoặc merge request.
- Feature flag/feature branch.
- Loại thay đổi: bug fix, feature, refactor, migration.
- Release hoặc mốc triển khai.
- Nhóm thay đổi có cùng nguyên nhân nghiệp vụ.

Ví dụ:

| Nhóm yêu cầu | File thay đổi | Quan sát |
| --- | --- | --- |
| Thêm trạng thái WAITING | Service, policy, API mapper, test | Cần xác minh contract status |
| Sửa lỗi PDF rounding | PDF renderer, money formatter, test | Có thể có logic định dạng chung |
| Đổi email template | Template, notification adapter | Co-change có thể là quan hệ đúng |
| Thêm tenant limit | Enrollment policy, tenant config, controller | Cần xác định ownership policy |

Nếu hệ thống không có issue ID hoặc PR metadata, commit message có thể không đủ để nhóm chính xác. Hãy ghi rõ độ tin cậy thấp thay vì tự gán mục đích.

## 18. Các lệnh Git hữu ích khi điều tra

### Lịch sử và tần suất

```bash
git log --since="90 days ago" --no-merges --oneline -- path/to/file
git log --since="90 days ago" --no-merges --format="%H" -- path/to/file
git log --since="90 days ago" --name-only --format="COMMIT %h %s" -- path/to/module
```

### Churn

```bash
git log --since="90 days ago" --no-merges --format= --numstat -- path/to/module
```

### Theo dõi lịch sử rename

```bash
git log --follow --find-renames --oneline -- path/to/file
```

### Xem blame và diff

```bash
git blame -w -- path/to/file
git show --stat --find-renames <commit>
git diff <base>..<head> -- path/to/module
```

### Xem commit liên quan tới bug hoặc feature

```bash
git log --all --grep="ENROLLMENT-" --oneline
git log --since="90 days ago" --author="developer@example.com" --oneline
```

Lệnh lọc theo author có thể hữu ích để truy vết lịch sử kỹ thuật, nhưng không dùng để đánh giá năng suất hoặc năng lực cá nhân. Thông tin author có thể thay đổi theo email, bot, squash merge và cấu hình Git.

## 19. Đọc commit message, issue và pull request cùng với diff

Commit message ngắn thường không đủ giải thích nguyên nhân. Khi một file là hotspot, hãy chọn một số commit đại diện:

- Commit có churn cao nhất.
- Commit chạm file cùng nhiều package.
- Commit sửa bug lặp lại.
- Commit gần nhất.
- Commit có thay đổi hành vi quan trọng.
- Commit có refactor lớn hoặc rename.

Với từng commit:

1. Đọc subject và body.
2. Tìm issue/PR liên quan nếu có.
3. Đọc diff, không chỉ stat.
4. Xác định mục đích: feature, bug fix, refactor, formatting, generated update.
5. Xem test được thêm/sửa.
6. Kiểm tra thay đổi có lặp lại ở file khác không.
7. Ghi giả thuyết và mức độ chắc chắn.

Một commit "fix enrollment" có thể sửa nhiều file vì contract thật sự xuyên tầng. Chỉ khi nhiều thay đổi nhỏ lặp lại và cùng sửa một rule ở nhiều nơi mới có cơ sở mạnh hơn để nghi ngờ Shotgun Surgery hoặc Duplicate Code.

## 20. Lọc nhiễu để số liệu không đánh lừa

Một báo cáo Git cần có quy tắc loại trừ hoặc phân loại:

- **Generated code:** file sinh từ schema/API có churn lớn nhưng không phải nơi thiết kế logic.
- **Vendor/dependency:** mã bên ngoài được cập nhật theo version.
- **Formatting:** thay đổi whitespace, lint hoặc formatter có thể chạm nhiều file.
- **Rename/move:** có thể làm churn hoặc file frequency tăng nếu rename detection không nhất quán.
- **Mass migration:** đổi tên API, import path hoặc schema trên diện rộng.
- **Merge commit:** có thể phản ánh tích hợp branch hơn là sửa code độc lập.
- **Release/version file:** được cập nhật thường xuyên theo quy trình phát hành.
- **Snapshot/golden files:** diff lớn có thể do output thay đổi, cần kiểm tra nguồn sinh.
- **Lockfile:** churn phản ánh dependency resolution, không phải smell trong domain code.

Không loại tất cả các loại commit một cách mù quáng. Có khi mass migration hoặc generated contract là chính vấn đề cần phân tích. Tốt hơn là giữ nhãn phân loại để có thể xem báo cáo cả trước và sau khi lọc.

## 21. Cửa sổ thời gian và độ tin cậy của kết luận

Số liệu thay đổi khi thay cửa sổ:

- 30 ngày có thể nhấn mạnh feature đang phát triển.
- 90 ngày có thể cho thấy nhóm file cùng thay đổi qua nhiều sprint.
- 12 tháng có thể lộ chu kỳ nghiệp vụ theo năm.
- Toàn bộ lịch sử có thể bị chi phối bởi giai đoạn đầu dự án hoặc migration cũ.

Một cặp file cùng thay đổi 3 lần trong 3 commit tổng cộng có thể có conditional probability 100%, nhưng mẫu quá nhỏ. Hãy luôn báo cả **tỷ lệ và số lần quan sát**.

Ví dụ:

| Co-change | P(B\|A) | Diễn giải |
| ---: | ---: | --- |
| 2/2 | 100% | Tỷ lệ cao nhưng chỉ có hai lần quan sát |
| 12/20 | 60% | Có nhiều quan sát hơn, cần đọc mục đích commit |
| 1/40 | 2.5% | Ít đồng thay đổi trong cửa sổ |
| 0/3 | 0% | Chưa thấy đồng thay đổi; không chứng minh không có dependency |

Không dùng phần trăm đơn lẻ để xếp hạng smell. Ghi mẫu số, số commit và cửa sổ thời gian.

## 22. Phân tích theo package và trách nhiệm

Đếm ở cấp file có thể bỏ lỡ thay đổi lan truyền. Tổng hợp theo package giúp nhìn boundary:

- Số commit chạm package.
- Churn của package.
- Số file duy nhất được sửa trong một commit.
- Số package cùng thay đổi trong các commit của một feature.
- Những file trung tâm thường xuất hiện cùng nhiều package.
- Nhóm file có co-change cao nhưng không có contract rõ.

Một package có nhiều file được sửa trong cùng commit có thể phản ánh cohesion tốt nếu chúng cùng thực hiện một use case. Nếu một thay đổi nhỏ thường xuyên phải sửa nhiều package có owner khác nhau, cần điều tra dependency direction và API boundary.

### Ma trận package co-change

| Package A | Package B | Commit cùng thay đổi | Câu hỏi review |
| --- | --- | ---: | --- |
| enrollment | payment | 14 | Ai sở hữu workflow và trạng thái? |
| course | notification | 9 | Notification cần dữ liệu nào từ Course? |
| report | invoice | 7 | Có logic format hoặc mapping trùng? |
| auth | every-feature | 22 | Đây là security boundary dùng chung hay coupling rộng? |

Tên package và số liệu chỉ là điểm bắt đầu. Cần xem từng commit để loại trừ release, migration hoặc feature lớn.

## 23. Kết hợp Git history với cấu trúc mã và test

Lịch sử không thay thế static analysis hay test. Một quy trình chẩn đoán nên kết hợp:

| Nguồn bằng chứng | Cho biết | Ví dụ câu hỏi |
| --- | --- | --- |
| Git history | Mã đã thay đổi như thế nào | File nào liên tục được sửa? |
| Diff | Nội dung thay đổi | Một rule có bị sao chép ở nhiều nơi? |
| Static analysis | Cấu trúc hiện tại | Method dài, coupling, complexity ra sao? |
| Call graph/import graph | Quan hệ phụ thuộc | Caller nào biết implementation nội bộ? |
| Unit/contract test | Hành vi được bảo vệ | Outcome nào thiếu test? |
| Defect/incident history | Lỗi đã xảy ra | Hotspot có lặp bug không? |
| Issue/PR review | Ý định thay đổi | Các file cùng sửa vì một feature hay coupling? |
| Domain knowledge | Ý nghĩa nghiệp vụ | Những thay đổi có cùng lý do nghiệp vụ? |

Ví dụ: một file có frequency cao, churn cao và nhiều bug. Static analysis cho thấy class có nhiều method không liên quan; Git diff cho thấy các nhóm method thay đổi vì feature khác nhau. Khi đó giả thuyết Large Class có bằng chứng mạnh hơn nhiều so với chỉ thấy số commit cao.

## 24. Dùng Git history để ưu tiên kiểm tra Long Method và Large Class

Một cách ưu tiên vùng cần đọc:

1. Lấy top file theo frequency.
2. Lấy top file theo churn.
3. Giao hai tập để tìm vùng vừa thường xuyên vừa thay đổi nhiều.
4. Xem các method/class nào bị chạm trong diff.
5. Phân nhóm thay đổi theo lý do nghiệp vụ.
6. Kiểm tra cohesion, complexity và test.
7. Chọn một vùng nhỏ để refactor thử nếu giả thuyết được xác nhận.

### Ví dụ

Giả sử `EnrollmentManager.ts` có:

- 26 commit trong 90 ngày.
- 1.100 dòng thêm/xóa.
- 5 nhóm issue: payment, certificate, refund, reporting, learner profile.
- 4 method lớn thường xuyên xuất hiện trong diff.
- Nhiều test phải mock cả repository, gateway và notification.

Các tín hiệu này gợi ý class có thể ôm nhiều trách nhiệm. Bước tiếp theo là nhóm method theo dữ liệu, invariant và lý do thay đổi; không tách class chỉ vì file lớn.

## 25. Dùng Git history để tìm Duplicate Code

Có thể tìm các file có diff tương tự qua những commit cùng mục đích:

- Một bug fix sửa cùng điều kiện ở hai file.
- Một field mới được thêm vào nhiều DTO/mapper.
- Một validation rule thay đổi cùng lúc ở API và background job.
- Các test thay đổi cùng lúc vì cùng một quy tắc được triển khai ở nhiều implementation.

Sau khi phát hiện, so sánh semantics:

- Hai đoạn code có cùng rule không?
- Có cùng boundary và lifecycle không?
- Có cùng policy security không?
- Các khác biệt là do adapter hay do nghiệp vụ?
- Nếu gom chung, hai consumer có bị buộc thay đổi cùng nhau trong tương lai không?

Nếu logic giống nhau và cùng owner, Extract Function/Module hoặc một policy chung có thể giảm duplicate. Nếu logic chỉ giống cú pháp nhưng khác ngữ nghĩa, giữ riêng sẽ an toàn hơn.

## 26. Dùng Git history để tìm Feature Envy

Chọn method có thay đổi thường xuyên cùng model khác:

- Xem commit thay đổi method và model.
- So sánh các field/method mà method truy cập.
- Xem method có sửa mỗi khi schema model thay đổi không.
- Kiểm tra invariant có thuộc model hay application workflow.
- Đọc caller để biết ai cần behavior đó.

Nếu method ở A chủ yếu điều khiển dữ liệu của B, Move Method có thể phù hợp. Nhưng nếu method là use case phối hợp nhiều aggregate, đặt nó ở application service có thể đúng hơn. Không chuyển method chỉ vì co-change cao.

## 27. Dùng Git history để tìm Shotgun Surgery

Tạo danh sách các commit đại diện cho cùng một loại thay đổi nghiệp vụ. Với từng commit, đếm:

- Số file thay đổi.
- Số package thay đổi.
- Số boundary/owner khác nhau.
- Số lần lặp lại cùng nhóm file qua nhiều feature.
- Số logic tương tự được sửa song song.

Một tín hiệu đáng điều tra là **một thay đổi nhỏ về cùng một quy tắc thường xuyên phải sửa nhiều vị trí phân tán**.

Ví dụ:

```text
Thêm trạng thái WAITING:
  EnrollmentStatus.ts
  EnrollmentService.ts
  EnrollmentController.ts
  NotificationHandler.ts
  CertificateService.ts
  EnrollmentReport.ts

Sửa cùng điều kiện eligibility ở:
  EnrollmentService.ts
  CourseController.ts
  EnrollmentJob.ts
```

Cần xem mỗi nơi có trách nhiệm riêng hay cùng sao chép một quy tắc. Nếu quy tắc có một owner rõ, cân nhắc đặt policy tại owner và expose contract phù hợp. Nếu các nơi chỉ chuyển tiếp dữ liệu hoặc thực hiện adapter, không nhất thiết phải gom vào một class.

## 28. Đừng dùng Git blame để quy lỗi cá nhân

`git blame` cho biết commit cuối sửa từng dòng, không cho biết:

- Ai đề xuất quyết định kiến trúc.
- Ai review và chấp thuận.
- Ai hiểu toàn bộ ngữ cảnh.
- Thay đổi là bắt buộc do yêu cầu hay do lựa chọn cá nhân.
- Code được tạo bởi bot, generator hoặc cherry-pick từ nhánh khác.
- Một bug có nguyên nhân từ dòng hiện tại hay từ contract bên ngoài.

Dùng lịch sử để hiểu tiến trình và tìm ngữ cảnh, không dùng để xếp hạng developer. Các chỉ số như số commit, churn hoặc số dòng không phải thước đo năng suất cá nhân.

## 29. Các sai lầm khi đọc change frequency

### 29.1. Coi file sửa nhiều là file xấu

Một file ở trung tâm domain có thể thay đổi thường xuyên vì đó là trách nhiệm chính. Cần xem số lý do thay đổi, không chỉ số lần thay đổi.

### 29.2. Coi churn cao là code kém

Refactor lớn, rename, format hoặc generated code có thể tạo churn lớn. Đọc diff và phân loại trước.

### 29.3. Coi co-change là dependency trực tiếp

Hai file cùng thay đổi vì một feature không đồng nghĩa chúng import nhau. Xem graph và caller.

### 29.4. So các branch hoặc cửa sổ không tương đương

Main có thể squash merge, branch khác giữ commit nhỏ. So sánh phải cùng quy tắc lịch sử.

### 29.5. Bỏ qua commit lớn

Commit format toàn repo có thể làm mọi file co-change. Phân loại mass change, không để nó chi phối ma trận.

### 29.6. Dùng phần trăm với mẫu quá nhỏ

2/2 là 100%, nhưng chỉ có hai lần quan sát. Báo cả tử số, mẫu số và thời gian.

### 29.7. Không tính rename

File đổi tên có thể trông như một file mới, khiến frequency lịch sử bị chia đôi. Dùng `--follow` khi phân tích file và xác minh rename.

### 29.8. Dùng metric làm kết luận tự động

Không có công thức Git nào tự xác nhận Long Method, Large Class hoặc Shotgun Surgery. Metric chỉ giúp chọn vùng cần review.

## 30. Quy trình điều tra một hotspot từ đầu đến cuối

1. **Đặt câu hỏi:** muốn tìm file thay đổi thường xuyên, churn cao hay nhóm file co-change?
2. **Chốt phạm vi:** repository, branch, cửa sổ thời gian, package và quy tắc merge.
3. **Thu thập dữ liệu:** commit count, numstat, file list, rename và metadata.
4. **Lọc hoặc gắn nhãn nhiễu:** generated, vendor, format, migration, release.
5. **Tính các tín hiệu riêng:** frequency, churn, recency, co-change.
6. **Chọn mẫu đại diện:** commit gần đây, commit churn lớn, commit cùng feature và commit sửa bug.
7. **Đọc diff và issue:** xác định mục đích thay đổi.
8. **Đọc code hiện tại:** cohesion, ownership, dependencies, complexity và test.
9. **Đặt giả thuyết smell:** nêu cụ thể dấu hiệu và bằng chứng hỗ trợ/phản bác.
10. **Chọn hành động:** thêm test, cải thiện contract, Extract Method/Class, Move Method, tách policy hoặc giữ nguyên.
11. **Đo lại sau thay đổi:** cùng cửa sổ và cùng quy tắc để so sánh.
12. **Ghi giới hạn:** history bị squash, thiếu issue metadata, branch rewrite hoặc số mẫu nhỏ.

### Mẫu ghi chú điều tra

```text
Repository / branch:
  [...]

Cửa sổ:
  [...]

Phạm vi:
  [...]

Quy tắc commit:
  [include/exclude merges, rename, generated, formatting]

Hotspot:
  File/package:
  Commit frequency:
  Churn:
  Last changed:
  Contributors (chỉ để hiểu lịch sử):

Co-change:
  File pair:
  Co-change count:
  Changes A:
  Changes B:
  P(B|A):
  P(A|B):
  Jaccard:
  Sample size:

Commit đại diện:
  [...]

Giả thuyết smell:
  [...]

Bằng chứng ủng hộ:
  [...]

Bằng chứng phản bác:
  [...]

Kiểm chứng:
  [code, tests, issue, review, domain]

Quyết định:
  [refactor / add tests / monitor / keep]

Giới hạn:
  [...]
```

## 31. Bài tập thực hành: điều tra EnrollmentManager

Trong 90 ngày gần nhất, nhóm thu được dữ liệu giả định:

| File | Commit frequency | Added | Deleted | Co-change với EnrollmentManager |
| --- | ---: | ---: | ---: | ---: |
| `EnrollmentManager.ts` | 24 | 510 | 390 | — |
| `EnrollmentPolicy.ts` | 14 | 180 | 90 | 10 |
| `CertificateService.ts` | 9 | 140 | 80 | 7 |
| `NotificationHandler.ts` | 8 | 100 | 70 | 5 |
| `GeneratedApi.ts` | 2 | 2,400 | 2,100 | 2 |

Các commit được phân loại:

- 6 commit thêm hoặc sửa quy tắc eligibility.
- 4 commit thay đổi certificate workflow.
- 3 commit sửa notification.
- 5 commit sửa bug trong EnrollmentManager.
- 2 commit formatting/migration.
- 4 commit feature khác.

Một số commit eligibility đồng thời sửa EnrollmentManager, EnrollmentPolicy và CertificateService. Một số commit certificate chỉ sửa EnrollmentManager và CertificateService.

### Câu hỏi

1. File nào có frequency cao nhất? File nào có churn cao nhất?
2. Vì sao GeneratedApi có churn lớn nhưng chưa chắc là code smell?
3. Nếu EnrollmentPolicy có 14 commit, trong đó 10 commit cùng EnrollmentManager, hãy tính `P(Policy|Manager)`.
4. Nếu EnrollmentManager có 24 commit và EnrollmentPolicy có 14 commit, hãy tính Jaccard với co-change là 10.
5. Co-change giữa EnrollmentManager và CertificateService có chứng minh Feature Envy không? Cần đọc thêm gì?
6. Các commit eligibility cùng sửa ba file có phải Shotgun Surgery không? Nêu hai khả năng khác nhau.
7. Những nhóm issue khác nhau cùng sửa EnrollmentManager có củng cố giả thuyết Large Class không?
8. Cần xem diff nào để kiểm tra Duplicate Code giữa EnrollmentManager và EnrollmentPolicy?
9. Nếu mỗi lần thêm một điều kiện eligibility phải sửa controller, job và certificate service, bạn sẽ kiểm tra ownership và policy ra sao?
10. Đề xuất một refactoring nhỏ có test bảo vệ và nêu chỉ số sẽ so sánh sau refactor.
11. Nếu lịch sử đã được squash thành một commit cho mỗi release, co-change có giới hạn gì?
12. Viết kết luận review có cả bằng chứng ủng hộ và bằng chứng phản bác giả thuyết smell.

### Gợi ý đối chiếu

- EnrollmentManager có frequency cao nhất trong bảng; GeneratedApi có churn cao nhất.
- GeneratedApi có thể được sinh lại từ schema nên cần phân loại trước khi xem là hotspot thiết kế.
- `P(Policy|Manager)=10/24`, tức khoảng 41.7% commit chạm Manager cũng chạm Policy.
- Jaccard là `10/(24+14-10)=10/28`, khoảng 35.7%.
- Co-change với CertificateService chỉ gợi ý quan hệ thay đổi; cần đọc method, field access, call site và issue để xác nhận Feature Envy.
- Commit eligibility có thể phản ánh một policy thực sự cần được cập nhật ở nhiều adapter; hoặc có thể là một rule bị sao chép, tạo Shotgun Surgery.
- Nhiều nhóm nghiệp vụ cùng sửa một class củng cố giả thuyết Large Class, nhưng cần nhóm method và trách nhiệm hiện tại để xác nhận.
- Diff cần so sánh logic, điều kiện và edge case, không chỉ tên file.
- Nếu một policy có owner rõ, kiểm tra khả năng đưa rule vào policy/service đó và để controller/job gọi cùng contract.
- Refactor nhỏ có thể tách eligibility policy và thêm contract test; đo lại co-change, caller count, test coverage và số file phải sửa cho một loại yêu cầu.
- Squash làm mất độ phân giải commit: một release có thể gộp nhiều thay đổi không liên quan, làm co-change tăng giả tạo.
- Kết luận tốt phải ghi giới hạn dữ liệu và không khẳng định smell chỉ từ metric.

## 32. Ghi nhớ

**Kết hợp lịch sử Git với mức độ thường xuyên thay đổi của mã giúp tìm nơi cần điều tra, không tự động kết luận nơi cần refactor.**

Hãy tách bốn tín hiệu:

- **Frequency:** file thay đổi trong bao nhiêu commit.
- **Churn:** có bao nhiêu dòng thêm và xóa.
- **Recency:** thay đổi gần nhất xảy ra khi nào.
- **Co-change:** những file nào thường cùng xuất hiện trong một thay đổi.

Sau đó đặt các tín hiệu vào ngữ cảnh: commit nhằm giải quyết yêu cầu gì, file thuộc trách nhiệm nào, code hiện tại có cohesion ra sao, test bảo vệ behavior nào và các thay đổi có lặp lại qua nhiều feature không.

Trước khi kết luận một hotspot là code smell, hãy hỏi:

1. **Tần suất cao đến từ một trách nhiệm ổn định hay nhiều lý do thay đổi độc lập?**
2. **Churn có phải logic thực, hay chỉ formatting, rename, generated code hoặc migration?**
3. **Co-change là coupling thật hay chỉ cùng phục vụ một feature?**
4. **Diff và issue có xác nhận một rule bị lặp hoặc lan truyền qua nhiều nơi không?**
5. **Static analysis, call site và test có ủng hộ giả thuyết không?**
6. **Refactoring đề xuất có giảm chi phí thay đổi mà vẫn giữ boundary và semantics không?**

Đích đến là dùng Git history như một nguồn bằng chứng có thể kiểm tra lại: **chọn đúng vùng mã, hiểu vì sao nó thay đổi, kiểm chứng smell trong code hiện tại và đo xem quyết định refactoring có cải thiện cách hệ thống thay đổi hay không**.
